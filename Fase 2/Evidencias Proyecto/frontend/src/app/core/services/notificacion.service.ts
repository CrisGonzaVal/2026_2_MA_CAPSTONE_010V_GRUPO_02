import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { URL_API } from '../../shared/config/url-api';
import {
  MarcarLeidaRespuesta,
  MarcarTodasRespuesta,
  Notificacion,
  NotificacionesRespuesta,
} from '../../shared/interfaces';
import {
  RefrescoAgrupado,
  crearRefrescoAgrupado,
} from '../../shared/utils/refresco-agrupado';
import { AutenticacionService } from './auth.service';
import {
  DominioTiempoReal,
  EstadoTiempoReal,
  TiempoRealService,
} from './tiempo-real.service';

/**
 * Estados observables de la campana (spec 016 §10.3). `oculta` es terminal
 * dentro de la sesión: la capacidad `tickets` está apagada y la campana no se
 * pinta; solo `detener()` (fin de la sesión de la vista) la vuelve a habilitar.
 */
export type EstadoNotificaciones =
  | 'inactivo'
  | 'cargando'
  | 'conectado'
  | 'degradado'
  | 'oculta';

/** Tamaño de página del contrato (`limite` 1-50; 20 por defecto, spec §8.1). */
export const LIMITE_NOTIFICACIONES = 20;

/**
 * Dominios de la 028 que invalidan la campana (D-7/§11): `pedidos` cubre el
 * ciclo de vida y `inventario` el movimiento manual que desbloquea. No se crea
 * un dominio `notificaciones`.
 */
export const DOMINIOS_NOTIFICACIONES: readonly DominioTiempoReal[] = [
  'pedidos',
  'inventario',
];

const MENSAJE_ERROR_CARGA = 'No se pudieron cargar las notificaciones.';
const MENSAJE_ERROR_ACCION = 'No se pudo actualizar la notificación.';

/** Códigos que ocultan la campana en vez de mostrar un error (spec §10.3). */
function esSinAcceso(fallo: unknown): boolean {
  return (
    fallo instanceof HttpErrorResponse &&
    (fallo.status === 401 || fallo.status === 403)
  );
}

/**
 * Servicio root de la campana de notificaciones in-app (Feature 016, T5).
 *
 * Es el único dueño del estado de la campana: `no_leidas` es **siempre** el
 * contador del servidor (nunca se decrementa a mano), la lista se pagina y los
 * errores se publican en `error`. El marcado de lectura fija el badge al
 * `no_leidas` que devuelve la API, que puede ser mayor que 0 por concurrencia.
 *
 * Reutiliza el hub de la 028 sin abrir una segunda conexión: se suscribe a
 * `alCambio(['pedidos','inventario'])`, `alResincronizar` y `alEstado`, y relee
 * por el `GET` existente con el agrupador (250 ms de silencio, 1 s de tope) para
 * no lanzar una petición por frame. No usa `EventSource`, no arranca el hub y
 * no guarda el token.
 */
@Injectable({ providedIn: 'root' })
export class NotificacionService {
  private readonly http = inject(HttpClient);
  private readonly tiempoReal = inject(TiempoRealService);
  private readonly autenticacion = inject(AutenticacionService);

  private readonly _noLeidas = signal(0);
  private readonly _notificaciones = signal<Notificacion[]>([]);
  private readonly _total = signal(0);
  private readonly _cargando = signal(false);
  private readonly _error = signal<string | null>(null);
  private readonly _estado = signal<EstadoNotificaciones>('inactivo');

  /** Total de no leídas del usuario según el servidor. */
  readonly noLeidas = this._noLeidas.asReadonly();
  /** Página acumulada de notificaciones, más recientes primero. */
  readonly notificaciones = this._notificaciones.asReadonly();
  /** Total de notificaciones del usuario (no solo de la página). */
  readonly total = this._total.asReadonly();
  /** `true` mientras hay un `GET` o `PATCH` en curso. */
  readonly cargando = this._cargando.asReadonly();
  /** Mensaje de error visible; `null` cuando no hay error. */
  readonly error = this._error.asReadonly();
  /** Estado del hub y de la campana; `oculta` apaga la campana. */
  readonly estado = this._estado.asReadonly();

  private activo = false;
  private refresco: RefrescoAgrupado | null = null;
  private cancelaciones: Array<() => void> = [];

  /**
   * Arranca la campana: se engancha al hub de la 028 y hace el `GET` inicial.
   * Idempotente. Sin sesión no pide nada y deja `oculta` (no hay campana).
   */
  iniciar(): void {
    if (this.activo) {
      return;
    }
    this.activo = true;

    if (!this.autenticacion.estaAutenticado()) {
      this.ocultar();
      return;
    }

    this.refresco = crearRefrescoAgrupado(() => this.obtener());
    this.cancelaciones = [
      this.tiempoReal.alCambio(DOMINIOS_NOTIFICACIONES, () =>
        this.refresco?.solicitar(),
      ),
      this.tiempoReal.alResincronizar(() => this.refresco?.solicitar()),
      this.tiempoReal.alEstado((estado) => this.aplicarEstadoHub(estado)),
    ];

    void this.obtener();
  }

