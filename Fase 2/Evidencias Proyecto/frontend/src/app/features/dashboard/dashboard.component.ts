import { DatePipe, NgClass } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  OnDestroy,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { finalize } from 'rxjs';

import { AutenticacionService } from '../../core/services/auth.service';
import { TiempoRealService } from '../../core/services/tiempo-real.service';
import { EsqueletoComponent } from '../../shared/components/esqueleto/esqueleto.component';
import { IconoComponent } from '../../shared/components/icono/icono.component';
import { DashboardAnalitico } from '../../shared/interfaces';
import { crearRefrescoAgrupado } from '../../shared/utils/refresco-agrupado';
import { DashboardService } from './services/dashboard.service';

/** Error recuperable genérico: la vista no sustituye cifras ni oculta el fallo. */
const MENSAJE_ERROR_RECUPERABLE =
  'No se pudo cargar el dashboard. Revisa la conexión e inténtalo de nuevo.';

/**
 * Mensaje propio del 403 del Solicitante (enmienda 009 §10, D-16): el usuario
 * no tiene departamento y la institución no se resuelve (007 D-31). No se
 * muestra el `detail` crudo de la API.
 */
const MENSAJE_SIN_DEPARTAMENTO =
  'Tu usuario no tiene un departamento asignado. El dashboard no está disponible hasta que un administrador te asigne uno.';

/**
 * Mensaje propio del 409 del Solicitante con departamento sin sede (enmienda
 * 009 §10, D-12/D-16): la lectura de stock/alertas no puede resolverse. No se
 * muestra el `detail` crudo de la API.
 */
const MENSAJE_DEPARTAMENTO_SIN_SEDE =
  'La sede de tu departamento no está asignada. El dashboard de stock y alertas no está disponible hasta que un administrador la asigne.';

/**
 * Dashboard analítico consolidado (Feature 009).
 *
 * Una sola lectura (`GET /dashboard/`) alimenta los cuatro KPI, el log de
 * alertas y la actividad reciente. La vista solo presenta: **no** decide ámbito
 * ni autorización. En particular, la sección de actividad se gobierna por el
 * booleano `actividad_disponible` que resuelve el servidor; con `false` (caso del
 * Solicitante) no se pinta y no se hace ninguna lectura del historial de
 * movimientos. Todo valor sale del DTO real, sin cifras de muestra.
 *
 * Desde la enmienda §10 (04/Dic/2026) la vista presenta, además, una nota de
 * alcance derivada de `/auth/me` —sede del Bodeguero; departamento y sede del
 * Solicitante— y un aviso informativo cuando el Bodeguero no tiene sede. La nota
 * es solo presentación: no agrega selector, parámetro ni petición, y la
 * autorización sigue en el servidor. Los 403/409 de ámbito usan el estado de
 * error existente con mensajes propios, nunca el `detail` técnico.
 *
 * Desde la Feature 028 (T19) la vista se suscribe al hub de tiempo real y relee
 * el mismo DTO consolidado ante `pedidos`, `inventario` o la marca sintética
 * `dashboard`, en silencio: el refresco no enciende `cargando` ni muestra el
 * placeholder inicial y, si falla, conserva los datos previos (spec §5.4).
 */
