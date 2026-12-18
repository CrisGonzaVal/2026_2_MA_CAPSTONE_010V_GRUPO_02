import { WritableSignal, signal } from '@angular/core';
import { ComponentFixture, TestBed, fakeAsync, tick } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';

import { AppComponent } from './app.component';
import { routes } from './app.routes';
import { AccionesPendientesService } from './core/services/acciones-pendientes.service';
import { AutenticacionService, EstadoIdentidad } from './core/services/auth.service';
import {
  EstadoNotificaciones,
  NotificacionService,
} from './core/services/notificacion.service';
import { TiempoRealService } from './core/services/tiempo-real.service';
import {
  DepartamentoEfectivo,
  IdentidadAutenticada,
  InstitucionEfectiva,
  Notificacion,
  SedeEfectiva,
} from './shared/interfaces';
import {
  instalarMatchMediaFalso,
  type ControlMatchMediaFalso,
  type TramoPrueba,
} from '../testing/match-media-falso';

/**
 * Institución efectiva de la identidad limitada (Feature 008, AC-17). Procede de
 * `GET /auth/me` y la vista solo la presenta como contexto.
 */
const INSTITUCION: InstitucionEfectiva = {
  institucion_id: 'inst-los-alpes',
  nombre: 'Los Alpes',
};

/** Contexto organizacional del Bodeguero y del Solicitante (AC-22). */
const SEDE: SedeEfectiva = {
  sede_id: 2,
  nombre: 'Sede Maipú',
};

const DEPARTAMENTO: DepartamentoEfectivo = {
  departamento_id: 6,
  nombre: 'Biblioteca',
};

/**
 * Identidad local de prueba (`/auth/me`), equivalente a la usuaria real de la
 * semilla: debe presentarse como "Camila Fernandez",
 * "camila.fernandez@losalpes.cl" y rol legible "Administrador".
 */
const IDENTIDAD_RESUELTA: IdentidadAutenticada = {
  usuario_id: 1,
  sub: 'user_de_prueba',
  nombre: 'Camila',
  apellido: 'Fernandez',
  correo: 'camila.fernandez@losalpes.cl',
  rol: 'Administrador',
  institucion: INSTITUCION,
  sede: null,
  departamento: null,
};

/** Valores ficticios que el layout antiguo mostraba quemados (AC-16 / D-14). */
const DATOS_FICTICIOS = [
  'Super Administrator',
  'admin@compustock.cl',
  'Superadmin',
];

