import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { URL_API } from '../../shared/config/url-api';
import { AccionesPendientesRespuesta } from '../../shared/interfaces';
import {
  RefrescoAgrupado,
  crearRefrescoAgrupado,
} from '../../shared/utils/refresco-agrupado';
import { AutenticacionService } from './auth.service';
import {
  DominioTiempoReal,
  TiempoRealService,
} from './tiempo-real.service';

/**
 * Dominios de la 028 que invalidan el contador (spec 016 §10.4): `pedidos`
 * cubre el ciclo de vida y `inventario` el movimiento manual que desbloquea.
 * No se agrega un dominio `notificaciones`.
 */
export const DOMINIOS_ACCIONES_PENDIENTES: readonly DominioTiempoReal[] = [
  'pedidos',
  'inventario',
];

const MENSAJE_ERROR = 'No se pudieron cargar las acciones pendientes.';

/** Códigos que ocultan el badge en vez de mostrar un error (spec §10.4). */
function esSinAcceso(fallo: unknown): boolean {
  return (
    fallo instanceof HttpErrorResponse &&
    (fallo.status === 401 || fallo.status === 403)
  );
}

/**
 * Contador de tickets accionables del menú «Pedidos» (Feature 016, AC-27).
 *
 * Es el único dueño del badge: `total` es **siempre** el valor que devuelve
 * `GET /tickets/acciones-pendientes` y cuenta tickets, no notificaciones. Un
 * 401/403 (capacidad `tickets` apagada o sin sesión) deja `oculto` y el badge
 * no se pinta, sin error visible.
 *
 * Reutiliza el hub de la 028 sin abrir una segunda conexión: se suscribe a
 * `alCambio(['pedidos','inventario'])` y `alResincronizar`, y relee por su GET
 * con el agrupador (250 ms de silencio, 1 s de tope) para no lanzar una
 * petición por frame. No usa `EventSource`, no arranca el hub, no hace polling y
 * no guarda el token. Es independiente de `NotificacionService`: cada uno tiene
 * su GET y su estado.
 */
@Injectable({ providedIn: 'root' })
export class AccionesPendientesService {
  private readonly http = inject(HttpClient);
  private readonly tiempoReal = inject(TiempoRealService);
  private readonly autenticacion = inject(AutenticacionService);

  private readonly _total = signal(0);
  private readonly _cargando = signal(false);
  private readonly _error = signal<string | null>(null);
  private readonly _oculto = signal(false);

  /** Tickets accionables para el usuario según el servidor. */
  readonly total = this._total.asReadonly();
  /** `true` mientras hay un `GET` en curso. */
  readonly cargando = this._cargando.asReadonly();
  /** Mensaje de error visible; `null` cuando no hay error. */
  readonly error = this._error.asReadonly();
  /** `true` si el badge no corresponde (401/403 o sin sesión). */
  readonly oculto = this._oculto.asReadonly();

  private activo = false;
  private refresco: RefrescoAgrupado | null = null;
  private cancelaciones: Array<() => void> = [];

  /**
   * Arranca el contador: se engancha al hub de la 028 y hace el `GET` inicial.
   * Idempotente. Sin sesión no pide nada y deja `oculto`.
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
      this.tiempoReal.alCambio(DOMINIOS_ACCIONES_PENDIENTES, () =>
        this.refresco?.solicitar(),
      ),
      this.tiempoReal.alResincronizar(() => this.refresco?.solicitar()),
    ];

    void this.obtener();
  }

  /**
   * Detiene el contador: cancela el agrupador y las suscripciones al hub, y
   * deja el estado limpio para la siguiente sesión. El hub raíz sigue vivo.
   */
  detener(): void {
    for (const cancelar of this.cancelaciones) {
      cancelar();
    }
    this.cancelaciones = [];
    this.refresco?.cancelar();
    this.refresco = null;
    this.activo = false;
    this._total.set(0);
    this._cargando.set(false);
    this._error.set(null);
    this._oculto.set(false);
  }

  /**
   * Relee el contador. Un 401/403 lo oculta sin error visible; cualquier otro
   * fallo deja `error` y permite reintentar. Con el badge oculto no consulta.
   */
  async obtener(): Promise<void> {
    if (this._oculto()) {
      return;
    }

    this._cargando.set(true);
    this._error.set(null);

    try {
      const respuesta = await firstValueFrom(
        this.http.get<AccionesPendientesRespuesta>(
          `${URL_API}/tickets/acciones-pendientes`,
        ),
      );
      this._total.set(respuesta.total);
    } catch (fallo) {
      if (esSinAcceso(fallo)) {
        this._error.set(null);
        this.ocultar();
        return;
      }
      this._error.set(MENSAJE_ERROR);
    } finally {
      this._cargando.set(false);
    }
  }

  private ocultar(): void {
    this._oculto.set(true);
    this._total.set(0);
    this._cargando.set(false);
  }
}