@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [DatePipe, EsqueletoComponent, IconoComponent, NgClass],
  templateUrl: './dashboard.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DashboardComponent implements OnInit, OnDestroy {
  private readonly dashboardService = inject(DashboardService);
  private readonly servicioTiempoReal = inject(TiempoRealService);
  private readonly autenticacion = inject(AutenticacionService);

  readonly cargando = signal(true);
  readonly datos = signal<DashboardAnalitico | null>(null);
  readonly mensajeError = signal<string | null>(null);

  /** Identidad local (`/auth/me`): contexto informativo de la nota de alcance. */
  readonly identidad = this.autenticacion.identidad;

  /**
   * Nota visible de alcance (enmienda 009 §10, D-16). El Administrador no la
   * recibe; el Solicitante solo cuando su departamento y la sede de este están
   * resueltos. Es presentación y no altera la petición.
   */
  readonly notaAlcance = computed<string | null>(() => {
    const identidad = this.identidad();
    if (identidad === null) {
      return null;
    }
    if (identidad.rol === 'Bodeguero' && identidad.sede !== null) {
      return `Datos de tu sede: ${identidad.sede.nombre}.`;
    }
    if (
      identidad.rol === 'Solicitante' &&
      identidad.departamento !== null &&
      identidad.sede !== null
    ) {
      return `Tickets de tu departamento: ${identidad.departamento.nombre}; stock y alertas de la sede: ${identidad.sede.nombre}.`;
    }
    return null;
  });

  /**
   * Aviso informativo del Bodeguero sin sede (enmienda 009 §10, D-12/D-16): el
   * servidor responde 200 con ceros/listas vacías y la vista lo explica sin
   * tratarlo como error (`role="alert"` y «Reintentar» no aplican).
   */
  readonly avisoSedeNoAsignada = computed(() => {
    const identidad = this.identidad();
    return (
      identidad !== null &&
      identidad.rol === 'Bodeguero' &&
      identidad.sede === null
    );
  });

  /** KPI del DTO, o `null` mientras no hay lectura. */
  readonly kpi = computed(() => this.datos()?.kpi ?? null);

  /** Log de alertas del DTO (lista vacía si no hay lectura). */
  readonly alertas = computed(() => this.datos()?.alertas ?? []);

  /** `true` cuando el servidor autoriza la sección de actividad al rol. */
  readonly actividadDisponible = computed(
    () => this.datos()?.actividad_disponible ?? false,
  );

  /** Movimientos recientes del DTO (vacíos para el Solicitante). */
  readonly actividad = computed(() => this.datos()?.actividad_movimientos ?? []);

  /**
   * Refresco del dashboard ante invalidaciones del hub (Feature 028, T19). Se
   * agrupa la ráfaga y solo relee el DTO consolidado, en silencio: no enciende
   * `cargando`, no muestra el placeholder y no toca el ámbito del rol.
   */
  private readonly refrescoDashboard = crearRefrescoAgrupado(() =>
    this.cargar({ silencioso: true }),
  );

  /**
   * Los tres frames que invalidan el dashboard: `pedidos`, `inventario` y la
   * marca sintética `dashboard` que el servidor entrega cuando el dominio de
   * origen está oculto por capacidad (AC-28).
   */
  private readonly cancelarSuscripcionCambios = this.servicioTiempoReal.alCambio(
    ['pedidos', 'inventario', 'dashboard'],
    () => this.refrescoDashboard.solicitar(),
  );

  /** `listo`, reapertura y vuelta a foco: resincroniza una vez por ventana. */
  private readonly cancelarSuscripcionResincronizacion =
    this.servicioTiempoReal.alResincronizar(() =>
      this.refrescoDashboard.solicitar(),
    );

  ngOnInit(): void {
    this.cargar();
  }

  ngOnDestroy(): void {
    this.cancelarSuscripcionCambios();
    this.cancelarSuscripcionResincronizacion();
    this.refrescoDashboard.cancelar();
  }

  /** Reintenta la lectura tras un error visible. */
  reintentar(): void {
    this.cargar();
  }

  /**
   * Una sola carga: el DTO consolidado es la unidad.
   *
   * La carga inicial y el reintento manual encienden `cargando` y, ante fallo,
   * descartan los datos previos (nada de cifras ficticias) y publican un
   * mensaje recuperable. El refresco silencioso (Feature 028, T19) no toca
   * `cargando` ni el error global, conserva `datos` si falla y devuelve una
   * promesa para que el agrupador sepa cuándo terminó (una en vuelo, una
   * pendiente).
   */
  private cargar({
    silencioso = false,
  }: { silencioso?: boolean } = {}): Promise<void> {
    if (!silencioso) {
      this.cargando.set(true);
      this.mensajeError.set(null);
    }

    return new Promise<void>((resolver) => {
      this.dashboardService
        .obtenerDashboard()
        .pipe(finalize(() => resolver()))
        .subscribe({
          next: (datos) => {
            this.datos.set(datos);
            // Un refresco exitoso deja obsoleto cualquier error previo.
            this.mensajeError.set(null);
            if (!silencioso) {
              this.cargando.set(false);
            }
          },
          error: (error: HttpErrorResponse) => {
            // El refresco silencioso conserva lo mostrado y no publica error
            // global: la siguiente invalidación o el reintento convergen.
            if (silencioso) {
              return;
            }
            this.datos.set(null);
            this.cargando.set(false);
            this.mensajeError.set(this.mensajeDeError(error));
          },
        });
    });
  }

  /**
   * Mensaje visible de un fallo de la lectura consolidada.
   *
   * La enmienda 009 §10 (D-16) fija textos propios para los bordes de ámbito y
   * prohíbe mostrar el `detail` crudo de la API. El 409 corresponde al
   * Solicitante con departamento sin sede (la lectura de stock/alertas no se
   * resuelve); el 403 del Solicitante es el de 007 D-31 cuando no tiene
   * departamento. Un 403 de otro rol —institución irresoluble— conserva el
   * mensaje recuperable genérico para no atribuirle un problema departamental.
   */
  private mensajeDeError(error: HttpErrorResponse): string {
    if (error.status === 403 && this.identidad()?.rol === 'Solicitante') {
      return MENSAJE_SIN_DEPARTAMENTO;
    }
    if (error.status === 409) {
      return MENSAJE_DEPARTAMENTO_SIN_SEDE;
    }
    return MENSAJE_ERROR_RECUPERABLE;
  }
}
