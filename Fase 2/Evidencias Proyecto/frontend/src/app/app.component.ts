import {
  ChangeDetectionStrategy,
  Component,
  OnDestroy,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  NavigationEnd,
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import { filter, map } from 'rxjs';

import {
  puedeAdministrar as rolPuedeAdministrar,
  puedeVerComprasAdministracion as rolPuedeVerComprasAdministracion,
  puedeVerDashboard as rolPuedeVerDashboard,
  puedeVerDepartamento as rolPuedeVerDepartamento,
  puedeVerInventario as rolPuedeVerInventario,
  puedeVerRecepcionCompras as rolPuedeVerRecepcionCompras,
  puedeVerSede as rolPuedeVerSede,
  puedeVerTickets as rolPuedeVerTickets,
} from './core/auth/roles';
import {
  AutenticacionService,
  EstadoIdentidad,
} from './core/services/auth.service';
import { AccionesPendientesService } from './core/services/acciones-pendientes.service';
import { NotificacionService } from './core/services/notificacion.service';
import { TiempoRealService } from './core/services/tiempo-real.service';
import { CampanaNotificacionesComponent } from './shared/components/campana-notificaciones/campana-notificaciones.component';
import { IconoComponent } from './shared/components/icono/icono.component';
import { MarcaComponent } from './shared/components/marca/marca.component';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    CampanaNotificacionesComponent,
    IconoComponent,
    MarcaComponent,
  ],
  templateUrl: './app.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AppComponent implements OnDestroy {
  readonly autenticacion = inject(AutenticacionService);
  private readonly tiempoReal = inject(TiempoRealService);
  private readonly notificaciones = inject(NotificacionService);
  private readonly accionesPendientes = inject(AccionesPendientesService);
  private readonly router = inject(Router);

  constructor() {
    // Feature 028, AC-19/AC-22: una sola conexión por pestaña. El hub es raíz e
    // idempotente, así que navegar entre rutas no abre otra conexión; él mismo
    // sigue la sesión (arranca al autenticarse y se cierra al cerrar sesión).
    this.tiempoReal.iniciar();

    // Feature 016, T6: la campana arranca y para con la sesión desde la shell,
    // que es el único componente persistente. Si lo hiciera la campana, al
    // quedar `oculta` el shell la desmontaría y su `detener()` devolvería el
    // estado a `inactivo`, remontándola en un ciclo de peticiones.
    effect(
      () => {
        const autenticado = this.autenticacion.estaAutenticado();
        const estadoIdentidad = this.autenticacion.estadoIdentidad();
        const debeIniciar = this.debeIniciarCampana();
        untracked(() =>
          this.sincronizarCampana(autenticado, estadoIdentidad, debeIniciar),
        );
      },
      { allowSignalWrites: true },
    );

    // Feature 016, AC-27: el contador de acciones de «Pedidos» arranca y para
    // con la sesión desde la shell, que es el único componente persistente.
    // Comparte el hub y el agrupador con la campana, pero mantiene su propio
    // GET y su propio estado: no abre una conexión nueva.
    effect(
      () => {
        const autenticado = this.autenticacion.estaAutenticado();
        const estadoIdentidad = this.autenticacion.estadoIdentidad();
        const debeIniciar = this.debeIniciarAccionesPendientes();
        untracked(() =>
          this.sincronizarAccionesPendientes(
            autenticado,
            estadoIdentidad,
            debeIniciar,
          ),
        );
      },
      { allowSignalWrites: true },
    );
  }

  ngOnDestroy(): void {
    // Red de seguridad: si la shell se destruye con la sesión abierta, no
    // quedan conexión, temporizadores ni reintentos pendientes.
    this.tiempoReal.detener();
    this.notificaciones.detener();
    this.accionesPendientes.detener();
  }

  readonly titulo = 'CompuStock ERP';

  /** `sidebarAbierto` es un signal, no un booleano mutable: el toggle re-renderiza solo. */
  readonly sidebarAbierto = signal(true);

  /**
   * Estado derivado de la identidad local (`/auth/me`) para la presentación.
   *
   * Son `computed()` sobre las señales del servicio: la vista nunca lee datos
   * quemados ni el perfil de Clerk. Mostrar el rol es solo informativo; aquí no
   * se evalúan permisos, no se filtran elementos ni se redirige por rol.
   */
  readonly nombreCompleto = computed(() => {
    const identidad = this.autenticacion.identidad();
    return identidad ? `${identidad.nombre} ${identidad.apellido}` : null;
  });

  readonly correoLocal = computed(() => this.autenticacion.identidad()?.correo ?? null);

  readonly rolLegible = computed(() => this.autenticacion.identidad()?.rol ?? null);

  /**
   * Contexto institucional derivado de `/auth/me` (Feature 008, AC-17/AC-19).
   *
   * Para Administrador, Bodeguero y Solicitante es el nombre de su institución
   * efectiva; para Superadmin, cuya `institucion` es `null`, es un contexto
   * global explícito ("Todas las instituciones"), no un vacío. Es informativo:
   * la vista solo lo presenta, no autoriza ni permite elegir ámbito.
   */
  readonly contextoInstitucional = computed(() => {
    const identidad = this.autenticacion.identidad();
    if (!identidad) {
      return null;
    }
    if (identidad.institucion) {
      return identidad.institucion.nombre;
    }
    return identidad.rol === 'Superadmin' ? 'Todas las instituciones' : null;
  });

  /**
   * Contexto organizacional derivado de `/auth/me` (Feature 008, AC-22/AC-23).
   *
   * El Bodeguero muestra la sede donde opera; el Solicitante, su departamento y
   * la sede de ese departamento. Administrador y Superadmin no reciben badges
   * nuevos. Cuando el rol aplica pero la asignación falta, el badge se muestra
   * con `—` (D-10): la ausencia queda visible y no bloquea la sesión. Es
   * informativo: la vista solo lo presenta, no autoriza ni permite elegirlo.
   */
  readonly mostrarSede = computed(() =>
    rolPuedeVerSede(this.autenticacion.identidad()?.rol ?? null),
  );

  readonly mostrarDepartamento = computed(() =>
    rolPuedeVerDepartamento(this.autenticacion.identidad()?.rol ?? null),
  );

  readonly contextoSede = computed(() => {
    if (!this.mostrarSede()) {
      return null;
    }
    return this.autenticacion.identidad()?.sede?.nombre ?? '—';
  });

  readonly contextoDepartamento = computed(() => {
    if (!this.mostrarDepartamento()) {
      return null;
    }
    return this.autenticacion.identidad()?.departamento?.nombre ?? '—';
  });

  /**
   * `true` si el rol puede acceder al área administrativa. Solo oculta el
   * enlace de la navegación (AC-3): la ruta sigue protegida por el guard de rol,
   * de modo que un acceso directo no depende de este control de interfaz.
   */
  readonly puedeAdministrar = computed(() =>
    rolPuedeAdministrar(this.autenticacion.identidad()?.rol ?? null),
  );

  /**
   * `true` si el rol navega a las superficies de negocio (Feature 017, AC-15).
   *
   * El Superadmin queda fuera de dashboard, inventario y tickets: su superficie
   * es el portal `/control`. Solo oculta enlaces de la navegación; las rutas
   * siguen protegidas por el guard de rol, de modo que un acceso directo no
   * depende de este control de interfaz.
   */
  readonly puedeVerDashboard = computed(() =>
    rolPuedeVerDashboard(this.autenticacion.identidad()?.rol ?? null),
  );

  readonly puedeVerInventario = computed(() =>
    rolPuedeVerInventario(this.autenticacion.identidad()?.rol ?? null),
  );

  /** `true` si el rol puede navegar a `/tickets` (Feature 012, AC-3; 017, AC-15). */
  readonly puedeVerTickets = computed(() =>
    rolPuedeVerTickets(this.autenticacion.identidad()?.rol ?? null),
  );

  /**
   * `true` si el rol navega a la administración de compras (Feature 020, AC-13).
   *
   * Solo oculta enlaces de la navegación: la ruta sigue protegida por el guard
   * de rol y la API por la matriz central. El Bodeguero tiene su propia entrada
   * de recepción (T9), no esta.
   */
  readonly puedeVerCompras = computed(() =>
    rolPuedeVerComprasAdministracion(this.autenticacion.identidad()?.rol ?? null),
  );

  /**
   * `true` si el rol navega al panel de recepción de compras (Feature 020, AC-6).
   *
   * Solo el Bodeguero. Como el resto de la navegación, es comodidad de interfaz:
   * la ruta hija exige su rol y la API sigue siendo la frontera.
   */
  readonly puedeVerRecepcion = computed(() =>
    rolPuedeVerRecepcionCompras(this.autenticacion.identidad()?.rol ?? null),
  );

  /**
   * `true` si el rol es Superadmin, único con acceso al portal `/control`
   * (Feature 010, AC-15). Solo oculta el enlace de la navegación: la ruta sigue
   * protegida por `ControlSuperadminGuard` y el backend por la matriz central.
   */
  readonly puedeControl = computed(
    () => this.autenticacion.identidad()?.rol === 'Superadmin',
  );

  /**
   * URL actual como señal para el shell (Feature 016, T6). `Router.url` no es
   * señal y la campana no se muestra en el portal `/control`; se sigue
   * `NavigationEnd` y se parte de la URL vigente para el primer render.
   */
  private readonly urlActual = toSignal(
    this.router.events.pipe(
      filter((evento): evento is NavigationEnd => evento instanceof NavigationEnd),
      map((evento) => evento.urlAfterRedirects),
    ),
    { initialValue: this.router.url },
  );

  /** `true` si el portal de control está activo: la campana es del tenant. */
  private readonly portalControl = computed(() =>
    this.urlActual().startsWith('/control'),
  );

  /**
   * `true` si la campana corresponde a este usuario y superficie (Feature 016,
   * §10.1): los tres roles de negocio, nunca el Superadmin ni `/control`.
   */
  private readonly debeIniciarCampana = computed(
    () =>
      !this.portalControl() &&
      rolPuedeVerTickets(this.autenticacion.identidad()?.rol ?? null),
  );

  /**
   * `true` si la campana se pinta. Un 403 de capacidad `tickets` deja el
   * servicio en `oculta` y la campana desaparece sin error visible (spec §10.3).
   */
  readonly mostrarCampana = computed(
    () =>
      this.debeIniciarCampana() && this.notificaciones.estado() !== 'oculta',
  );

  /**
   * `true` si el contador de acciones corresponde a este usuario y superficie
   * (Feature 016, AC-27): los tres roles de negocio, nunca el Superadmin ni
   * `/control`. El servicio no consulta para el Superadmin.
   */
  private readonly debeIniciarAccionesPendientes = computed(
    () => !this.portalControl() && this.puedeVerTickets(),
  );

  /**
   * `true` si el badge de «Pedidos» se pinta: hay acciones y el `GET` no quedó
   * oculto por un 401/403 de `tickets`. `0` no pinta badge (spec §10.4).
   */
  readonly mostrarBadgeAcciones = computed(
    () =>
      this.debeIniciarAccionesPendientes() &&
      !this.accionesPendientes.oculto() &&
      this.accionesPendientes.total() > 0,
  );

  /** Badge: `0` se oculta y desde 100 muestra `99+` (spec §10.4). */
  readonly etiquetaBadgeAcciones = computed(() => {
    const total = this.accionesPendientes.total();
    return total > 99 ? '99+' : `${total}`;
  });

  /** «1 acción pendiente» / «N acciones pendientes» con el número real. */
  readonly descripcionAccionesPendientes = computed(() => {
    const total = this.accionesPendientes.total();
    return total === 1 ? '1 acción pendiente' : `${total} acciones pendientes`;
  });

  /**
   * Nombre accesible del enlace «Pedidos»: incluye el número real aunque el
   * badge muestre `99+`; sin acciones queda solo el texto visible.
   */
  readonly etiquetaEnlacePedidos = computed(() =>
    this.mostrarBadgeAcciones()
      ? `Pedidos: ${this.descripcionAccionesPendientes()}`
      : 'Pedidos',
  );

  /** Región `aria-live` que anuncia el cambio del contador (spec §10.4). */
  readonly anuncioBadgeAcciones = computed(() =>
    this.mostrarBadgeAcciones()
      ? `Tienes ${this.descripcionAccionesPendientes()}`
      : '',
  );

  /** Inicial del nombre normalizada a mayúscula; `null` sin identidad resuelta. */
  readonly inicialNombre = computed(() => {
    const nombre = this.autenticacion.identidad()?.nombre?.trim();
    return nombre ? nombre.charAt(0).toUpperCase() : null;
  });

  /**
   * Marcador neutro mientras la identidad carga o no está disponible. No tiene
   * forma de identidad real (ni nombre plausible ni rol supuesto).
   */
  readonly etiquetaIdentidad = computed(() => {
    switch (this.autenticacion.estadoIdentidad()) {
      case 'cargando':
        return 'Cargando identidad';
      case 'no_disponible':
        return 'Identidad no disponible';
      default:
        return null;
    }
  });

  /**
   * Arranca la campana solo con sesión, identidad resuelta y superficie de
   * negocio; la detiene al cerrar la sesión. `iniciar()` es idempotente y no
   * abre una conexión propia: se engancha al hub de la 028 (spec §10.3).
   */
  private sincronizarCampana(
    autenticado: boolean,
    estadoIdentidad: EstadoIdentidad,
    debeIniciar: boolean,
  ): void {
    if (autenticado && estadoIdentidad === 'disponible' && debeIniciar) {
      this.notificaciones.iniciar();
    } else if (!autenticado) {
      this.notificaciones.detener();
    }
  }

  /**
   * Arranca el contador solo con sesión, identidad resuelta y superficie de
   * negocio; lo detiene al cerrar la sesión. `iniciar()` es idempotente y no
   * abre una conexión propia: se engancha al hub de la 028 (AC-27).
   */
  private sincronizarAccionesPendientes(
    autenticado: boolean,
    estadoIdentidad: EstadoIdentidad,
    debeIniciar: boolean,
  ): void {
    if (autenticado && estadoIdentidad === 'disponible' && debeIniciar) {
      this.accionesPendientes.iniciar();
    } else if (!autenticado) {
      this.accionesPendientes.detener();
    }
  }

  alternarSidebar(): void {
    this.sidebarAbierto.update((abierto) => !abierto);
  }

  /** Cierra la sesión de Clerk y vuelve al login. */
  cerrarSesion(): void {
    void this.autenticacion.cerrarSesion().then(() => this.router.navigate(['/login']));
  }
}