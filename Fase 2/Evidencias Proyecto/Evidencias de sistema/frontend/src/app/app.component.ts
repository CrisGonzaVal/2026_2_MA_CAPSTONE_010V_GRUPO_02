import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnDestroy,
  computed,
  effect,
  inject,
  signal,
  untracked,
  viewChild,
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
import {
  atraparTabulacion,
  obtenerEnfocables,
} from './shared/utils/foco-dialogo';

/** Tramo responsive del shell (Feature 031, D-3). */
export type Tramo = 'movil' | 'tablet' | 'escritorio';

const CONSULTA_TABLET = '(min-width: 768px)';
const CONSULTA_ESCRITORIO = '(min-width: 1024px)';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    NgTemplateOutlet,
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
  private readonly anfitrion: ElementRef<HTMLElement> = inject(ElementRef);

  constructor() {
    // Feature 031, T2: el tramo se deriva de dos consultas de ancho. Se crean
    // antes que el resto de la shell para que el estado inicial sea el del
    // tramo real; `escritorio` es el valor compatible con el layout actual.
    this.consultaTablet = window.matchMedia(CONSULTA_TABLET);
    this.consultaEscritorio = window.matchMedia(CONSULTA_ESCRITORIO);
    this.suscribirMedia();
    this.actualizarTramo();

    // Feature 028/031, corrección post-smoke: el hub SSE solo se abre para los
    // roles de negocio fuera de `/control`. El Superadmin no tiene tenant y el
    // `GET /eventos/` respondería 403 en cada recarga. La campana y el contador
    // comparten la misma condición de superficie.
    effect(
      () => {
        const autenticado = this.autenticacion.estaAutenticado();
        const estadoIdentidad = this.autenticacion.estadoIdentidad();
        const debeIniciar = this.debeIniciarTiempoReal();
        untracked(() =>
          this.sincronizarTiempoReal(autenticado, estadoIdentidad, debeIniciar),
        );
      },
      { allowSignalWrites: true },
    );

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

    // Feature 031, T4: el `<dialog>` móvil se sincroniza con `panelMovilAbierto`.
    // `showModal()` es obligatorio (D-5): el top layer escapa del
    // `contain:paint` del shell y aporta backdrop, Escape y confinamiento nativo.
    effect(() => {
      const abierto = this.panelMovilAbierto();
      const nativo = this.dialogoMenu()?.nativeElement;
      if (!nativo) {
        return;
      }
      if (abierto && !nativo.open) {
        nativo.showModal();
        this.enfocarCierreMenu(nativo);
      } else if (!abierto && nativo.open) {
        nativo.close();
      }
    });
  }

  ngOnDestroy(): void {
    // Feature 031, T2: sin listeners de ancho no queda lógica reactiva viva.
    this.dessuscribirMedia();
    // AC-13: no debe quedar un foco diferido apuntando a una shell destruida.
    this.limpiarTemporizadorFoco();
    // T4: la shell no se destruye con el diálogo abierto.
    const dialogo = this.dialogoMenu()?.nativeElement;
    if (dialogo?.open) {
      dialogo.close();
    }
    this.panelMovilAbierto.set(false);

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
   * Tramo responsive vigente (Feature 031, D-3). Arranca en `escritorio` por
   * compatibilidad con el layout actual y el constructor lo corrige una vez con
   * `matchMedia` (D-9).
   */
  readonly tramo = signal<Tramo>('escritorio');

  readonly esMovil = computed(() => this.tramo() === 'movil');
  readonly esTablet = computed(() => this.tramo() === 'tablet');
  readonly esEscritorio = computed(() => this.tramo() === 'escritorio');

  /**
   * Estado del panel móvil superpuesto. Es independiente de `sidebarAbierto`
   * para que un cambio de tramo no mezcle ambos estados (D-4).
   */
  readonly panelMovilAbierto = signal(false);

  /** `<dialog>` del menú móvil (031, T4). Opcional: vive en el DOM siempre. */
  readonly dialogoMenu = viewChild<ElementRef<HTMLDialogElement>>('dialogoMenu');

  /** Disparador de la cabecera; solo se pinta en móvil. */
  readonly disparadorMenu =
    viewChild<ElementRef<HTMLButtonElement>>('disparadorMenu');

  /** Consultas de ancho que definen el tramo; se crean en el constructor. */
  private readonly consultaTablet: MediaQueryList;
  private readonly consultaEscritorio: MediaQueryList;

  /** Temporizador del foco diferido al cruzar de tramo (AC-13). */
  private temporizadorFoco: ReturnType<typeof setTimeout> | null = null;

  /**
   * Listener estable de `change`: la misma referencia debe usarse al suscribir
   * y al desuscribir en `ngOnDestroy`.
   */
  private readonly alCambiarMedia = (): void => this.actualizarTramo();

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
   * `true` si el hub SSE corresponde a este usuario y superficie (Feature 028 y
   * corrección post-smoke de la 031): los tres roles de negocio, nunca el
   * Superadmin ni `/control`. El Superadmin no tiene tenant y el `GET /eventos/`
   * respondería 403.
   */
  private readonly debeIniciarTiempoReal = computed(
    () => !this.portalControl() && this.puedeVerTickets(),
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
   * Arranca el hub solo con sesión, identidad resuelta y superficie de negocio;
   * lo detiene al cerrar la sesión o cuando el rol/superficie deja de aplicar
   * (Superadmin, `/control`). `iniciar()` es idempotente y no abre una conexión
   * propia: es el hub de la 028.
   */
  private sincronizarTiempoReal(
    autenticado: boolean,
    estadoIdentidad: EstadoIdentidad,
    debeIniciar: boolean,
  ): void {
    if (autenticado && estadoIdentidad === 'disponible' && debeIniciar) {
      this.tiempoReal.iniciar();
    } else if (!autenticado || !debeIniciar) {
      this.tiempoReal.detener();
    }
  }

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

  /**
   * Tramo vigente según las dos consultas (Feature 031, D-3). Es pura: no muta
   * estado y se puede probar directamente con el doble de `matchMedia`.
   */
  calcularTramo(): Tramo {
    if (this.consultaEscritorio.matches) {
      return 'escritorio';
    }
    return this.consultaTablet.matches ? 'tablet' : 'movil';
  }

  /**
   * Recalcula el tramo y, solo si cambió, lo aplica. Dentro del mismo tramo se
   * respeta la elección del usuario (D-4): el toggle no se resetea.
   *
   * AC-13: si el foco estaba en el panel móvil o en el `aside`, el control que
   * desaparece al cambiar de tramo se lleva el foco consigo. Se captura antes de
   * tocar señales y se enfoca el control equivalente cuando Angular ya renderizó
   * el tramo nuevo.
   */
  private actualizarTramo(): void {
    const nuevo = this.calcularTramo();
    if (nuevo === this.tramo()) {
      return;
    }
    const focoEnMenu = this.focoDentroDe('#menu-movil') || this.focoDentroDe('aside');
    this.tramo.set(nuevo);
    this.aplicarTramo(nuevo);
    if (focoEnMenu) {
      this.programarFocoDelTramo(nuevo);
    }
  }

  /** `true` si el elemento activo está dentro del contenedor indicado. */
  private focoDentroDe(selector: string): boolean {
    const activo = document.activeElement;
    return activo instanceof Element && activo.closest(selector) !== null;
  }

  /**
   * Difiere el foco al siguiente turno para que Angular haya renderizado el
   * control del tramo nuevo: el disparador en móvil, el toggle en tablet y
   * escritorio (AC-13).
   */
  private programarFocoDelTramo(nuevo: Tramo): void {
    this.limpiarTemporizadorFoco();
    this.temporizadorFoco = setTimeout(() => {
      this.temporizadorFoco = null;
      if (nuevo === 'movil') {
        this.disparadorMenu()?.nativeElement.focus();
        return;
      }
      this.anfitrion.nativeElement
        .querySelector<HTMLButtonElement>(
          'button[aria-label="Mostrar u ocultar el menu lateral"]',
        )
        ?.focus();
    }, 0);
  }

  private limpiarTemporizadorFoco(): void {
    if (this.temporizadorFoco !== null) {
      clearTimeout(this.temporizadorFoco);
      this.temporizadorFoco = null;
    }
  }

  /**
   * Estado por tramo (D-4): móvil y tablet arrancan con la barra compacta y el
   * panel cerrado; escritorio, expandido. El panel móvil es independiente de la
   * barra, pero un cambio de tramo siempre lo cierra.
   */
  private aplicarTramo(nuevo: Tramo): void {
    this.panelMovilAbierto.set(false);
    this.sidebarAbierto.set(nuevo === 'escritorio');
  }

  /** Foco inicial del panel: el botón de cierre o el primer enfocable. */
  private enfocarCierreMenu(nativo: HTMLDialogElement): void {
    const cerrar = nativo.querySelector<HTMLElement>('[data-cerrar-menu]');
    if (cerrar !== null) {
      cerrar.focus();
      return;
    }
    obtenerEnfocables(nativo)[0]?.focus();
  }

  /** Suscribe `change` con `addEventListener` y respaldo `addListener` (D-9). */
  private suscribirMedia(): void {
    this.suscribirConsulta(this.consultaTablet);
    this.suscribirConsulta(this.consultaEscritorio);
  }

  private suscribirConsulta(consulta: MediaQueryList): void {
    if (typeof consulta.addEventListener === 'function') {
      consulta.addEventListener('change', this.alCambiarMedia);
    } else {
      consulta.addListener(this.alCambiarMedia);
    }
  }

  /** Quita los listeners de ambas consultas al destruir la shell (T2). */
  private dessuscribirMedia(): void {
    this.dessuscribirConsulta(this.consultaTablet);
    this.dessuscribirConsulta(this.consultaEscritorio);
  }

  private dessuscribirConsulta(consulta: MediaQueryList): void {
    if (typeof consulta.removeEventListener === 'function') {
      consulta.removeEventListener('change', this.alCambiarMedia);
    } else {
      consulta.removeListener(this.alCambiarMedia);
    }
  }

  /** Abre el panel móvil; el efecto abre el `<dialog>` con `showModal()`. */
  abrirPanelMovil(): void {
    if (!this.esMovil()) {
      return;
    }
    this.panelMovilAbierto.set(true);
  }

  /**
   * Cierra el panel móvil. Cierra primero el `<dialog>` nativo para que el
   * foco pueda volver al disparador, que deja de ser inerte.
   */
  cerrarPanelMovil(restaurarFoco = true): void {
    const nativo = this.dialogoMenu()?.nativeElement;
    if (nativo?.open) {
      nativo.close();
    }
    this.panelMovilAbierto.set(false);
    if (restaurarFoco) {
      this.disparadorMenu()?.nativeElement.focus();
    }
  }

  /** `Esc`: se intercepta para cerrar por el mismo camino y restaurar el foco. */
  alCancelarMenu(evento: Event): void {
    evento.preventDefault();
    this.cerrarPanelMovil();
  }

  /** Sincroniza la señal si el navegador cierra el diálogo por su cuenta. */
  alCerrarMenuNativo(): void {
    this.panelMovilAbierto.set(false);
  }

  /** Clic en el fondo: el navegador lo entrega al propio `<dialog>`. */
  alClicFondoMenu(evento: MouseEvent): void {
    if (evento.target === this.dialogoMenu()?.nativeElement) {
      this.cerrarPanelMovil();
    }
  }

  /** En móvil, activar un enlace del menú cierra el panel antes de navegar. */
  alClicNavegacion(evento: MouseEvent): void {
    if (!this.esMovil()) {
      return;
    }
    const objetivo = evento.target;
    if (objetivo instanceof Element && objetivo.closest('a') !== null) {
      this.cerrarPanelMovil();
    }
  }

  /** Tab/Shift+Tab quedan atrapados dentro del diálogo (AC-7). */
  alPresionarTeclaMenu(evento: KeyboardEvent): void {
    const nativo = this.dialogoMenu()?.nativeElement;
    if (nativo) {
      atraparTabulacion(evento, nativo);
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