describe('AppComponent', () => {
  let autenticacionFalsa: {
    cerrarSesion: jasmine.Spy;
    estaAutenticado: WritableSignal<boolean>;
    identidad: WritableSignal<IdentidadAutenticada | null>;
    estadoIdentidad: WritableSignal<EstadoIdentidad>;
  };

  /** Doble del hub raíz: registra arranque y parada sin abrir `fetch`. */
  let tiempoRealFalso: {
    iniciar: jasmine.Spy;
    detener: jasmine.Spy;
  };

  /**
   * Doble de `NotificacionService` (016, T6). La shell solo lo arranca/para y
   * lee su `estado`; el componente de la campana consume las señales. Con el
   * doble no queda ninguna petición HTTP pendiente (el servicio real hace
   * `GET /notificaciones/` al arrancar).
   */
  let notificacionesFalso: {
    noLeidas: WritableSignal<number>;
    notificaciones: WritableSignal<Notificacion[]>;
    total: WritableSignal<number>;
    cargando: WritableSignal<boolean>;
    error: WritableSignal<string | null>;
    estado: WritableSignal<EstadoNotificaciones>;
    iniciar: jasmine.Spy;
    detener: jasmine.Spy;
    obtener: jasmine.Spy;
    marcarLeida: jasmine.Spy;
    marcarTodas: jasmine.Spy;
    cargarMas: jasmine.Spy;
  };

  /**
   * Doble de `matchMedia` (031, T2/D-9). Se instala en escritorio antes de
   * crear cualquier componente para que los casos históricos del shell midan lo
   * mismo que antes, sin depender del viewport de Karma (800×600).
   */
  let controlMedia: ControlMatchMediaFalso;

  /**
   * Doble de `AccionesPendientesService` (016, AC-27). La shell lo arranca y
   * lo para y lee sus cuatro señales; con el doble no queda ningún
   * `GET /tickets/acciones-pendientes` pendiente.
   */
  let accionesPendientesFalso: {
    total: WritableSignal<number>;
    cargando: WritableSignal<boolean>;
    error: WritableSignal<string | null>;
    oculto: WritableSignal<boolean>;
    iniciar: jasmine.Spy;
    detener: jasmine.Spy;
    obtener: jasmine.Spy;
  };

  beforeEach(async () => {
    controlMedia = instalarMatchMediaFalso('escritorio');

    autenticacionFalsa = {
      cerrarSesion: jasmine.createSpy('cerrarSesion').and.resolveTo(undefined),
      estaAutenticado: signal(true),
      identidad: signal<IdentidadAutenticada | null>(IDENTIDAD_RESUELTA),
      estadoIdentidad: signal<EstadoIdentidad>('disponible'),
    };

    tiempoRealFalso = {
      iniciar: jasmine.createSpy('iniciar'),
      detener: jasmine.createSpy('detener'),
    };

    notificacionesFalso = {
      noLeidas: signal(0),
      notificaciones: signal<Notificacion[]>([]),
      total: signal(0),
      cargando: signal(false),
      error: signal<string | null>(null),
      estado: signal<EstadoNotificaciones>('conectado'),
      iniciar: jasmine.createSpy('iniciar'),
      detener: jasmine.createSpy('detener'),
      obtener: jasmine.createSpy('obtener'),
      marcarLeida: jasmine.createSpy('marcarLeida'),
      marcarTodas: jasmine.createSpy('marcarTodas'),
      cargarMas: jasmine.createSpy('cargarMas'),
    };

    accionesPendientesFalso = {
      total: signal(0),
      cargando: signal(false),
      error: signal<string | null>(null),
      oculto: signal(false),
      iniciar: jasmine.createSpy('iniciar'),
      detener: jasmine.createSpy('detener'),
      obtener: jasmine.createSpy('obtener'),
    };

    await TestBed.configureTestingModule({
      imports: [AppComponent],
      // `AppComponent` usa `routerLink`/`router-outlet`, asi que sin el router
      //-provider los enlaces no se pueden resolver y el fixture falla al crear.
      providers: [
        provideRouter(routes),
        // La shell no guarda token local: consume la sesion/identidad de Clerk
        // como señales. En la prueba se sustituyen por señales dobles.
        { provide: AutenticacionService, useValue: autenticacionFalsa },
        // Feature 028: la shell arranca el hub raíz; el doble evita una
        // conexión real y permite contar los arranques.
        { provide: TiempoRealService, useValue: tiempoRealFalso },
        // Feature 016: la campana se arranca desde la shell; el doble evita el
        // `GET /notificaciones/` y deja el test sin peticiones pendientes.
        { provide: NotificacionService, useValue: notificacionesFalso },
        // Feature 016, AC-27: el contador de «Pedidos» también se arranca desde
        // la shell; el doble evita su GET y permite contar arranques y paradas.
        { provide: AccionesPendientesService, useValue: accionesPendientesFalso },
      ],
    }).compileComponents();
  });

  afterEach(() => {
    controlMedia?.restaurar();
  });

  function crearYRenderizar(): HTMLElement {
    const fixture = TestBed.createComponent(AppComponent);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  /**
   * Reinstala el doble de `matchMedia` con el tramo pedido y crea la shell ya
   * renderizada. Los casos de la 031 que necesitan otro tramo lo usan para no
   * depender del escritorio del `beforeEach` (D-9).
   */
  function montarFixtureEnTramo(
    tramo: TramoPrueba,
  ): ComponentFixture<AppComponent> {
    controlMedia.restaurar();
    controlMedia = instalarMatchMediaFalso(tramo);
    const fixture = TestBed.createComponent(AppComponent);
    fixture.detectChanges();
    return fixture;
  }

  function montarEnTramo(tramo: TramoPrueba): HTMLElement {
    return montarFixtureEnTramo(tramo).nativeElement as HTMLElement;
  }

  it('should create the app', () => {
    const fixture = TestBed.createComponent(AppComponent);
    expect(fixture.componentInstance).toBeTruthy();
  });

  it('debe exponer el titulo del sistema', () => {
    const fixture = TestBed.createComponent(AppComponent);
    expect(fixture.componentInstance.titulo).toEqual('CompuStock ERP');
  });

  it('debe renderizar el encabezado principal', () => {
    const compilado = crearYRenderizar();
    expect(compilado.querySelector('h1')?.textContent).toContain(
      'Sistema de Gestión de Insumos',
    );
  });

  it('el shell no scrollea la página y el sidebar scrollea internamente', () => {
    const compilado = crearYRenderizar();
    const shell = compilado.querySelector('.flex.h-screen') as HTMLElement | null;
    const navegacion = compilado.querySelector(
      'nav[aria-label="Navegacion principal"]'
    ) as HTMLElement | null;
    const principal = compilado.querySelector('main') as HTMLElement | null;

    expect(shell).not.toBeNull();
    expect(navegacion).not.toBeNull();
    expect(principal).not.toBeNull();
    expect(shell!.classList.contains('overflow-hidden')).toBe(true);
    // El scroll interno del main no debe contribuir al documento.
    expect(shell!.classList.contains('[contain:paint]')).toBe(true);
    expect(navegacion!.classList.contains('overflow-y-auto')).toBe(true);
    expect(navegacion!.classList.contains('min-h-0')).toBe(true);
    // El main conserva su scroll interno; no se toca en esta corrección.
    expect(principal!.classList.contains('overflow-y-auto')).toBe(true);
  });

  it('debe alternar el menu lateral', () => {
    const fixture = TestBed.createComponent(AppComponent);
    const app = fixture.componentInstance;

    expect(app.sidebarAbierto()).toBeTrue();
    app.alternarSidebar();
    expect(app.sidebarAbierto()).toBeFalse();
    app.alternarSidebar();
    expect(app.sidebarAbierto()).toBeTrue();
  });

  it('cerrar sesion vuelve al login', async () => {
    const router = TestBed.inject(Router);
    spyOn(router, 'navigate');
    const fixture = TestBed.createComponent(AppComponent);

    fixture.componentInstance.cerrarSesion();
    await fixture.whenStable();

    expect(autenticacionFalsa.cerrarSesion).toHaveBeenCalled();
    expect(router.navigate).toHaveBeenCalledWith(['/login']);
  });

  describe('identidad local en el layout (AC-16)', () => {
    it('presenta nombre completo, correo local y rol legible sin datos ficticios', () => {
      const compilado = crearYRenderizar();
      const texto = compilado.textContent ?? '';

      expect(texto).toContain('Camila Fernandez');
      expect(texto).toContain('camila.fernandez@losalpes.cl');
      expect(texto).toContain('Administrador');

      for (const ficticio of DATOS_FICTICIOS) {
        expect(texto).not.toContain(ficticio);
      }
    });

    it('deriva el nombre completo y el rol de la identidad resuelta', () => {
      const fixture = TestBed.createComponent(AppComponent);
      const app = fixture.componentInstance;

      expect(app.nombreCompleto()).toEqual('Camila Fernandez');
      expect(app.correoLocal()).toEqual('camila.fernandez@losalpes.cl');
      expect(app.rolLegible()).toEqual('Administrador');
    });

    it('muestra en el avatar la inicial del nombre normalizada a mayúscula', () => {
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const app = fixture.componentInstance;

      expect(app.inicialNombre()).toEqual('C');

      // El avatar recibe la inicial, no una letra fija.
      const avatar = fixture.nativeElement.querySelector(
        '.w-10.h-10.rounded-full',
      ) as HTMLElement | null;
      expect(avatar?.textContent?.trim()).toEqual('C');
    });

    it('normaliza a mayúscula un nombre en minúscula', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        nombre: 'camila',
      });
      const fixture = TestBed.createComponent(AppComponent);

      expect(fixture.componentInstance.inicialNombre()).toEqual('C');
    });

    it('mientras carga la identidad muestra un marcador neutro sin parecer usuario', () => {
      autenticacionFalsa.identidad.set(null);
      autenticacionFalsa.estadoIdentidad.set('cargando');
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const texto = (fixture.nativeElement as HTMLElement).textContent ?? '';

      expect(texto).toContain('Cargando identidad');
      expect(fixture.componentInstance.inicialNombre()).toBeNull();
      expect(fixture.componentInstance.nombreCompleto()).toBeNull();
      expect(fixture.componentInstance.rolLegible()).toBeNull();

      for (const ficticio of DATOS_FICTICIOS) {
        expect(texto).not.toContain(ficticio);
      }
    });

    it('ante error o identidad no disponible muestra un marcador neutro', () => {
      autenticacionFalsa.identidad.set(null);
      autenticacionFalsa.estadoIdentidad.set('no_disponible');
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const texto = (fixture.nativeElement as HTMLElement).textContent ?? '';

      expect(texto).toContain('Identidad no disponible');
      expect(fixture.componentInstance.inicialNombre()).toBeNull();
      expect(fixture.componentInstance.rolLegible()).toBeNull();

      for (const ficticio of DATOS_FICTICIOS) {
        expect(texto).not.toContain(ficticio);
      }
    });

    it('sin sesion no muestra el marco de la app ni identidad ficticia', () => {
      autenticacionFalsa.estaAutenticado.set(false);
      autenticacionFalsa.identidad.set(null);
      autenticacionFalsa.estadoIdentidad.set('no_disponible');
      const compilado = crearYRenderizar();

      expect(compilado.querySelector('aside')).toBeNull();

      for (const ficticio of DATOS_FICTICIOS) {
        expect(compilado.textContent ?? '').not.toContain(ficticio);
      }
    });
  });

  /**
   * AC-3: el Solicitante no recibe el acceso administrativo en la navegación.
   * Es comodidad de interfaz; la ruta sigue protegida por el guard de rol.
   */
  describe('navegación por rol (AC-3)', () => {
    function destinos(compilado: HTMLElement): string[] {
      return Array.from(compilado.querySelectorAll('a')).map(
        (enlace) => enlace.getAttribute('href') ?? '',
      );
    }

    it('oculta el enlace de administración al Solicitante', () => {
      autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol: 'Solicitante' });
      const compilado = crearYRenderizar();

      expect(destinos(compilado)).not.toContain('/administracion');
      // Las demás secciones permitidas siguen visibles.
      expect(destinos(compilado)).toContain('/dashboard');
      expect(destinos(compilado)).toContain('/inventario');
      expect(destinos(compilado)).toContain('/tickets');
    });

    it('mantiene el enlace de administración solo al Administrador', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Administrador',
      });
      expect(destinos(crearYRenderizar())).toContain('/administracion');

      // Feature 017 (AC-15): la API tenant de administración niega al
      // Superadmin, así que su navegación no ofrece una pantalla muerta.
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Superadmin',
        institucion: null,
      });
      expect(destinos(crearYRenderizar())).not.toContain('/administracion');
    });

    /**
     * Feature 012, AC-3 y Feature 017, AC-15: el Superadmin solo conserva
     * `/control` como superficie. Dashboard, inventario, tickets y
     * administración se retiran de la navegación; las rutas siguen protegidas
     * por el guard de rol.
     */
    it('deja al Superadmin únicamente el portal /control en la navegación', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Superadmin',
        institucion: null,
      });
      const compilado = crearYRenderizar();

      for (const retirada of [
        '/dashboard',
        '/inventario',
        '/tickets',
        '/administracion',
        '/compras',
        '/compras/necesidades',
        '/compras/recepcion',
      ]) {
        expect(destinos(compilado)).withContext(retirada).not.toContain(retirada);
      }
      expect(destinos(compilado)).toContain('/control/dashboard');
      expect(destinos(compilado)).toContain('/control/instituciones');
    });

    /**
     * Feature 020, AC-13: la administración de compras es del Administrador. El
     * Bodeguero tiene su propia entrada de recepción (T9), no estas; el
     * Superadmin solo opera proveedores por API.
     */
    it('ofrece las entradas de compras solo al Administrador', () => {
      autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol: 'Administrador' });
      const admin = destinos(crearYRenderizar());
      expect(admin).toContain('/compras');
      expect(admin).toContain('/compras/necesidades');

      for (const rol of ['Bodeguero', 'Solicitante', 'Superadmin']) {
        autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol });
        const destinosRol = destinos(crearYRenderizar());
        expect(destinosRol).withContext(rol).not.toContain('/compras');
        expect(destinosRol).withContext(rol).not.toContain('/compras/necesidades');
      }
    });

    /**
     * Feature 020, AC-6 (T9): la recepción de compras es del Bodeguero. El
     * Administrador no la ve; el Solicitante tampoco.
     */
    it('ofrece la recepción de compras solo al Bodeguero', () => {
      autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol: 'Bodeguero' });
      const bodega = destinos(crearYRenderizar());
      expect(bodega).toContain('/compras/recepcion');
      expect(bodega).not.toContain('/compras');

      for (const rol of ['Administrador', 'Solicitante', 'Superadmin']) {
        autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol });
        expect(destinos(crearYRenderizar()))
          .withContext(rol)
          .not.toContain('/compras/recepcion');
      }
    });

    it('mantiene el enlace de tickets a los roles de negocio', () => {
      for (const rol of ['Administrador', 'Bodeguero', 'Solicitante']) {
        autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol });
        const compilado = crearYRenderizar();

        expect(destinos(compilado)).withContext(rol).toContain('/tickets');
      }
    });
  });

  /**
   * AC-17 / AC-19: el contexto institucional mostrado es el de `/auth/me`. Para
   * roles limitados es el nombre de su institución efectiva; para Superadmin,
   * cuyo `institucion` es `null`, es un contexto global explícito. La vista no
   * ofrece ningún selector ni trata el contexto como seguridad.
   */
  describe('contexto institucional (AC-17, AC-19)', () => {
    it('muestra el nombre de la institución efectiva del rol limitado', () => {
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const texto = (fixture.nativeElement as HTMLElement).textContent ?? '';

      expect(fixture.componentInstance.contextoInstitucional()).toEqual('Los Alpes');
      expect(texto).toContain('Los Alpes');
    });

    it('para Superadmin muestra un contexto global explícito, no vacío', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Superadmin',
        institucion: null,
      });
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const texto = (fixture.nativeElement as HTMLElement).textContent ?? '';

      expect(fixture.componentInstance.contextoInstitucional()).toEqual(
        'Todas las instituciones',
      );
      expect(texto).toContain('Todas las instituciones');
      // El nombre de una institución concreta no se usa para Superadmin.
      expect(texto).not.toContain('Los Alpes');
    });

    it('un rol limitado sin institución resuelta no muestra un contexto global', () => {
      autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, institucion: null });
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();

      // Solo Superadmin declara el contexto global; una institución ausente en
      // un rol limitado es una ausencia, no un ámbito global (AC-17).
      expect(fixture.componentInstance.contextoInstitucional()).toBeNull();
      expect((fixture.nativeElement as HTMLElement).textContent ?? '').not.toContain(
        'Todas las instituciones',
      );
    });

    it('mientras la identidad carga no muestra contexto institucional', () => {
      autenticacionFalsa.identidad.set(null);
      autenticacionFalsa.estadoIdentidad.set('cargando');
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();

      expect(fixture.componentInstance.contextoInstitucional()).toBeNull();
      expect((fixture.nativeElement as HTMLElement).textContent ?? '').not.toContain(
        'Los Alpes',
      );
    });

    it('no expone un selector ni una entrada de ámbito institucional', () => {
      const compilado = crearYRenderizar();

      expect(compilado.querySelector('select')).toBeNull();
      expect(compilado.querySelector('input')).toBeNull();
    });
  });

  /**
   * AC-22/AC-23: la cabecera presenta el contexto organizacional informativo de
   * `/auth/me`. El Bodeguero ve su sede; el Solicitante, su departamento y la
   * sede de ese departamento. La asignación faltante se muestra como `—` y los
   * roles a los que no aplica no reciben badges nuevos.
   */
  describe('contexto organizacional (AC-22, AC-23)', () => {
    function textoDe(compilado: HTMLElement): string {
      return compilado.textContent ?? '';
    }

    it('el Administrador no muestra badges de sede ni departamento', () => {
      const compilado = crearYRenderizar();

      expect(textoDe(compilado)).not.toContain('Sede:');
      expect(textoDe(compilado)).not.toContain('Departamento:');
      expect(compilado.querySelector('[data-testid="contexto-sede"]')).toBeNull();
      expect(
        compilado.querySelector('[data-testid="contexto-departamento"]'),
      ).toBeNull();
    });

    it('el Bodeguero muestra su sede y omite el departamento', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Bodeguero',
        sede: SEDE,
        departamento: null,
      });
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const texto = textoDe(fixture.nativeElement as HTMLElement);

      expect(fixture.componentInstance.contextoSede()).toEqual('Sede Maipú');
      expect(fixture.componentInstance.contextoDepartamento()).toBeNull();
      expect(texto).toContain('Sede: Sede Maipú');
      expect(texto).not.toContain('Departamento:');
      expect(
        (fixture.nativeElement as HTMLElement).querySelector(
          '[data-testid="contexto-sede"]',
        ),
      ).not.toBeNull();
      expect(
        (fixture.nativeElement as HTMLElement).querySelector(
          '[data-testid="contexto-departamento"]',
        ),
      ).toBeNull();
    });

    it('el Bodeguero sin sede muestra el badge con guion', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Bodeguero',
        sede: null,
        departamento: null,
      });
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const texto = textoDe(fixture.nativeElement as HTMLElement);

      expect(fixture.componentInstance.contextoSede()).toEqual('—');
      expect(texto).toContain('Sede: —');
      expect(texto).not.toContain('Departamento:');
    });

    it('el Solicitante muestra departamento y sede', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Solicitante',
        sede: SEDE,
        departamento: DEPARTAMENTO,
      });
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const texto = textoDe(fixture.nativeElement as HTMLElement);

      expect(fixture.componentInstance.contextoSede()).toEqual('Sede Maipú');
      expect(fixture.componentInstance.contextoDepartamento()).toEqual('Biblioteca');
      expect(texto).toContain('Sede: Sede Maipú');
      expect(texto).toContain('Departamento: Biblioteca');
      const compilado = fixture.nativeElement as HTMLElement;
      expect(
        compilado.querySelector('[data-testid="contexto-sede"]'),
      ).not.toBeNull();
      expect(
        compilado.querySelector('[data-testid="contexto-departamento"]'),
      ).not.toBeNull();
    });

    it('el Solicitante sin asignaciones muestra ambos badges con guion', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Solicitante',
        sede: null,
        departamento: null,
      });
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const texto = textoDe(fixture.nativeElement as HTMLElement);

      expect(texto).toContain('Sede: —');
      expect(texto).toContain('Departamento: —');
    });

    it('el Superadmin no recibe badges organizacionales', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Superadmin',
        institucion: null,
        sede: null,
        departamento: null,
      });
      const compilado = crearYRenderizar();

      expect(compilado.querySelector('[data-testid="contexto-sede"]')).toBeNull();
      expect(
        compilado.querySelector('[data-testid="contexto-departamento"]'),
      ).toBeNull();
    });

    it('no expone un selector ni una entrada de sede o departamento', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Solicitante',
        sede: SEDE,
        departamento: DEPARTAMENTO,
      });
      const compilado = crearYRenderizar();

      expect(compilado.querySelector('select')).toBeNull();
      expect(compilado.querySelector('input')).toBeNull();
    });
  });

  /**
   * Feature 028, AC-19/AC-22: la shell es el único punto de arranque del hub.
   *
   * `TiempoRealService` es `providedIn: 'root'` e idempotente, así que una sola
   * llamada por shell mantiene una conexión por pestaña aunque se navegue entre
   * rutas. El arranque y la parada se sincronizan desde la shell con la misma
   * condición de superficie que la campana (A/B/S fuera de `/control`); al
   * destruirse también se detiene como red de seguridad.
   */
  describe('arranque del hub en tiempo real (AC-19, AC-22)', () => {
    it('inicia el hub una sola vez al montar la shell', () => {
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      fixture.detectChanges();

      expect(tiempoRealFalso.iniciar).toHaveBeenCalledTimes(1);
      expect(tiempoRealFalso.detener).not.toHaveBeenCalled();
    });

    /**
     * Corrección post-smoke (07/Dic/2026): el Superadmin no tiene tenant y el
     * `GET /eventos/` responde 403. La shell no debe intentar abrir el hub.
     */
    it('no abre el hub SSE para el Superadmin', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Superadmin',
        institucion: null,
      });
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      TestBed.flushEffects();
      fixture.detectChanges();

      expect(tiempoRealFalso.iniciar).not.toHaveBeenCalled();
      expect(tiempoRealFalso.detener).toHaveBeenCalled();
    });

    it('detiene el hub si se pasa de un rol de negocio a Superadmin', () => {
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      expect(tiempoRealFalso.iniciar).toHaveBeenCalledTimes(1);

      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Superadmin',
        institucion: null,
      });
      fixture.detectChanges();
      TestBed.flushEffects();
      fixture.detectChanges();

      expect(tiempoRealFalso.iniciar).toHaveBeenCalledTimes(1);
      expect(tiempoRealFalso.detener).toHaveBeenCalledTimes(1);
    });

    it('abre el hub para Administrador, Bodeguero y Solicitante', () => {
      for (const rol of ['Administrador', 'Bodeguero', 'Solicitante']) {
        autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol });
        tiempoRealFalso.iniciar.calls.reset();
        tiempoRealFalso.detener.calls.reset();

        const fixture = TestBed.createComponent(AppComponent);
        fixture.detectChanges();
        TestBed.flushEffects();
        fixture.detectChanges();

        expect(tiempoRealFalso.iniciar)
          .withContext(rol)
          .toHaveBeenCalledTimes(1);
        expect(tiempoRealFalso.detener)
          .withContext(rol)
          .not.toHaveBeenCalled();

        fixture.destroy();
      }
    });

    it('no duplica el hub ni cambia el layout al navegar entre rutas', async () => {
      const router = TestBed.inject(Router);
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const compilado = fixture.nativeElement as HTMLElement;

      await router.navigateByUrl('/acceso-denegado');
      fixture.detectChanges();
      await router.navigateByUrl('/acceso-denegado?revision=2');
      fixture.detectChanges();

      expect(tiempoRealFalso.iniciar).toHaveBeenCalledTimes(1);

      const shell = compilado.querySelector('.flex.h-screen') as HTMLElement | null;
      const navegacion = compilado.querySelector(
        'nav[aria-label="Navegacion principal"]',
      ) as HTMLElement | null;
      expect(shell).not.toBeNull();
      expect(shell!.classList.contains('overflow-hidden')).toBe(true);
      expect(shell!.classList.contains('[contain:paint]')).toBe(true);
      expect(navegacion!.classList.contains('overflow-y-auto')).toBe(true);
    });

    it('al cerrar sesión detiene el hub y no lo reinicia; al destruir la shell no queda activo', async () => {
      const router = TestBed.inject(Router);
      spyOn(router, 'navigate');
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();

      autenticacionFalsa.estaAutenticado.set(false);
      fixture.componentInstance.cerrarSesion();
      await fixture.whenStable();
      fixture.detectChanges();

      // La shell detiene explícitamente el hub al perder la sesión y no lo
      // reabre después del cierre.
      expect(tiempoRealFalso.iniciar).toHaveBeenCalledTimes(1);
      expect(tiempoRealFalso.detener).toHaveBeenCalledTimes(1);

      // Red de seguridad: al desaparecer la shell no quedan timers ni reintentos.
      fixture.destroy();
      expect(tiempoRealFalso.detener).toHaveBeenCalledTimes(2);
    });
  });

  /**
   * Feature 016, T6/AC-14: la campana vive en la cabecera institucional al
   * extremo derecho, para los tres roles de negocio; el Superadmin y el portal
   * `/control` quedan fuera. La shell es quien arranca y para el servicio (no
   * el componente), para no caer en un ciclo cuando `oculta` la desmonta.
   */
  describe('campana de notificaciones (016, T6)', () => {
    function montar(): {
      fixture: ComponentFixture<AppComponent>;
      compilado: HTMLElement;
    } {
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      // El arranque de la campana vive en un `effect`; `detectChanges` no
      // siempre lo vacía en Angular 18 y la prueba lo fuerza explícitamente.
      TestBed.flushEffects();
      fixture.detectChanges();
      return { fixture, compilado: fixture.nativeElement as HTMLElement };
    }

    it('muestra la campana a Administrador, Bodeguero y Solicitante', () => {
      for (const rol of ['Administrador', 'Bodeguero', 'Solicitante']) {
        autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol });
        const { fixture, compilado } = montar();

        expect(compilado.querySelector('app-campana-notificaciones'))
          .withContext(rol)
          .not.toBeNull();
        expect(compilado.querySelector('[aria-label^="Notificaciones"]'))
          .withContext(rol)
          .not.toBeNull();

        fixture.destroy();
      }
    });

    it('no muestra la campana ni arranca el servicio al Superadmin', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Superadmin',
        institucion: null,
      });
      const { compilado } = montar();

      expect(compilado.querySelector('app-campana-notificaciones')).toBeNull();
      expect(notificacionesFalso.iniciar).not.toHaveBeenCalled();
    });

    it('no muestra la campana en el portal /control', () => {
      const router = TestBed.inject(Router);
      spyOnProperty(router, 'url', 'get').and.returnValue('/control/dashboard');
      autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol: 'Administrador' });
      const { compilado } = montar();

      expect(compilado.querySelector('app-campana-notificaciones')).toBeNull();
      expect(notificacionesFalso.iniciar).not.toHaveBeenCalled();
    });

    it('la coloca en el extremo derecho, después de los badges', () => {
      const { compilado } = montar();
      const contenedor = compilado.querySelector<HTMLElement>(
        'header div.justify-end',
      );

      expect(contenedor).not.toBeNull();
      expect(contenedor!.lastElementChild?.tagName).toBe(
        'APP-CAMPANA-NOTIFICACIONES',
      );
    });

    it('oculta la campana cuando el servicio queda en estado oculta', () => {
      notificacionesFalso.estado.set('oculta');
      const { compilado } = montar();

      expect(compilado.querySelector('app-campana-notificaciones')).toBeNull();
    });

    it('arranca el servicio una sola vez y lo detiene al destruir la shell', () => {
      const { fixture } = montar();

      expect(notificacionesFalso.iniciar).toHaveBeenCalledTimes(1);
      expect(notificacionesFalso.detener).not.toHaveBeenCalled();
      // El doble no dispara el GET: no hay peticiones de la campana pendientes.
      expect(notificacionesFalso.obtener).not.toHaveBeenCalled();

      fixture.destroy();
      expect(notificacionesFalso.detener).toHaveBeenCalledTimes(1);
    });

    it('detiene la campana al cerrar la sesión sin reabrir el hub', () => {
      const { fixture } = montar();
      expect(notificacionesFalso.iniciar).toHaveBeenCalledTimes(1);

      autenticacionFalsa.estaAutenticado.set(false);
      fixture.detectChanges();
      TestBed.flushEffects();
      fixture.detectChanges();

      expect(notificacionesFalso.detener).toHaveBeenCalledTimes(1);
      expect(tiempoRealFalso.iniciar).toHaveBeenCalledTimes(1);
    });

    /**
     * Feature 016, T12/AC-17: el estado del hub no bloquea el shell. En
     * `degradado` la campana sigue montada; al recuperarse también; y un 403 de
     * `tickets` (`oculta`) la retira sin error visible en la cabecera.
     */
    it('mantiene la campana en degradado sin bloquear el shell', () => {
      notificacionesFalso.estado.set('degradado');
      const { compilado } = montar();

      expect(compilado.querySelector('app-campana-notificaciones')).not.toBeNull();
      expect(compilado.querySelector('h1')?.textContent).toContain(
        'Sistema de Gestión de Insumos',
      );
      expect(compilado.querySelector('[role="alert"]')).toBeNull();
    });

    it('recupera la campana al volver a conectado', () => {
      notificacionesFalso.estado.set('degradado');
      const { fixture, compilado } = montar();

      notificacionesFalso.estado.set('conectado');
      fixture.detectChanges();

      expect(compilado.querySelector('app-campana-notificaciones')).not.toBeNull();
      expect(
        compilado.querySelector('[aria-label^="Notificaciones"]'),
      ).not.toBeNull();
    });

    it('oculta la campana con 403 de tickets sin error en la cabecera', () => {
      notificacionesFalso.estado.set('oculta');
      const { compilado } = montar();

      expect(compilado.querySelector('app-campana-notificaciones')).toBeNull();
      expect(compilado.querySelector('[role="alert"]')).toBeNull();
      // El 403 no se traduce en peticiones de la campana desde el shell.
      expect(notificacionesFalso.obtener).not.toHaveBeenCalled();
    });
  });

  /**
   * Feature 016, AC-27 (spec §8.5/§10.4): el badge del ítem «Pedidos» cuenta
   * **tickets accionables**, no avisos. Vive en la navegación de los tres roles
   * de negocio, nunca en el Superadmin ni en `/control`; `0` se oculta, desde
   * 100 muestra `99+`, el número real va en el `aria-label` del enlace y una
   * región `aria-live` anuncia el cambio. El shell arranca y para el servicio
   * una sola vez, sin duplicar la campana ni el hub.
   */
  describe('contador de acciones en «Pedidos» (016, AC-27)', () => {
    function montar(): {
      fixture: ComponentFixture<AppComponent>;
      compilado: HTMLElement;
    } {
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      TestBed.flushEffects();
      fixture.detectChanges();
      return { fixture, compilado: fixture.nativeElement as HTMLElement };
    }

    function enlacePedidos(compilado: HTMLElement): HTMLAnchorElement {
      return compilado.querySelector('a[href="/tickets"]') as HTMLAnchorElement;
    }

    function badge(compilado: HTMLElement): HTMLElement | null {
      return compilado.querySelector('[data-testid="badge-acciones"]');
    }

    function regionViva(compilado: HTMLElement): HTMLElement | null {
      return enlacePedidos(compilado).querySelector('[aria-live="polite"]');
    }

    it('muestra el badge a Administrador, Bodeguero y Solicitante', () => {
      for (const rol of ['Administrador', 'Bodeguero', 'Solicitante']) {
        autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol });
        accionesPendientesFalso.total.set(3);
        const { fixture, compilado } = montar();

        expect(badge(compilado)).withContext(rol).not.toBeNull();
        expect(badge(compilado)?.textContent?.trim()).withContext(rol).toBe('3');
        expect(enlacePedidos(compilado).getAttribute('aria-label'))
          .withContext(rol)
          .toContain('3 acciones pendientes');

        fixture.destroy();
      }
    });

    it('no muestra el badge al Superadmin ni arranca el servicio', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Superadmin',
        institucion: null,
      });
      accionesPendientesFalso.total.set(5);
      const { compilado } = montar();

      expect(enlacePedidos(compilado)).toBeNull();
      expect(badge(compilado)).toBeNull();
      expect(accionesPendientesFalso.iniciar).not.toHaveBeenCalled();
    });

    it('no muestra el badge en el portal /control', () => {
      const router = TestBed.inject(Router);
      spyOnProperty(router, 'url', 'get').and.returnValue('/control/dashboard');
      accionesPendientesFalso.total.set(5);
      const { compilado } = montar();

      expect(badge(compilado)).toBeNull();
      expect(accionesPendientesFalso.iniciar).not.toHaveBeenCalled();
    });

    it('con 0 no pinta el badge ni anuncia acciones', () => {
      accionesPendientesFalso.total.set(0);
      const { compilado } = montar();

      expect(badge(compilado)).toBeNull();
      expect(enlacePedidos(compilado).getAttribute('aria-label')).toBe('Pedidos');
      expect(regionViva(compilado)?.textContent?.trim()).toBe('');
    });

    it('desde 100 muestra 99+ y conserva el número real en el nombre accesible', () => {
      accionesPendientesFalso.total.set(137);
      const { compilado } = montar();

      expect(badge(compilado)?.textContent?.trim()).toBe('99+');
      expect(enlacePedidos(compilado).getAttribute('aria-label')).toBe(
        'Pedidos: 137 acciones pendientes',
      );
      expect(regionViva(compilado)?.textContent).toContain('137 acciones pendientes');
    });

    it('usa el singular con 1 acción y el plural con más', () => {
      accionesPendientesFalso.total.set(1);
      const { fixture, compilado } = montar();

      expect(enlacePedidos(compilado).getAttribute('aria-label')).toBe(
        'Pedidos: 1 acción pendiente',
      );
      expect(regionViva(compilado)?.textContent).toContain('Tienes 1 acción pendiente');

      accionesPendientesFalso.total.set(4);
      fixture.detectChanges();

      expect(enlacePedidos(compilado).getAttribute('aria-label')).toBe(
        'Pedidos: 4 acciones pendientes',
      );
      expect(badge(compilado)?.textContent?.trim()).toBe('4');
    });

    it('un 403 de tickets oculta el badge sin error visible', () => {
      accionesPendientesFalso.total.set(2);
      accionesPendientesFalso.oculto.set(true);
      const { compilado } = montar();

      expect(badge(compilado)).toBeNull();
      expect(regionViva(compilado)?.textContent?.trim()).toBe('');
      expect(enlacePedidos(compilado).getAttribute('aria-label')).toBe('Pedidos');
      expect(compilado.querySelector('[role="alert"]')).toBeNull();
    });

    it('con la barra expandida coloca el badge después de «Pedidos»', () => {
      accionesPendientesFalso.total.set(2);
      const { compilado } = montar();
      const enlace = enlacePedidos(compilado);
      const etiqueta = badge(compilado);

      expect(compilado.querySelector('aside')?.classList.contains('w-64')).toBeTrue();
      expect(enlace.classList.contains('min-w-0')).toBeTrue();
      expect(etiqueta?.parentElement).toBe(enlace);
      expect(etiqueta?.previousElementSibling?.textContent?.trim()).toBe('Pedidos');
      expect(etiqueta?.classList.contains('shrink-0')).toBeTrue();
      expect(etiqueta?.classList.contains('whitespace-nowrap')).toBeTrue();
    });

    it('con la barra colapsada ancla el badge al icono sin añadir texto ni altura', () => {
      accionesPendientesFalso.total.set(12);
      const fixture = TestBed.createComponent(AppComponent);
      fixture.componentInstance.alternarSidebar();
      fixture.detectChanges();
      TestBed.flushEffects();
      fixture.detectChanges();
      const compilado = fixture.nativeElement as HTMLElement;
      const aside = compilado.querySelector('aside') as HTMLElement;
      const enlace = enlacePedidos(compilado);
      const etiqueta = badge(compilado);

      expect(aside.classList.contains('w-20')).toBeTrue();
      // El texto no se pinta; el nombre accesible conserva «Pedidos» y el número.
      expect(enlace.textContent).not.toContain('Pedidos');
      expect(enlace.getAttribute('aria-label')).toBe('Pedidos: 12 acciones pendientes');
      // El badge es absoluto y va dentro del icono: no altera el ancho ni la altura.
      expect(enlace.classList.contains('min-w-0')).toBeTrue();
      expect(enlace.classList.contains('py-3')).toBeTrue();
      expect(etiqueta?.parentElement?.getAttribute('data-testid')).toBe('icono-pedidos');
      expect(etiqueta?.classList.contains('absolute')).toBeTrue();
      expect(etiqueta?.textContent?.trim()).toBe('12');
    });

    it('actualiza el badge cuando el servidor cambia el total sin recargar', () => {
      accionesPendientesFalso.total.set(2);
      const { fixture, compilado } = montar();
      expect(badge(compilado)?.textContent?.trim()).toBe('2');

      accionesPendientesFalso.total.set(105);
      fixture.detectChanges();
      expect(badge(compilado)?.textContent?.trim()).toBe('99+');

      accionesPendientesFalso.total.set(0);
      fixture.detectChanges();
      expect(badge(compilado)).toBeNull();
    });

    it('inicia el contador una sola vez y lo detiene al destruir la shell', () => {
      const { fixture } = montar();

      expect(accionesPendientesFalso.iniciar).toHaveBeenCalledTimes(1);
      expect(accionesPendientesFalso.detener).not.toHaveBeenCalled();
      // El doble no dispara el GET: no hay peticiones del contador pendientes.
      expect(accionesPendientesFalso.obtener).not.toHaveBeenCalled();

      fixture.destroy();
      expect(accionesPendientesFalso.detener).toHaveBeenCalledTimes(1);
    });

    it('detiene el contador al cerrar la sesión sin reabrir el hub', () => {
      const { fixture } = montar();
      expect(accionesPendientesFalso.iniciar).toHaveBeenCalledTimes(1);

      autenticacionFalsa.estaAutenticado.set(false);
      fixture.detectChanges();
      TestBed.flushEffects();
      fixture.detectChanges();

      expect(accionesPendientesFalso.detener).toHaveBeenCalledTimes(1);
      expect(tiempoRealFalso.iniciar).toHaveBeenCalledTimes(1);
    });

    it('convive con la campana y el hub sin duplicar arranques', () => {
      const { compilado } = montar();

      expect(tiempoRealFalso.iniciar).toHaveBeenCalledTimes(1);
      expect(notificacionesFalso.iniciar).toHaveBeenCalledTimes(1);
      expect(accionesPendientesFalso.iniciar).toHaveBeenCalledTimes(1);
      expect(compilado.querySelector('app-campana-notificaciones')).not.toBeNull();
    });
  });

  /**
   * Feature 029, T3: marca oficial en el sidebar, navegación con claves
   * semánticas y cierre de sesión con `app-icono`. La píldora SaaS y el rol de
   * la cabecera siguen intactos hasta T4.
   */
  describe('marca e iconos del sidebar (029, T3)', () => {
    function montar(abierto: boolean): {
      fixture: ComponentFixture<AppComponent>;
      compilado: HTMLElement;
    } {
      const fixture = TestBed.createComponent(AppComponent);
      if (!abierto) {
        fixture.componentInstance.alternarSidebar();
      }
      fixture.detectChanges();
      TestBed.flushEffects();
      fixture.detectChanges();
      return { fixture, compilado: fixture.nativeElement as HTMLElement };
    }

    function marca(compilado: HTMLElement, variante: string): HTMLElement | null {
      return compilado.querySelector(`app-marca[data-variante="${variante}"]`);
    }

    function altDe(compilado: HTMLElement, variante: string): string | null {
      return marca(compilado, variante)?.querySelector('img')?.getAttribute('alt') ?? null;
    }

    it('muestra el isotipo en ambos estados y el wordmark solo expandido', () => {
      const expandido = montar(true).compilado;
      expect(marca(expandido, 'isotipo')).not.toBeNull();
      expect(marca(expandido, 'logotipo-negativo')).not.toBeNull();

      const colapsado = montar(false).compilado;
      expect(marca(colapsado, 'isotipo')).not.toBeNull();
      expect(marca(colapsado, 'logotipo-negativo')).toBeNull();
    });

    it('deja el isotipo sobre el fondo del sidebar, sin contenedor blanco (029, ajuste)', () => {
      const compilado = montar(true).compilado;
      const isotipo = marca(compilado, 'isotipo');
      const contenedor = isotipo?.parentElement as HTMLElement;

      expect(isotipo).not.toBeNull();
      expect(contenedor).not.toBeNull();
      expect(contenedor.classList.contains('bg-white')).toBeFalse();
      expect(contenedor.classList.contains('shadow')).toBeFalse();
      expect(contenedor.classList.contains('p-1')).toBeFalse();
      expect(contenedor.classList.contains('h-9')).toBeTrue();
      expect(contenedor.classList.contains('w-9')).toBeTrue();
      expect(contenedor.classList.contains('rounded-lg')).toBeTrue();
      expect(isotipo!.classList.contains('h-full')).toBeTrue();
    });

    it('expone un solo nombre accesible según el estado del sidebar', () => {
      const expandido = montar(true).compilado;
      expect(altDe(expandido, 'isotipo')).toBe('');
      expect(altDe(expandido, 'logotipo-negativo')).toBe('CompuStock ERP');

      const colapsado = montar(false).compilado;
      expect(altDe(colapsado, 'isotipo')).toBe('CompuStock ERP');
    });

    it('pinta el toggle con la clave menu y conserva su aria-label', () => {
      const compilado = montar(true).compilado;
      const toggle = compilado.querySelector<HTMLButtonElement>(
        'button[aria-label="Mostrar u ocultar el menu lateral"]',
      );

      expect(toggle).not.toBeNull();
      expect(toggle!.querySelector('app-icono[data-icono="menu"]')).not.toBeNull();
      expect(toggle!.textContent?.trim()).toBe('');
      expect(toggle!.getAttribute('aria-expanded')).toBe('true');
    });

    it('migra la navegación a claves semánticas según el rol', () => {
      const administrador = montar(true).compilado;
      const nav = administrador.querySelector('nav[aria-label="Navegacion principal"]');

      expect(nav).not.toBeNull();
      for (const clave of [
        'panel',
        'inventario',
        'compras',
        'ordenes',
        'pedidos',
        'administracion',
      ]) {
        expect(nav!.querySelector(`app-icono[data-icono="${clave}"]`))
          .withContext(`Administrador: ${clave}`)
          .not.toBeNull();
      }
      expect(nav!.querySelector('app-icono[data-icono="recepcion"]')).toBeNull();

      autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol: 'Bodeguero' });
      const bodeguero = montar(true).compilado;
      expect(
        bodeguero
          .querySelector('nav[aria-label="Navegacion principal"]')!
          .querySelector('app-icono[data-icono="recepcion"]'),
      ).not.toBeNull();
    });

    it('pinta el Dashboard SaaS y las instituciones del Superadmin', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Superadmin',
        institucion: null,
      });
      const nav = montar(true).compilado.querySelector(
        'nav[aria-label="Navegacion principal"]',
      );

      expect(nav!.querySelector('app-icono[data-icono="panel"]')).not.toBeNull();
      expect(nav!.querySelector('app-icono[data-icono="instituciones"]')).not.toBeNull();
    });

    it('pinta el cierre de sesión con la clave salir', () => {
      const compilado = montar(true).compilado;
      const cerrar = compilado.querySelector('button[aria-label="Cerrar sesión"]');

      expect(cerrar).not.toBeNull();
      expect(cerrar!.querySelector('app-icono[data-icono="salir"]')).not.toBeNull();
    });

    it('no deja emojis usados como icono en el sidebar', () => {
      const aside = montar(true).compilado.querySelector('aside') as HTMLElement;

      expect(aside.textContent).not.toMatch(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u);
    });
  });

  /**
   * Feature 029, T4: la cabecera pierde la píldora SaaS y el rol; la identidad
   * personal completa (nombre, correo y rol) vive en el sidebar expandido.
   */
  describe('shell sin píldora y rol en la identidad (029, T4)', () => {
    function montar(abierto: boolean): {
      fixture: ComponentFixture<AppComponent>;
      compilado: HTMLElement;
    } {
      const fixture = TestBed.createComponent(AppComponent);
      if (!abierto) {
        fixture.componentInstance.alternarSidebar();
      }
      fixture.detectChanges();
      TestBed.flushEffects();
      fixture.detectChanges();
      return { fixture, compilado: fixture.nativeElement as HTMLElement };
    }

    function identidad(compilado: HTMLElement): HTMLElement | null {
      return compilado.querySelector('[data-testid="identidad-sidebar"]');
    }

    function textoVisible(elemento: HTMLElement): string {
      const copia = elemento.cloneNode(true) as HTMLElement;
      copia.querySelectorAll('.sr-only').forEach((nodo) => nodo.remove());
      return (copia.textContent ?? '').replace(/\s+/g, ' ').trim();
    }

    it('retira la píldora SaaS del DOM', () => {
      const compilado = montar(true).compilado;

      expect(compilado.textContent ?? '').not.toContain('SaaS Multi-tenant Activo');
    });

    it('retira el rol de la cabecera y conserva el h1', () => {
      const header = montar(true).compilado.querySelector('header');

      expect(header).not.toBeNull();
      expect(header!.textContent ?? '').not.toContain('Rol:');
      expect(header!.textContent).toContain('Sistema de Gestión de Insumos');
    });

    it('muestra nombre, correo y rol en ese orden en la identidad expandida', () => {
      const bloque = identidad(montar(true).compilado);

      expect(bloque).not.toBeNull();
      const texto = (bloque!.textContent ?? '').replace(/\s+/g, ' ').trim();
      const indiceNombre = texto.indexOf('Camila Fernandez');
      const indiceCorreo = texto.indexOf('camila.fernandez@losalpes.cl');
      const indiceRol = texto.indexOf('Administrador');

      expect(indiceNombre).toBe(0);
      expect(indiceCorreo).toBeGreaterThan(indiceNombre);
      expect(indiceRol).toBeGreaterThan(indiceCorreo);

      // «Rol:» queda solo para lectores de pantalla; el texto visible es el valor.
      const etiquetaOculta = bloque!.querySelector('.sr-only');
      const parrafoRol = etiquetaOculta?.parentElement as HTMLElement;
      const visible = parrafoRol.cloneNode(true) as HTMLElement;
      visible.querySelectorAll('.sr-only').forEach((nodo) => nodo.remove());

      expect(etiquetaOculta?.textContent?.trim()).toBe('Rol:');
      expect(visible.textContent?.replace(/\s+/g, ' ').trim()).toBe('Administrador');
    });

    it('no muestra el bloque de identidad con el sidebar colapsado', () => {
      const compilado = montar(false).compilado;

      expect(identidad(compilado)).toBeNull();
      expect(compilado.textContent ?? '').not.toContain(
        'camila.fernandez@losalpes.cl',
      );
    });

    it('conserva los badges institucionales y organizacionales en la cabecera', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Solicitante',
        sede: SEDE,
        departamento: DEPARTAMENTO,
      });
      const header = montar(true).compilado.querySelector('header');

      const badgeInstitucion = header!.querySelector<HTMLElement>(
        '[data-testid="contexto-institucional"]',
      );
      expect(badgeInstitucion).not.toBeNull();

      // Los prefijos solo existen para lectores de pantalla; visible es el valor
      // y no hay `aria-label` que sobrescriba el contenido.
      expect(badgeInstitucion!.getAttribute('aria-label')).toBeNull();
      expect(badgeInstitucion!.querySelector('.sr-only')?.textContent?.trim()).toBe(
        'Institución:',
      );
      expect(textoVisible(badgeInstitucion!)).toBe('Los Alpes');
      expect(badgeInstitucion!.textContent?.replace(/\s+/g, ' ').trim()).toBe(
        'Institución: Los Alpes',
      );

      const badgeSede = header!.querySelector<HTMLElement>(
        '[data-testid="contexto-sede"]',
      );
      expect(badgeSede).not.toBeNull();
      expect(badgeSede!.getAttribute('aria-label')).toBeNull();
      expect(badgeSede!.querySelector('.sr-only')?.textContent?.trim()).toBe('Sede:');
      expect(textoVisible(badgeSede!)).toBe('Sede Maipú');
      expect(badgeSede!.textContent?.replace(/\s+/g, ' ').trim()).toBe(
        'Sede: Sede Maipú',
      );

      const badgeDepartamento = header!.querySelector<HTMLElement>(
        '[data-testid="contexto-departamento"]',
      );
      expect(badgeDepartamento).not.toBeNull();
      expect(badgeDepartamento!.getAttribute('aria-label')).toBeNull();
      expect(
        badgeDepartamento!.querySelector('.sr-only')?.textContent?.trim(),
      ).toBe('Departamento:');
      expect(textoVisible(badgeDepartamento!)).toBe('Biblioteca');
      expect(badgeDepartamento!.textContent?.replace(/\s+/g, ' ').trim()).toBe(
        'Departamento: Biblioteca',
      );
    });

    it('conserva la campana como último hijo de header div.justify-end', () => {
      const header = montar(true).compilado.querySelector('header');
      const contenedor = header!.querySelector<HTMLElement>('div.justify-end');

      expect(contenedor).not.toBeNull();
      expect(contenedor!.lastElementChild?.tagName).toBe(
        'APP-CAMPANA-NOTIFICACIONES',
      );
    });
  });

  /**
   * Feature 031, T2/AC-1…AC-4, AC-13: el tramo se deriva de las dos consultas
   * de `matchMedia` y el estado del shell se aplica por tramo. Los anchos son
   * los de la matriz de la spec §7.1; el doble de D-9 recibe el tramo, no el
   * ancho. Los casos de T2 validan el estado; los de AC-13 añaden la
   * transferencia de foco con `fakeAsync`/`tick()`.
   */
  describe('tramo responsive y estado del shell (031, T2)', () => {
    const TRAMOS: ReadonlyArray<{ tramo: TramoPrueba; anchos: string }> = [
      { tramo: 'movil', anchos: '320 y 375 px' },
      { tramo: 'tablet', anchos: '768 y 1023 px' },
      { tramo: 'escritorio', anchos: '1024 y 1366 px' },
    ];

    /** Reinstala el doble con otro tramo antes de crear el componente. */
    function reemplazarTramo(tramo: TramoPrueba): void {
      controlMedia.restaurar();
      controlMedia = instalarMatchMediaFalso(tramo);
    }

    it('deriva tramo e indicadores en 320/375, 768/1023 y 1024/1366', () => {
      for (const caso of TRAMOS) {
        reemplazarTramo(caso.tramo);
        const fixture = TestBed.createComponent(AppComponent);
        const app = fixture.componentInstance;

        expect(app.calcularTramo()).withContext(caso.anchos).toBe(caso.tramo);
        expect(app.tramo()).withContext(caso.anchos).toBe(caso.tramo);
        expect(app.esMovil())
          .withContext(caso.anchos)
          .toBe(caso.tramo === 'movil');
        expect(app.esTablet())
          .withContext(caso.anchos)
          .toBe(caso.tramo === 'tablet');
        expect(app.esEscritorio())
          .withContext(caso.anchos)
          .toBe(caso.tramo === 'escritorio');

        fixture.destroy();
      }
    });

    it('aplica el estado inicial por tramo', () => {
      reemplazarTramo('movil');
      const movil = TestBed.createComponent(AppComponent);
      expect(movil.componentInstance.esMovil()).toBeTrue();
      expect(movil.componentInstance.sidebarAbierto()).toBeFalse();
      expect(movil.componentInstance.panelMovilAbierto()).toBeFalse();
      movil.destroy();

      reemplazarTramo('tablet');
      const tablet = TestBed.createComponent(AppComponent);
      expect(tablet.componentInstance.esTablet()).toBeTrue();
      expect(tablet.componentInstance.sidebarAbierto()).toBeFalse();
      expect(tablet.componentInstance.panelMovilAbierto()).toBeFalse();
      tablet.destroy();

      reemplazarTramo('escritorio');
      const escritorio = TestBed.createComponent(AppComponent);
      expect(escritorio.componentInstance.esEscritorio()).toBeTrue();
      expect(escritorio.componentInstance.sidebarAbierto()).toBeTrue();
      expect(escritorio.componentInstance.panelMovilAbierto()).toBeFalse();
      escritorio.destroy();
    });

    it('cruza 767→768 y 768→767 sin residuos de estado', () => {
      reemplazarTramo('movil');
      const fixture = TestBed.createComponent(AppComponent);
      const app = fixture.componentInstance;

      expect(app.tramo()).toBe('movil');
      expect(app.sidebarAbierto()).toBeFalse();
      expect(app.panelMovilAbierto()).toBeFalse();

      controlMedia.cambiar('tablet');
      fixture.detectChanges();
      expect(app.tramo()).toBe('tablet');
      expect(app.esTablet()).toBeTrue();
      expect(app.sidebarAbierto()).toBeFalse();
      expect(app.panelMovilAbierto()).toBeFalse();

      controlMedia.cambiar('movil');
      fixture.detectChanges();
      expect(app.tramo()).toBe('movil');
      expect(app.esMovil()).toBeTrue();
      expect(app.sidebarAbierto()).toBeFalse();
      expect(app.panelMovilAbierto()).toBeFalse();

      fixture.destroy();
    });

    it('cruza 1023→1024 y 1024→1023 sin residuos de estado', () => {
      reemplazarTramo('tablet');
      const fixture = TestBed.createComponent(AppComponent);
      const app = fixture.componentInstance;

      expect(app.tramo()).toBe('tablet');
      expect(app.sidebarAbierto()).toBeFalse();

      controlMedia.cambiar('escritorio');
      fixture.detectChanges();
      expect(app.tramo()).toBe('escritorio');
      expect(app.esEscritorio()).toBeTrue();
      expect(app.sidebarAbierto()).toBeTrue();
      expect(app.panelMovilAbierto()).toBeFalse();

      controlMedia.cambiar('tablet');
      fixture.detectChanges();
      expect(app.tramo()).toBe('tablet');
      expect(app.esTablet()).toBeTrue();
      expect(app.sidebarAbierto()).toBeFalse();
      expect(app.panelMovilAbierto()).toBeFalse();

      fixture.destroy();
    });

    it('transfiere el foco del panel móvil al toggle al cruzar a tablet', fakeAsync(() => {
      const fixture = montarFixtureEnTramo('movil');
      const compilado = fixture.nativeElement as HTMLElement;
      const disparador = compilado.querySelector<HTMLButtonElement>('#disparadorMenu')!;
      disparador.click();
      fixture.detectChanges();

      const dialogo = compilado.querySelector<HTMLDialogElement>('#menu-movil')!;
      const enlace = dialogo.querySelector<HTMLAnchorElement>('a[href="/tickets"]')!;
      enlace.focus();
      expect(document.activeElement).toBe(enlace);

      controlMedia.cambiar('tablet');
      fixture.detectChanges();
      tick(0);
      fixture.detectChanges();

      const toggle = compilado.querySelector<HTMLButtonElement>(
        'button[aria-label="Mostrar u ocultar el menu lateral"]',
      );
      expect(toggle).not.toBeNull();
      expect(document.activeElement).toBe(toggle);
      expect(dialogo.open).toBeFalse();
      const principal = compilado.querySelector('main')!;
      expect(principal.classList.contains('overflow-y-auto')).toBeTrue();
      expect(principal.classList.contains('overflow-y-hidden')).toBeFalse();
      expect(compilado.querySelectorAll('nav').length).toBe(1);

      fixture.destroy();
    }));

    it('transfiere el foco del aside al disparador al cruzar a móvil', fakeAsync(() => {
      const fixture = montarFixtureEnTramo('tablet');
      const compilado = fixture.nativeElement as HTMLElement;
      const aside = compilado.querySelector('aside')!;
      const enlace = aside.querySelector<HTMLAnchorElement>('a[href="/tickets"]')!;
      enlace.focus();
      expect(document.activeElement).toBe(enlace);

      controlMedia.cambiar('movil');
      fixture.detectChanges();
      tick(0);
      fixture.detectChanges();

      const disparador = compilado.querySelector<HTMLButtonElement>('#disparadorMenu')!;
      expect(document.activeElement).toBe(disparador);
      const dialogo = compilado.querySelector<HTMLDialogElement>('#menu-movil')!;
      expect(dialogo.open).toBeFalse();
      expect(compilado.querySelector('aside')).toBeNull();
      expect(compilado.querySelectorAll('dialog[open]').length).toBe(0);
      expect(compilado.querySelectorAll('nav').length).toBe(1);

      fixture.destroy();
    }));

    it('transfiere el foco al toggle en 1023→1024 y en 1024→1023', fakeAsync(() => {
      const fixture = montarFixtureEnTramo('tablet');
      const compilado = fixture.nativeElement as HTMLElement;
      const toggle = (): HTMLButtonElement | null =>
        compilado.querySelector<HTMLButtonElement>(
          'button[aria-label="Mostrar u ocultar el menu lateral"]',
        );

      compilado.querySelector<HTMLAnchorElement>('aside a[href="/tickets"]')!.focus();
      controlMedia.cambiar('escritorio');
      fixture.detectChanges();
      tick(0);
      fixture.detectChanges();
      expect(document.activeElement).toBe(toggle());

      compilado.querySelector<HTMLAnchorElement>('aside a[href="/tickets"]')!.focus();
      controlMedia.cambiar('tablet');
      fixture.detectChanges();
      tick(0);
      fixture.detectChanges();
      expect(document.activeElement).toBe(toggle());

      fixture.destroy();
    }));

    it('no roba el foco si estaba fuera del panel y del aside', fakeAsync(() => {
      const fixture = montarFixtureEnTramo('movil');
      const compilado = fixture.nativeElement as HTMLElement;
      const campana = compilado.querySelector<HTMLButtonElement>(
        'header app-campana-notificaciones button',
      )!;
      campana.focus();
      expect(document.activeElement).toBe(campana);

      controlMedia.cambiar('tablet');
      fixture.detectChanges();
      tick(0);
      fixture.detectChanges();

      expect(document.activeElement).toBe(campana);
      expect(document.activeElement).not.toBe(
        compilado.querySelector(
          'button[aria-label="Mostrar u ocultar el menu lateral"]',
        ),
      );

      fixture.destroy();
    }));

    it('conserva el toggle dentro del mismo tramo y lo reaplica al cambiar', () => {
      const fixture = TestBed.createComponent(AppComponent);
      const app = fixture.componentInstance;

      expect(app.tramo()).toBe('escritorio');
      expect(app.sidebarAbierto()).toBeTrue();

      app.alternarSidebar();
      expect(app.sidebarAbierto()).toBeFalse();

      controlMedia.cambiar('tablet');
      fixture.detectChanges();
      expect(app.tramo()).toBe('tablet');
      expect(app.sidebarAbierto()).toBeFalse();

      app.alternarSidebar();
      expect(app.sidebarAbierto()).toBeTrue();
      app.alternarSidebar();
      expect(app.sidebarAbierto()).toBeFalse();

      controlMedia.cambiar('escritorio');
      fixture.detectChanges();
      expect(app.tramo()).toBe('escritorio');
      expect(app.sidebarAbierto()).toBeTrue();

      fixture.destroy();
    });

    it('no toca el sidebar si el tramo calculado no cambió', () => {
      const fixture = TestBed.createComponent(AppComponent);
      const app = fixture.componentInstance;

      app.alternarSidebar();
      expect(app.sidebarAbierto()).toBeFalse();

      controlMedia.cambiar('escritorio');
      fixture.detectChanges();

      expect(app.tramo()).toBe('escritorio');
      expect(app.sidebarAbierto()).toBeFalse();

      fixture.destroy();
    });

    it('deja de reaccionar a change después de destruir la shell', () => {
      const fixture = TestBed.createComponent(AppComponent);
      const app = fixture.componentInstance;

      expect(app.tramo()).toBe('escritorio');
      fixture.destroy();

      controlMedia.cambiar('movil');

      expect(app.tramo()).toBe('escritorio');
      expect(app.sidebarAbierto()).toBeTrue();
      expect(app.panelMovilAbierto()).toBeFalse();
    });
  });

  /**
   * Feature 031, T3/AC-11, AC-12: la marca, la navegación, la identidad y el
   * cierre de sesión se definen una sola vez en un `ng-template` y se renderizan
   * en el `aside` (tablet/escritorio) o en el `<dialog>` móvil. Los badges se
   * pintan en la cabecera o en el panel, nunca en ambos.
   */
  describe('navegación y marca compartidas (031, T3)', () => {
    const TRAMOS: ReadonlyArray<TramoPrueba> = ['movil', 'tablet', 'escritorio'];

    it('en escritorio y tablet renderiza un aside con una sola navegación', () => {
      for (const tramo of ['tablet', 'escritorio'] as TramoPrueba[]) {
        const compilado = montarEnTramo(tramo);
        const aside = compilado.querySelector('aside');
        const dialogo = compilado.querySelector<HTMLDialogElement>(
          'dialog#menu-movil',
        );

        expect(aside).withContext(tramo).not.toBeNull();
        expect(aside!.querySelectorAll('nav').length).withContext(tramo).toBe(1);
        expect(compilado.querySelectorAll('nav').length).withContext(tramo).toBe(1);
        expect(dialogo).withContext(tramo).not.toBeNull();
        expect(dialogo!.open).withContext(tramo).toBeFalse();
        expect(dialogo!.querySelector('nav')).withContext(tramo).toBeNull();
      }
    });

    it('en móvil no hay aside y el diálogo cerrado contiene la única navegación', () => {
      const compilado = montarEnTramo('movil');
      const dialogo = compilado.querySelector<HTMLDialogElement>(
        'dialog#menu-movil',
      );

      expect(compilado.querySelector('aside')).toBeNull();
      expect(dialogo).not.toBeNull();
      expect(dialogo!.open).toBeFalse();
      expect(dialogo!.querySelectorAll('nav').length).toBe(1);
      expect(dialogo!.querySelector('nav')?.getAttribute('aria-label')).toBe(
        'Navegacion principal',
      );
      expect(compilado.querySelectorAll('nav').length).toBe(1);
    });

    it('no duplica la navegación, la marca ni la identidad en ningún tramo', () => {
      for (const tramo of TRAMOS) {
        const compilado = montarEnTramo(tramo);

        expect(compilado.querySelectorAll('nav').length)
          .withContext(tramo)
          .toBe(1);
        expect(compilado.querySelectorAll('a[href="/tickets"]').length)
          .withContext(tramo)
          .toBe(1);
        expect(
          compilado.querySelectorAll('app-marca[data-variante="isotipo"]').length,
        )
          .withContext(tramo)
          .toBe(1);

        const identidades = compilado.querySelectorAll(
          '[data-testid="identidad-sidebar"]',
        ).length;
        const wordmarks = compilado.querySelectorAll(
          'app-marca[data-variante="logotipo-negativo"]',
        ).length;

        // La barra compacta de tablet es la única que no muestra etiquetas.
        const etiquetasEsperadas = tramo === 'tablet' ? 0 : 1;
        expect(identidades).withContext(tramo).toBe(etiquetasEsperadas);
        expect(wordmarks).withContext(tramo).toBe(etiquetasEsperadas);
      }
    });

    it('en tablet compacta conserva la navegación y oculta etiquetas e identidad', () => {
      const compilado = montarEnTramo('tablet');
      const aside = compilado.querySelector('aside')!;

      expect(aside.querySelectorAll('nav').length).toBe(1);
      expect(compilado.querySelector('[data-testid="identidad-sidebar"]')).toBeNull();
      expect(
        compilado.querySelector('app-marca[data-variante="logotipo-negativo"]'),
      ).toBeNull();
      expect(
        compilado.querySelector('app-marca[data-variante="isotipo"]'),
      ).not.toBeNull();
    });

    it('en móvil el panel reúne contexto, identidad, cierre y badge tras el texto', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Solicitante',
        sede: SEDE,
        departamento: DEPARTAMENTO,
      });
      accionesPendientesFalso.total.set(2);
      const compilado = montarEnTramo('movil');
      const dialogo = compilado.querySelector<HTMLDialogElement>(
        'dialog#menu-movil',
      )!;
      const header = compilado.querySelector('header')!;

      expect(
        dialogo.querySelector('[data-testid="contexto-institucional"]'),
      ).not.toBeNull();
      expect(dialogo.querySelector('[data-testid="contexto-sede"]')).not.toBeNull();
      expect(
        dialogo.querySelector('[data-testid="contexto-departamento"]'),
      ).not.toBeNull();
      expect(
        dialogo.querySelector('[data-testid="identidad-sidebar"]'),
      ).not.toBeNull();
      expect(
        dialogo.querySelector('button[aria-label="Cerrar sesión"]'),
      ).not.toBeNull();

      expect(
        header.querySelector('[data-testid="contexto-institucional"]'),
      ).toBeNull();
      expect(header.querySelector('[data-testid="contexto-sede"]')).toBeNull();
      expect(
        header.querySelector('[data-testid="contexto-departamento"]'),
      ).toBeNull();

      const enlace = dialogo.querySelector<HTMLAnchorElement>(
        'a[href="/tickets"]',
      )!;
      const badge = enlace.querySelector('[data-testid="badge-acciones"]');
      expect(enlace.textContent).toContain('Pedidos');
      expect(badge?.parentElement).toBe(enlace);
      expect(badge?.previousElementSibling?.textContent?.trim()).toBe('Pedidos');
    });

    it('en móvil el panel usa el botón de cierre y no el toggle del sidebar', () => {
      const compilado = montarEnTramo('movil');
      const dialogo = compilado.querySelector<HTMLDialogElement>(
        'dialog#menu-movil',
      )!;
      const cerrar = dialogo.querySelector<HTMLButtonElement>('[data-cerrar-menu]');

      expect(cerrar).not.toBeNull();
      expect(cerrar!.getAttribute('aria-label')).toBe('Cerrar menú de navegación');
      expect(cerrar!.hasAttribute('aria-expanded')).toBeFalse();
      expect(cerrar!.classList.contains('h-11')).toBeTrue();
      expect(cerrar!.classList.contains('w-11')).toBeTrue();
      expect(cerrar!.querySelector('app-icono[data-icono="cerrar"]')).not.toBeNull();
      expect(
        compilado.querySelector(
          'button[aria-label="Mostrar u ocultar el menu lateral"]',
        ),
      ).toBeNull();
    });

    it('en escritorio y tablet conserva el toggle y no pinta el cierre móvil', () => {
      for (const tramo of ['tablet', 'escritorio'] as TramoPrueba[]) {
        const compilado = montarEnTramo(tramo);

        expect(compilado.querySelector('[data-cerrar-menu]'))
          .withContext(tramo)
          .toBeNull();
        expect(
          compilado.querySelector(
            'button[aria-label="Mostrar u ocultar el menu lateral"]',
          ),
        )
          .withContext(tramo)
          .not.toBeNull();
      }
    });

    it('los badges de contexto no se duplican entre cabecera y panel', () => {
      for (const tramo of ['tablet', 'escritorio'] as TramoPrueba[]) {
        const compilado = montarEnTramo(tramo);
        const header = compilado.querySelector('header')!;
        const dialogo = compilado.querySelector<HTMLDialogElement>(
          'dialog#menu-movil',
        )!;

        expect(header.querySelector('[data-testid="contexto-institucional"]'))
          .withContext(tramo)
          .not.toBeNull();
        expect(dialogo.querySelector('[data-testid="contexto-institucional"]'))
          .withContext(tramo)
          .toBeNull();
      }

      const movil = montarEnTramo('movil');
      const header = movil.querySelector('header')!;
      const dialogo = movil.querySelector<HTMLDialogElement>(
        'dialog#menu-movil',
      )!;

      expect(header.querySelector('[data-testid="contexto-institucional"]')).toBeNull();
      expect(
        dialogo.querySelector('[data-testid="contexto-institucional"]'),
      ).not.toBeNull();
      expect(
        movil.querySelectorAll('[data-testid="contexto-institucional"]').length,
      ).toBe(1);
    });
  });

  /**
   * Feature 031, T4/AC-4…AC-8, AC-13: el panel móvil es un diálogo modal real.
   * Abre con `showModal()`, enfoca el cierre, atrapa Tab/Shift+Tab, bloquea el
   * scroll del `main` y cierra por botón, fondo, Escape o navegación,
   * devolviendo el foco al disparador.
   */
  describe('panel móvil: apertura, cierre y foco (031, T4)', () => {
    function montarPanel(): {
      fixture: ComponentFixture<AppComponent>;
      compilado: HTMLElement;
      dialogo: HTMLDialogElement;
      disparador: HTMLButtonElement;
    } {
      const fixture = montarFixtureEnTramo('movil');
      const compilado = fixture.nativeElement as HTMLElement;
      const dialogo = compilado.querySelector<HTMLDialogElement>('#menu-movil');
      const disparador = compilado.querySelector<HTMLButtonElement>(
        '#disparadorMenu',
      );
      if (!dialogo || !disparador) {
        throw new Error('La shell móvil no tiene panel o disparador');
      }
      return { fixture, compilado, dialogo, disparador };
    }

    function abrirPanel(
      fixture: ComponentFixture<AppComponent>,
      disparador: HTMLButtonElement,
    ): void {
      disparador.click();
      fixture.detectChanges();
    }

    function main(compilado: HTMLElement): HTMLElement {
      return compilado.querySelector('main') as HTMLElement;
    }

    it('solo pinta el disparador en móvil y lo conecta con el diálogo', () => {
      const escritorio = montarFixtureEnTramo('escritorio');
      expect(
        (escritorio.nativeElement as HTMLElement).querySelector('#disparadorMenu'),
      ).toBeNull();

      const { compilado, dialogo, disparador } = montarPanel();

      expect(disparador.getAttribute('aria-label')).toBe('Menú de navegación');
      expect(disparador.getAttribute('aria-controls')).toBe('menu-movil');
      expect(disparador.getAttribute('aria-expanded')).toBe('false');
      expect(disparador.getAttribute('aria-haspopup')).toBe('dialog');
      expect(disparador.classList.contains('h-11')).toBeTrue();
      expect(disparador.classList.contains('w-11')).toBeTrue();
      expect(
        disparador.querySelector('app-icono[data-icono="menu"]'),
      ).not.toBeNull();
      expect(dialogo.open).toBeFalse();
      expect(
        compilado.querySelectorAll('#menu-movil [aria-expanded]').length,
      ).toBe(0);
    });

    it('abre con showModal, aria-expanded, foco en el cierre y scroll bloqueado', () => {
      const espia = spyOn(
        HTMLDialogElement.prototype,
        'showModal',
      ).and.callThrough();
      const { fixture, compilado, dialogo, disparador } = montarPanel();

      expect(main(compilado).classList.contains('overflow-y-auto')).toBeTrue();
      expect(main(compilado).classList.contains('overflow-y-hidden')).toBeFalse();

      abrirPanel(fixture, disparador);

      expect(espia).toHaveBeenCalled();
      expect(dialogo.open).toBeTrue();
      expect(disparador.getAttribute('aria-expanded')).toBe('true');
      expect(document.activeElement).toBe(
        dialogo.querySelector('[data-cerrar-menu]'),
      );
      expect(main(compilado).classList.contains('overflow-y-hidden')).toBeTrue();
      expect(main(compilado).classList.contains('overflow-y-auto')).toBeFalse();

      expect(dialogo.getAttribute('aria-modal')).toBe('true');
      expect(dialogo.getAttribute('aria-labelledby')).toBe('titulo-menu-movil');
      expect(
        dialogo.querySelector('#titulo-menu-movil')?.textContent?.trim(),
      ).toBe('Menú de navegación');
      expect(dialogo.classList.contains('fixed')).toBeTrue();
      expect(dialogo.classList.contains('inset-y-0')).toBeTrue();
      expect(dialogo.classList.contains('left-0')).toBeTrue();
      expect(dialogo.classList.contains('max-h-none')).toBeTrue();
      expect(dialogo.classList.contains('w-[min(18rem,85vw)]')).toBeTrue();
      expect(dialogo.classList.contains('max-w-none')).toBeTrue();
      expect(dialogo.classList.contains('border-0')).toBeTrue();
      expect(dialogo.classList.contains('bg-slate-900')).toBeTrue();
      expect(
        dialogo.classList.contains('backdrop:bg-slate-900/60'),
      ).toBeTrue();
      expect(
        dialogo.classList.contains('motion-reduce:transition-none'),
      ).toBeTrue();
      expect(dialogo.classList.contains('h-screen')).toBeTrue();
      expect(
        dialogo.classList.contains('supports-[height:100dvh]:h-dvh'),
      ).toBeTrue();
    });

    it('cierra por el botón de cierre y devuelve el foco al disparador', () => {
      const { fixture, compilado, dialogo, disparador } = montarPanel();
      abrirPanel(fixture, disparador);
      const cerrar = dialogo.querySelector<HTMLButtonElement>(
        '[data-cerrar-menu]',
      );
      expect(cerrar).not.toBeNull();

      cerrar!.click();
      fixture.detectChanges();

      expect(dialogo.open).toBeFalse();
      expect(disparador.getAttribute('aria-expanded')).toBe('false');
      expect(document.activeElement).toBe(disparador);
      expect(main(compilado).classList.contains('overflow-y-auto')).toBeTrue();
      expect(main(compilado).classList.contains('overflow-y-hidden')).toBeFalse();
    });

    it('cierra al pulsar el fondo del diálogo y devuelve el foco', () => {
      const { fixture, dialogo, disparador } = montarPanel();
      abrirPanel(fixture, disparador);
      const evento = new MouseEvent('click', { bubbles: false });

      dialogo.dispatchEvent(evento);
      fixture.detectChanges();

      expect(dialogo.open).toBeFalse();
      expect(disparador.getAttribute('aria-expanded')).toBe('false');
      expect(document.activeElement).toBe(disparador);
    });

    it('cierra con Escape a través de cancel y devuelve el foco', () => {
      const { fixture, dialogo, disparador } = montarPanel();
      abrirPanel(fixture, disparador);
      const cancelar = new Event('cancel', { cancelable: true });

      dialogo.dispatchEvent(cancelar);
      fixture.detectChanges();

      expect(cancelar.defaultPrevented).toBeTrue();
      expect(dialogo.open).toBeFalse();
      expect(disparador.getAttribute('aria-expanded')).toBe('false');
      expect(document.activeElement).toBe(disparador);
    });

    it('cierra al activar un enlace del menú y conserva la navegación', async () => {
      const router = TestBed.inject(Router);
      spyOn(router, 'navigateByUrl').and.resolveTo(true);
      const { fixture, dialogo, disparador } = montarPanel();
      abrirPanel(fixture, disparador);
      const enlace = dialogo.querySelector<HTMLAnchorElement>(
        'a[href="/tickets"]',
      );
      expect(enlace).not.toBeNull();

      enlace!.click();
      fixture.detectChanges();
      await fixture.whenStable();

      expect(router.navigateByUrl).toHaveBeenCalled();
      expect(dialogo.open).toBeFalse();
      expect(disparador.getAttribute('aria-expanded')).toBe('false');
      expect(document.activeElement).toBe(disparador);
    });

    it('atrapa Tab y Shift+Tab dentro del panel', () => {
      const { fixture, dialogo, disparador } = montarPanel();
      abrirPanel(fixture, disparador);
      const enfocables = Array.from(
        dialogo.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex="-1"])',
        ),
      );
      const primero = enfocables[0];
      const ultimo = enfocables[enfocables.length - 1];

      ultimo.focus();
      const tab = new KeyboardEvent('keydown', {
        key: 'Tab',
        bubbles: true,
        cancelable: true,
      });
      dialogo.dispatchEvent(tab);

      expect(tab.defaultPrevented).toBeTrue();
      expect(document.activeElement).toBe(primero);

      primero.focus();
      const shiftTab = new KeyboardEvent('keydown', {
        key: 'Tab',
        shiftKey: true,
        bubbles: true,
        cancelable: true,
      });
      dialogo.dispatchEvent(shiftTab);

      expect(shiftTab.defaultPrevented).toBeTrue();
      expect(document.activeElement).toBe(ultimo);
    });

    it('al cerrar no quedan controles del panel visibles al teclado', () => {
      const { fixture, dialogo, disparador } = montarPanel();
      abrirPanel(fixture, disparador);

      dialogo.querySelector<HTMLButtonElement>('[data-cerrar-menu]')!.click();
      fixture.detectChanges();

      expect(dialogo.open).toBeFalse();
      for (const elemento of Array.from(
        dialogo.querySelectorAll('a[href], button'),
      )) {
        expect((elemento as HTMLElement).getClientRects().length).toBe(0);
      }
    });
  });

  /**
   * Feature 031, T5/AC-9, AC-10, AC-12: la cabecera móvil queda con disparador,
   * título visible truncado y campana según rol; los badges viven en el panel y
   * la marca nunca entra en la cabecera. En tablet/escritorio se conserva la
   * composición actual y la campana como último hijo de `div.justify-end`.
   */
  describe('cabecera móvil (031, T5)', () => {
    const ROLES_CON_CAMPANA = ['Administrador', 'Bodeguero', 'Solicitante'] as const;

    it('en móvil agrupa disparador y título visible truncado', () => {
      const compilado = montarEnTramo('movil');
      const header = compilado.querySelector('header')!;
      const disparador = header.querySelector<HTMLButtonElement>(
        '#disparadorMenu',
      );
      const h1 = header.querySelector('h1')!;
      const grupoIzquierdo = h1.parentElement!;

      expect(disparador).not.toBeNull();
      expect(disparador!.getAttribute('aria-label')).toBe('Menú de navegación');
      expect(disparador!.getAttribute('aria-controls')).toBe('menu-movil');
      expect(disparador!.getAttribute('aria-expanded')).toBe('false');
      expect(disparador!.getAttribute('aria-haspopup')).toBe('dialog');
      expect(disparador!.classList.contains('h-11')).toBeTrue();
      expect(disparador!.classList.contains('w-11')).toBeTrue();

      expect(grupoIzquierdo.contains(disparador!)).toBeTrue();
      expect(grupoIzquierdo.classList.contains('flex')).toBeTrue();
      expect(grupoIzquierdo.classList.contains('min-w-0')).toBeTrue();
      expect(grupoIzquierdo.classList.contains('flex-1')).toBeTrue();
      expect(grupoIzquierdo.classList.contains('items-center')).toBeTrue();

      expect(h1.textContent?.trim()).toBe('Sistema de Gestión de Insumos');
      expect(h1.classList.contains('min-w-0')).toBeTrue();
      expect(h1.classList.contains('flex-1')).toBeTrue();
      expect(h1.classList.contains('truncate')).toBeTrue();
      expect(h1.classList.contains('text-base')).toBeTrue();
      expect(h1.classList.contains('md:text-xl')).toBeTrue();
      expect(h1.classList.contains('sr-only')).toBeFalse();
    });

    it('en móvil muestra la campana a A/B/S y no al Superadmin', () => {
      for (const rol of ROLES_CON_CAMPANA) {
        autenticacionFalsa.identidad.set({ ...IDENTIDAD_RESUELTA, rol });
        const compilado = montarEnTramo('movil');

        expect(compilado.querySelector('header app-campana-notificaciones'))
          .withContext(rol)
          .not.toBeNull();
      }

      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Superadmin',
        institucion: null,
      });
      const compilado = montarEnTramo('movil');

      expect(
        compilado.querySelector('header app-campana-notificaciones'),
      ).toBeNull();
    });

    it('en móvil deja los badges en el panel y la marca fuera de la cabecera', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Solicitante',
        sede: SEDE,
        departamento: DEPARTAMENTO,
      });
      const compilado = montarEnTramo('movil');
      const header = compilado.querySelector('header')!;
      const dialogo = compilado.querySelector<HTMLDialogElement>(
        '#menu-movil',
      )!;

      expect(
        header.querySelector('[data-testid="contexto-institucional"]'),
      ).toBeNull();
      expect(header.querySelector('[data-testid="contexto-sede"]')).toBeNull();
      expect(
        header.querySelector('[data-testid="contexto-departamento"]'),
      ).toBeNull();

      expect(
        dialogo.querySelector('[data-testid="contexto-institucional"]'),
      ).not.toBeNull();
      expect(dialogo.querySelector('[data-testid="contexto-sede"]')).not.toBeNull();
      expect(
        dialogo.querySelector('[data-testid="contexto-departamento"]'),
      ).not.toBeNull();
      expect(
        compilado.querySelectorAll('[data-testid="contexto-institucional"]')
          .length,
      ).toBe(1);

      expect(header.querySelector('app-marca')).toBeNull();
    });

    it('en móvil ajusta padding y anula los márgenes negativos', () => {
      const compilado = montarEnTramo('movil');
      const header = compilado.querySelector('header')!;
      const derecha = header.querySelector<HTMLElement>('div.justify-end')!;
      const campana = derecha.querySelector('app-campana-notificaciones')!;

      expect(header.classList.contains('px-4')).toBeTrue();
      expect(header.classList.contains('md:px-6')).toBeTrue();
      expect(derecha.classList.contains('justify-end')).toBeTrue();
      expect(derecha.classList.contains('mr-0')).toBeTrue();
      expect(derecha.classList.contains('md:mr-12')).toBeTrue();
      expect(derecha.classList.contains('pr-1')).toBeTrue();
      expect(campana.classList.contains('md:-mr-8')).toBeTrue();
      expect(campana.classList.contains('-mr-8')).toBeFalse();
    });

    it('en móvil la campana sigue siendo el último hijo de la zona derecha', () => {
      const compilado = montarEnTramo('movil');
      const derecha = compilado.querySelector<HTMLElement>(
        'header div.justify-end',
      )!;

      expect(derecha.lastElementChild?.tagName).toBe(
        'APP-CAMPANA-NOTIFICACIONES',
      );
    });

    it('en tablet y escritorio no pinta el disparador y conserva badges y h1', () => {
      for (const tramo of ['tablet', 'escritorio'] as TramoPrueba[]) {
        autenticacionFalsa.identidad.set({
          ...IDENTIDAD_RESUELTA,
          rol: 'Administrador',
        });
        const compilado = montarEnTramo(tramo);
        const header = compilado.querySelector('header')!;
        const h1 = header.querySelector('h1')!;

        expect(header.querySelector('#disparadorMenu'))
          .withContext(tramo)
          .toBeNull();
        expect(header.querySelector('[data-testid="contexto-institucional"]'))
          .withContext(tramo)
          .not.toBeNull();
        expect(h1.textContent?.trim())
          .withContext(tramo)
          .toBe('Sistema de Gestión de Insumos');
        expect(h1.classList.contains('truncate')).withContext(tramo).toBeTrue();
        expect(h1.classList.contains('md:text-xl'))
          .withContext(tramo)
          .toBeTrue();
        expect(h1.classList.contains('sr-only')).withContext(tramo).toBeFalse();
      }
    });

    it('en tablet y escritorio la campana de A/B/S es el último hijo y el Superadmin no la recibe', () => {
      for (const tramo of ['tablet', 'escritorio'] as TramoPrueba[]) {
        autenticacionFalsa.identidad.set({
          ...IDENTIDAD_RESUELTA,
          rol: 'Administrador',
        });
        const compilado = montarEnTramo(tramo);
        const derecha = compilado.querySelector<HTMLElement>(
          'header div.justify-end',
        )!;

        expect(derecha.lastElementChild?.tagName)
          .withContext(tramo)
          .toBe('APP-CAMPANA-NOTIFICACIONES');

        autenticacionFalsa.identidad.set({
          ...IDENTIDAD_RESUELTA,
          rol: 'Superadmin',
          institucion: null,
        });
        const superadmin = montarEnTramo(tramo);
        const derechaSuperadmin = superadmin.querySelector<HTMLElement>(
          'header div.justify-end',
        )!;

        expect(derechaSuperadmin.querySelector('app-campana-notificaciones'))
          .withContext(tramo)
          .toBeNull();
      }
    });
  });

  /**
   * Feature 031, T13/AC-20: acreditación del Superadmin en móvil. No recibe la
   * campana (016) y su contexto «Todas las instituciones» se consulta en el
   * panel, no en la cabecera. Solo cubre la lógica existente.
   */
  describe('Superadmin en móvil (031, T13)', () => {
    it('no recibe campana y consulta «Todas las instituciones» en el panel', () => {
      autenticacionFalsa.identidad.set({
        ...IDENTIDAD_RESUELTA,
        rol: 'Superadmin',
        institucion: null,
      });
      const compilado = montarEnTramo('movil');
      const header = compilado.querySelector('header')!;
      const dialogo = compilado.querySelector<HTMLDialogElement>('#menu-movil')!;

      expect(header.querySelector('app-campana-notificaciones')).toBeNull();
      expect(
        header.querySelector('[data-testid="contexto-institucional"]'),
      ).toBeNull();

      const badge = dialogo.querySelector(
        '[data-testid="contexto-institucional"]',
      );
      expect(badge).not.toBeNull();
      expect(badge!.textContent).toContain('Todas las instituciones');
      expect(
        compilado.querySelectorAll(
          '[data-testid="contexto-institucional"]',
        ).length,
      ).toBe(1);
    });
  });

  /**
   * Feature 031, T6/AC-1, AC-2, AC-3, AC-10, AC-13: tablet arranca compacta y
   * vuelve a compacta tras expandir; escritorio arranca expandido y alterna sin
   * fondo ni superposición. El ancho del `aside` se resuelve desde
   * `sidebarAbierto()` y el `main` se reacomoda con un delta de 176 px.
   */
  describe('tablet compacta y escritorio expandido (031, T6)', () => {
    function montarAside(tramo: TramoPrueba): {
      fixture: ComponentFixture<AppComponent>;
      compilado: HTMLElement;
      aside: HTMLElement;
      main: HTMLElement;
      dialogo: HTMLDialogElement;
      toggle: HTMLButtonElement;
    } {
      const fixture = montarFixtureEnTramo(tramo);
      const compilado = fixture.nativeElement as HTMLElement;
      const aside = compilado.querySelector<HTMLElement>('aside');
      const main = compilado.querySelector<HTMLElement>('main');
      const dialogo = compilado.querySelector<HTMLDialogElement>('#menu-movil');
      const toggle = compilado.querySelector<HTMLButtonElement>(
        'button[aria-label="Mostrar u ocultar el menu lateral"]',
      );
      if (!aside || !main || !dialogo || !toggle) {
        throw new Error('La shell no tiene aside, main, diálogo o toggle');
      }
      return { fixture, compilado, aside, main, dialogo, toggle };
    }

    it('en tablet (768/1023) arranca compacta, expande y vuelve a compacta', () => {
      for (const ancho of [768, 1023]) {
        const { fixture, compilado, aside, main, dialogo, toggle } =
          montarAside('tablet');
        const contexto = `${ancho} px`;

        expect(fixture.componentInstance.sidebarAbierto())
          .withContext(contexto)
          .toBeFalse();
        expect(aside.classList.contains('w-20')).withContext(contexto).toBeTrue();
        expect(aside.classList.contains('w-64'))
          .withContext(contexto)
          .toBeFalse();
        expect(dialogo.open).withContext(contexto).toBeFalse();
        expect(
          compilado.querySelector(
            'app-marca[data-variante="logotipo-negativo"]',
          ),
        )
          .withContext(contexto)
          .toBeNull();
        expect(
          compilado.querySelector('[data-testid="identidad-sidebar"]'),
        )
          .withContext(contexto)
          .toBeNull();
        expect(toggle.getAttribute('aria-expanded'))
          .withContext(contexto)
          .toBe('false');
        expect(main.scrollWidth)
          .withContext(contexto)
          .toBeLessThanOrEqual(main.clientWidth);

        toggle.click();
        fixture.detectChanges();

        expect(fixture.componentInstance.sidebarAbierto())
          .withContext(contexto)
          .toBeTrue();
        expect(aside.classList.contains('w-64')).withContext(contexto).toBeTrue();
        expect(aside.classList.contains('w-20'))
          .withContext(contexto)
          .toBeFalse();
        expect(
          compilado.querySelector(
            'app-marca[data-variante="logotipo-negativo"]',
          ),
        )
          .withContext(contexto)
          .not.toBeNull();
        expect(
          compilado.querySelector('[data-testid="identidad-sidebar"]'),
        )
          .withContext(contexto)
          .not.toBeNull();
        expect(toggle.getAttribute('aria-expanded'))
          .withContext(contexto)
          .toBe('true');
        expect(dialogo.open).withContext(contexto).toBeFalse();

        toggle.click();
        fixture.detectChanges();

        expect(fixture.componentInstance.sidebarAbierto())
          .withContext(contexto)
          .toBeFalse();
        expect(aside.classList.contains('w-20')).withContext(contexto).toBeTrue();
        expect(toggle.getAttribute('aria-expanded'))
          .withContext(contexto)
          .toBe('false');
        expect(
          compilado.querySelector(
            'app-marca[data-variante="logotipo-negativo"]',
          ),
        )
          .withContext(contexto)
          .toBeNull();

        fixture.destroy();
      }
    });

    it('en escritorio (1024/1366) arranca expandida, colapsa y vuelve a expandir', () => {
      for (const ancho of [1024, 1366]) {
        const { fixture, compilado, aside, dialogo, toggle } =
          montarAside('escritorio');
        const contexto = `${ancho} px`;

        expect(fixture.componentInstance.sidebarAbierto())
          .withContext(contexto)
          .toBeTrue();
        expect(aside.classList.contains('w-64')).withContext(contexto).toBeTrue();
        expect(aside.classList.contains('w-20'))
          .withContext(contexto)
          .toBeFalse();
        expect(dialogo.open).withContext(contexto).toBeFalse();
        expect(
          compilado.querySelector(
            'app-marca[data-variante="logotipo-negativo"]',
          ),
        )
          .withContext(contexto)
          .not.toBeNull();
        expect(
          compilado.querySelector('[data-testid="identidad-sidebar"]'),
        )
          .withContext(contexto)
          .not.toBeNull();
        expect(toggle.getAttribute('aria-expanded'))
          .withContext(contexto)
          .toBe('true');

        toggle.click();
        fixture.detectChanges();

        expect(fixture.componentInstance.sidebarAbierto())
          .withContext(contexto)
          .toBeFalse();
        expect(aside.classList.contains('w-20')).withContext(contexto).toBeTrue();
        expect(aside.classList.contains('w-64'))
          .withContext(contexto)
          .toBeFalse();
        expect(toggle.getAttribute('aria-expanded'))
          .withContext(contexto)
          .toBe('false');
        expect(
          compilado.querySelector(
            'app-marca[data-variante="logotipo-negativo"]',
          ),
        )
          .withContext(contexto)
          .toBeNull();

        toggle.click();
        fixture.detectChanges();

        expect(fixture.componentInstance.sidebarAbierto())
          .withContext(contexto)
          .toBeTrue();
        expect(aside.classList.contains('w-64')).withContext(contexto).toBeTrue();
        expect(toggle.getAttribute('aria-expanded'))
          .withContext(contexto)
          .toBe('true');
        expect(dialogo.open).withContext(contexto).toBeFalse();

        fixture.destroy();
      }
    });

    it('al colapsar en escritorio el main gana 176 px y vuelve a su ancho', () => {
      const { fixture, aside, main } = montarAside('escritorio');
      const app = fixture.componentInstance;

      // La transición de ancho del aside es visual; para medir layout se
      // neutraliza y el ancho final se lee de forma síncrona.
      aside.style.transition = 'none';

      const anchoExpandido = main.clientWidth;
      expect(aside.classList.contains('w-64')).toBeTrue();
      expect(main.scrollWidth).toBeLessThanOrEqual(main.clientWidth);

      app.alternarSidebar();
      fixture.detectChanges();
      const anchoCompacto = main.clientWidth;

      expect(aside.classList.contains('w-20')).toBeTrue();
      expect(Math.abs(anchoCompacto - anchoExpandido - 176)).toBeLessThanOrEqual(
        1,
      );
      expect(main.scrollWidth).toBeLessThanOrEqual(main.clientWidth);

      app.alternarSidebar();
      fixture.detectChanges();

      expect(aside.classList.contains('w-64')).toBeTrue();
      expect(main.clientWidth).toBe(anchoExpandido);
      expect(main.scrollWidth).toBeLessThanOrEqual(main.clientWidth);
    });

    it('una instancia nueva en escritorio arranca expandida sin persistir el toggle', () => {
      const primera = montarFixtureEnTramo('escritorio');
      primera.componentInstance.alternarSidebar();
      primera.detectChanges();

      expect(primera.componentInstance.sidebarAbierto()).toBeFalse();
      primera.destroy();

      const segunda = montarFixtureEnTramo('escritorio');
      const aside = (segunda.nativeElement as HTMLElement).querySelector(
        'aside',
      )!;

      expect(segunda.componentInstance.sidebarAbierto()).toBeTrue();
      expect(aside.classList.contains('w-64')).toBeTrue();
      expect(aside.classList.contains('w-20')).toBeFalse();
    });
  });

  /**
   * Feature 031, T7/AC-19, AC-22: altura con `dvh`, padding móvil, scroll
   * condicional, objetivos táctiles de 44×44 y movimiento reducido. El contraste
   * y la medición de `visualViewport` a 375×667 son evidencia manual y quedan
   * fuera de Karma.
   */
  describe('altura, padding, táctil y movimiento reducido (031, T7)', () => {
    it('aplica dvh al shell y al diálogo y conserva el recorte del shell', () => {
      const fixture = montarFixtureEnTramo('escritorio');
      const compilado = fixture.nativeElement as HTMLElement;
      const shell = compilado.querySelector<HTMLElement>('.flex.h-screen')!;
      const dialogo = compilado.querySelector<HTMLDialogElement>(
        'dialog#menu-movil',
      )!;

      expect(shell.classList.contains('h-screen')).toBeTrue();
      expect(
        shell.classList.contains('supports-[height:100dvh]:h-dvh'),
      ).toBeTrue();
      expect(shell.classList.contains('overflow-hidden')).toBeTrue();
      expect(shell.classList.contains('[contain:paint]')).toBeTrue();

      expect(dialogo.classList.contains('h-screen')).toBeTrue();
      expect(
        dialogo.classList.contains('supports-[height:100dvh]:h-dvh'),
      ).toBeTrue();
      expect(
        dialogo.classList.contains('motion-reduce:transition-none'),
      ).toBeTrue();
    });

    it('respeta prefers-reduced-motion en el aside y en el panel', () => {
      for (const tramo of ['tablet', 'escritorio'] as TramoPrueba[]) {
        const fixture = montarFixtureEnTramo(tramo);
        const compilado = fixture.nativeElement as HTMLElement;
        const aside = compilado.querySelector('aside')!;
        const dialogo = compilado.querySelector('dialog#menu-movil')!;

        expect(aside.classList.contains('motion-reduce:transition-none'))
          .withContext(tramo)
          .toBeTrue();
        expect(dialogo.classList.contains('motion-reduce:transition-none'))
          .withContext(tramo)
          .toBeTrue();
      }
    });

    it('aplica padding responsive y mantiene el scroll condicional del main', () => {
      const escritorio = montarFixtureEnTramo('escritorio');
      const mainEscritorio = (escritorio.nativeElement as HTMLElement).querySelector(
        'main',
      )!;

      expect(mainEscritorio.classList.contains('p-4')).toBeTrue();
      expect(mainEscritorio.classList.contains('md:p-6')).toBeTrue();
      expect(mainEscritorio.classList.contains('p-6')).toBeFalse();
      expect(mainEscritorio.classList.contains('overflow-x-hidden')).toBeTrue();
      expect(mainEscritorio.classList.contains('overflow-y-auto')).toBeTrue();
      expect(mainEscritorio.classList.contains('overflow-y-hidden')).toBeFalse();

      const movil = montarFixtureEnTramo('movil');
      const compiladoMovil = movil.nativeElement as HTMLElement;
      const mainMovil = compiladoMovil.querySelector('main')!;
      const disparador = compiladoMovil.querySelector<HTMLButtonElement>(
        '#disparadorMenu',
      )!;

      expect(mainMovil.classList.contains('p-4')).toBeTrue();
      expect(mainMovil.classList.contains('md:p-6')).toBeTrue();
      expect(mainMovil.classList.contains('overflow-y-auto')).toBeTrue();

      disparador.click();
      movil.detectChanges();

      expect(mainMovil.classList.contains('overflow-y-hidden')).toBeTrue();
      expect(mainMovil.classList.contains('overflow-y-auto')).toBeFalse();
    });

    it('da caja de 44×44 al disparador y al cierre, y 44 de alto a la navegación', () => {
      const fixture = montarFixtureEnTramo('movil');
      const compilado = fixture.nativeElement as HTMLElement;
      const disparador = compilado.querySelector<HTMLButtonElement>(
        '#disparadorMenu',
      )!;

      expect(disparador.classList.contains('h-11')).toBeTrue();
      expect(disparador.classList.contains('w-11')).toBeTrue();
      expect(disparador.classList.contains('focus-visible:ring-2')).toBeTrue();

      disparador.click();
      fixture.detectChanges();

      const dialogo = compilado.querySelector<HTMLDialogElement>(
        'dialog#menu-movil',
      )!;
      const cerrar = dialogo.querySelector<HTMLButtonElement>(
        '[data-cerrar-menu]',
      )!;

      expect(cerrar.classList.contains('h-11')).toBeTrue();
      expect(cerrar.classList.contains('w-11')).toBeTrue();
      expect(cerrar.classList.contains('focus-visible:ring-2')).toBeTrue();

      const cajaDisparador = disparador.getBoundingClientRect();
      const cajaCerrar = cerrar.getBoundingClientRect();
      expect(cajaDisparador.width).toBeGreaterThanOrEqual(44);
      expect(cajaDisparador.height).toBeGreaterThanOrEqual(44);
      expect(cajaCerrar.width).toBeGreaterThanOrEqual(44);
      expect(cajaCerrar.height).toBeGreaterThanOrEqual(44);

      const enlaces = Array.from(
        dialogo.querySelectorAll<HTMLAnchorElement>('nav a[href]'),
      );
      expect(enlaces.length).toBeGreaterThan(0);
      for (const enlace of enlaces) {
        const contexto = enlace.getAttribute('href') ?? '';
        expect(enlace.classList.contains('py-3'))
          .withContext(contexto)
          .toBeTrue();
        expect(enlace.getBoundingClientRect().height)
          .withContext(contexto)
          .toBeGreaterThanOrEqual(44);
      }
    });
  });

  /**
   * Feature 031, corrección post-smoke (07/Dic/2026): con la barra compacta los
   * enlaces del menú solo muestran el icono `aria-hidden`; deben conservar un
   * nombre accesible. En escritorio expandido el nombre vuelve a venir del
   * texto visible y no se duplica `aria-label`. Pedidos conserva su
   * `aria-label` dinámico de la 016.
   */
  describe('nombres accesibles del menú por tramo (031, corrección post-smoke)', () => {
    it('tablet compacta: todos los enlaces del nav tienen aria-label', () => {
      for (const rol of [
        'Administrador',
        'Bodeguero',
        'Solicitante',
        'Superadmin',
      ]) {
        autenticacionFalsa.identidad.set({
          ...IDENTIDAD_RESUELTA,
          rol,
          institucion: rol === 'Superadmin' ? null : INSTITUCION,
        });
        const compilado = montarEnTramo('tablet');
        const enlaces = Array.from(
          compilado.querySelectorAll<HTMLAnchorElement>('nav a[href]'),
        );

        expect(enlaces.length).withContext(rol).toBeGreaterThan(0);
        for (const enlace of enlaces) {
          const nombre = (enlace.getAttribute('aria-label') ?? '').trim();
          expect(nombre)
            .withContext(`${rol} · ${enlace.getAttribute('href')}`)
            .not.toBe('');
        }
      }
    });

    it('escritorio expandido: el nombre viene del texto y no se duplica', () => {
      const compilado = montarEnTramo('escritorio');
      const enlaces = Array.from(
        compilado.querySelectorAll<HTMLAnchorElement>('nav a[href]'),
      );

      for (const enlace of enlaces) {
        const href = enlace.getAttribute('href') ?? '';
        const texto = (enlace.textContent ?? '').replace(/\s+/g, ' ').trim();

        if (href === '/tickets') {
          // La 016 conserva su nombre accesible con el contador de acciones.
          expect(enlace.getAttribute('aria-label')).toContain('Pedidos');
          expect(texto).toContain('Pedidos');
          continue;
        }

        expect(enlace.getAttribute('aria-label'))
          .withContext(href)
          .toBeNull();
        expect(texto).withContext(href).not.toBe('');
      }
    });
  });
});