  /**
   * Detiene la campana: cancela el agrupador y todas las suscripciones al hub,
   * de modo que no queda ningún callback ni temporizador. El hub raíz sigue
   * vivo. Es el fin de la sesión de la vista: `oculta` vuelve a evaluarse en el
   * siguiente `iniciar()`.
   */
  detener(): void {
    for (const cancelar of this.cancelaciones) {
      cancelar();
    }
    this.cancelaciones = [];
    this.refresco?.cancelar();
    this.refresco = null;
    this.activo = false;
    this._cargando.set(false);
    this._estado.set('inactivo');
  }

  /**
   * Lee una página de la campana. `acumular` anexa la página a la lista (para
   * «Cargar más»); por defecto la reemplaza. Un 401/403 oculta la campana sin
   * error visible; cualquier otro fallo deja `error` y permite reintentar.
   */
  async obtener(
    limite: number = LIMITE_NOTIFICACIONES,
    desplazamiento = 0,
    acumular = false,
  ): Promise<void> {
    if (this._estado() === 'oculta') {
      return;
    }

    this._cargando.set(true);
    this._error.set(null);

    try {
      const parametros = new HttpParams()
        .set('limite', limite)
        .set('desplazamiento', desplazamiento);
      const respuesta = await firstValueFrom(
        this.http.get<NotificacionesRespuesta>(`${URL_API}/notificaciones/`, {
          params: parametros,
        }),
      );

      this._noLeidas.set(respuesta.no_leidas);
      this._total.set(respuesta.total);
      this._notificaciones.update((actuales) =>
        acumular
          ? [...actuales, ...respuesta.notificaciones]
          : respuesta.notificaciones,
      );
    } catch (fallo) {
      if (esSinAcceso(fallo)) {
        this._error.set(null);
        this.ocultar();
        return;
      }
      this._error.set(MENSAJE_ERROR_CARGA);
    } finally {
      this._cargando.set(false);
    }
  }

  /**
   * Marca una notificación propia como leída y fija el badge al contador real
   * del servidor; si el `PATCH` falla no baja el contador y deja `error`.
   */
  async marcarLeida(notificacionId: number): Promise<void> {
    this._cargando.set(true);
    this._error.set(null);

    try {
      const respuesta = await firstValueFrom(
        this.http.patch<MarcarLeidaRespuesta>(
          `${URL_API}/notificaciones/${notificacionId}`,
          { leida: true },
        ),
      );

      this._noLeidas.set(respuesta.no_leidas);
      this._notificaciones.update((actuales) =>
        actuales.map((notificacion) =>
          notificacion.notificacion_id === notificacionId
            ? respuesta.notificacion
            : notificacion,
        ),
      );
    } catch (fallo) {
      if (esSinAcceso(fallo)) {
        this._error.set(null);
        this.ocultar();
        return;
      }
      this._error.set(MENSAJE_ERROR_ACCION);
    } finally {
      this._cargando.set(false);
    }
  }

  /**
   * Marca todas las no leídas del usuario. El badge se fija al `no_leidas`
   * devuelto (normalmente 0, pero puede ser > 0 por una notificación
   * concurrente); la lista local se marca leída sin inventar fechas.
   */
  async marcarTodas(): Promise<void> {
    this._cargando.set(true);
    this._error.set(null);

    try {
      const respuesta = await firstValueFrom(
        this.http.patch<MarcarTodasRespuesta>(
          `${URL_API}/notificaciones/leidas`,
          null,
        ),
      );

      this._noLeidas.set(respuesta.no_leidas);
      this._notificaciones.update((actuales) =>
        actuales.map((notificacion) =>
          notificacion.leida ? notificacion : { ...notificacion, leida: true },
        ),
      );
    } catch (fallo) {
      if (esSinAcceso(fallo)) {
        this._error.set(null);
        this.ocultar();
        return;
      }
      this._error.set(MENSAJE_ERROR_ACCION);
    } finally {
      this._cargando.set(false);
    }
  }

  /**
   * Pide la página siguiente con `desplazamiento = notificaciones().length` y
   * la acumula. Sin más filas o con una carga en curso no hace nada.
   */
  async cargarMas(): Promise<void> {
    if (this._cargando()) {
      return;
    }
    const cargadas = this._notificaciones().length;
    if (cargadas >= this._total()) {
      return;
    }
    await this.obtener(LIMITE_NOTIFICACIONES, cargadas, true);
  }

  /**
   * Traduce los estados del hub al de la campana. `oculta` no se reabre: ni un
   * `inactivo` ni una recuperación del hub devuelven la campana en la sesión.
   */
  private aplicarEstadoHub(estadoHub: EstadoTiempoReal): void {
    if (this._estado() === 'oculta') {
      return;
    }

    switch (estadoHub) {
      case 'degradado':
        this._estado.set('degradado');
        break;
      case 'conectado': {
        const previo = this._estado();
        this._estado.set('conectado');
        if (previo === 'degradado') {
          // Recuperación: relee con el agrupador; la resincronización del hub
          // cae en la misma ventana y no duplica la petición.
          this.refresco?.solicitar();
        }
        break;
      }
      case 'conectando':
      case 'reconectando':
        this._estado.set('cargando');
        break;
      case 'inactivo':
        break;
    }
  }

  private ocultar(): void {
    this._estado.set('oculta');
    this._cargando.set(false);
  }
}
