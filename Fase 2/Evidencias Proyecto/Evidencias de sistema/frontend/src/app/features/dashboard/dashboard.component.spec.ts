import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { WritableSignal, signal } from '@angular/core';
import { ComponentFixture, TestBed, fakeAsync, tick } from '@angular/core/testing';

import { AutenticacionService } from '../../core/services/auth.service';
import { TiempoRealService } from '../../core/services/tiempo-real.service';
import type {
  CambioTiempoReal,
  DominioTiempoReal,
  MotivoTiempoReal,
} from '../../core/services/tiempo-real.service';
import { URL_API } from '../../shared/config/url-api';
import {
  DashboardAnalitico,
  IdentidadAutenticada,
} from '../../shared/interfaces';
import { DashboardComponent } from './dashboard.component';

/**
 * Doble del hub de tiempo real (Feature 028, T15) para el dashboard. Registra
 * las suscripciones —cambio y resincronización— y permite emitir frames a mano
 * sin abrir `fetch` ni tocar la sesión de Clerk.
 */
class TiempoRealServiceFalso {
  readonly dominiosSuscritos: Array<readonly DominioTiempoReal[]> = [];
  /** Último frame de cambio entregado, para fijar que la marca es `dashboard`. */
  ultimoCambio: CambioTiempoReal | null = null;

  private readonly suscripcionesCambio: Array<{
    readonly dominios: readonly DominioTiempoReal[];
    readonly callback: (cambio: CambioTiempoReal) => void;
  }> = [];

  private readonly resincronizaciones = new Set<() => void>();

  alCambio(
    dominios: readonly DominioTiempoReal[],
    callback: (cambio: CambioTiempoReal) => void,
  ): () => void {
    const suscripcion = { dominios, callback };
    this.dominiosSuscritos.push(dominios);
    this.suscripcionesCambio.push(suscripcion);
    return () => {
      const indice = this.suscripcionesCambio.indexOf(suscripcion);
      if (indice >= 0) {
        this.suscripcionesCambio.splice(indice, 1);
      }
    };
  }

  alResincronizar(callback: () => void): () => void {
    this.resincronizaciones.add(callback);
    return () => {
      this.resincronizaciones.delete(callback);
    };
  }

  /** Suscripciones vivas: una de cambio y una de resincronización por vista. */
  get suscripcionesActivas(): number {
    return this.suscripcionesCambio.length + this.resincronizaciones.size;
  }

  emitirCambio(
    dominios: readonly DominioTiempoReal[],
    motivo: MotivoTiempoReal = 'cambio',
  ): void {
    this.ultimoCambio = { dominios, motivo };
    for (const suscripcion of [...this.suscripcionesCambio]) {
      if (dominios.some((dominio) => suscripcion.dominios.includes(dominio))) {
        suscripcion.callback({ dominios, motivo });
      }
    }
  }

  emitirResincronizacion(): void {
    for (const callback of [...this.resincronizaciones]) {
      callback();
    }
  }
}

/**
 * Feature 009 (T9): contrato de la vista del dashboard consolidado.
 *
 * Seam bajo prueba: la **interfaz publica del componente** — el DOM renderizado
 * y la(s) peticion(es) HTTP del `DashboardService` real bajo `HttpTestingController`.
 * Solo se asertan textos, encabezados, roles ARIA y numero de peticiones: nada de
 * clases Tailwind ni estructura interna fragil.
 *
 * Estado verde: el `DashboardComponent` carga la respuesta consolidada via
 * `DashboardService.obtenerDashboard()` al inicializar, con `signal()` para
 * carga/datos/error y `computed()` para las secciones, y ofrece reintento. Esta
 * spec fija el contrato de presentacion; el servicio/cliente HTTP tiene su propia
 * suite (`dashboard.service.spec.ts`).
 *
 * Contrato de template que fija esta spec:
 *   - cuatro KPI con las etiquetas exactas «Unidades en Stock», «Pedidos Activos»,
 *     «Departamentos» y «Alertas de Stock», con los valores del DTO;
 *   - sin el placeholder «Estado de Sedes Descentralizadas» ni cifras de ejemplo;
 *   - un listado de alertas con producto, sede, stock actual y minimo;
 *   - seccion «Actividad Reciente» solo si `actividad_disponible` es `true`; con
 *     `actividad_disponible=false` (Solicitante) no se pinta y **no** se consulta
 *     `/inventario/movimientos`;
 *   - durante la carga, un esqueleto `role="status"` por bloque visible (indicadores,
 *     alertas y, si está disponible, actividad; Feature 029, enmienda EC);
 *   - ante fallo, un `[role="alert"]` con un boton «Reintentar» que repite la
 *     lectura (sin restaurar cifras ficticias);
 *   - sin datos, KPI en cero y vacios explícitos («No hay alertas de stock.»,
 *     «Sin movimientos recientes.»).
 */
describe('DashboardComponent', () => {
  const RUTA_DASHBOARD = `${URL_API}/dashboard/`;
  const RUTA_MOVIMIENTOS = `${URL_API}/inventario/movimientos`;

  /** Respuesta institucional: alertas atribuidas por institución y actividad. */
  function crearDashboard(
    sobrescribir: Partial<DashboardAnalitico> = {},
  ): DashboardAnalitico {
    return {
      kpi: {
        unidades_en_stock: 4321,
        tickets_activos: 76,
        total_departamentos: 87,
        total_alertas: 9,
      },
      alertas: [
        {
          sede_id: 11,
          sede_nombre: 'Sede Central',
          producto_id: 101,
          producto_nombre: 'Papel Bond',
          stock_actual: 2,
          stock_minimo: 10,
          institucion_id: 'INSTA',
          institucion_nombre: 'Instituto Alfa',
        },
        {
          sede_id: 12,
          sede_nombre: 'Bodega Norte',
          producto_id: 202,
          producto_nombre: 'Toner HP',
          stock_actual: 1,
          stock_minimo: 5,
          institucion_id: 'INSTB',
          institucion_nombre: 'Instituto Beta',
        },
      ],
      actividad_disponible: true,
      actividad_movimientos: [
        {
          movimiento_id: 501,
          tipo_movimiento: 'ENTRADA',
          cantidad: 15,
          fecha_movimiento: '2026-04-01T08:00:00',
          producto_id: 101,
          producto_nombre: 'Papel Bond',
          sede_id: 11,
          sede_nombre: 'Sede Central',
          institucion_id: 'INSTA',
          institucion_nombre: 'Instituto Alfa',
        },
      ],
      ...sobrescribir,
    };
  }

  /** Respuesta sin datos: KPI en cero y listas vacias. */
  function crearDashboardVacio(): DashboardAnalitico {
    return {
      kpi: {
        unidades_en_stock: 0,
        tickets_activos: 0,
        total_departamentos: 0,
        total_alertas: 0,
      },
      alertas: [],
      actividad_disponible: true,
      actividad_movimientos: [],
    };
  }

  /** Respuesta del Solicitante: KPI/alertas de su ámbito, actividad no disponible. */
  function crearDashboardSolicitante(): DashboardAnalitico {
    return {
      kpi: {
        unidades_en_stock: 40,
        tickets_activos: 3,
        total_departamentos: 2,
        total_alertas: 1,
      },
      alertas: [
        {
          sede_id: 31,
          sede_nombre: 'Sede Sur',
          producto_id: 301,
          producto_nombre: 'Resma Carta',
          stock_actual: 1,
          stock_minimo: 8,
          institucion_id: 'INSTA',
          institucion_nombre: 'Instituto Alfa',
        },
      ],
      actividad_disponible: false,
      actividad_movimientos: [],
    };
  }

  /** Respuesta posterior a una mutación: KPI, alertas y actividad distintos. */
  function crearDashboardActualizado(): DashboardAnalitico {
    return {
      kpi: {
        unidades_en_stock: 9876,
        tickets_activos: 54,
        total_departamentos: 87,
        total_alertas: 8,
      },
      alertas: [
        {
          sede_id: 99,
          sede_nombre: 'Bodega Sur',
          producto_id: 909,
          producto_nombre: 'Grapas Grandes',
          stock_actual: 0,
          stock_minimo: 4,
          institucion_id: 'INSTA',
          institucion_nombre: 'Instituto Alfa',
        },
      ],
      actividad_disponible: true,
      actividad_movimientos: [
        {
          movimiento_id: 777,
          tipo_movimiento: 'SALIDA',
          cantidad: 3,
          fecha_movimiento: '2026-04-02T09:00:00',
          producto_id: 909,
          producto_nombre: 'Grapas Grandes',
          sede_id: 99,
          sede_nombre: 'Bodega Sur',
          institucion_id: 'INSTA',
          institucion_nombre: 'Instituto Alfa',
        },
      ],
    };
  }

  function crearIdentidad(
    rol: string,
    contexto: {
      sede?: IdentidadAutenticada['sede'];
      departamento?: IdentidadAutenticada['departamento'];
    } = {},
  ): IdentidadAutenticada {
    return {
      usuario_id: 7,
      sub: 'user_dashboard',
      nombre: 'Dana',
      apellido: 'Rivas',
      correo: 'dana.rivas@losalpes.cl',
      rol,
      institucion: { institucion_id: 'INSTA', nombre: 'Instituto Alfa' },
      sede: contexto.sede ?? null,
      departamento: contexto.departamento ?? null,
    };
  }

  let fixture: ComponentFixture<DashboardComponent>;
  let httpMock: HttpTestingController;
  let tiempoReal: TiempoRealServiceFalso;
  /** Identidad local (`/auth/me`) como señal: doble, sin arrancar Clerk. */
  let identidad: WritableSignal<IdentidadAutenticada | null>;

  beforeEach(async () => {
    // La identidad por defecto tiene dashboard (Feature 017 retira `/dashboard`
    // al Superadmin); las notas y avisos de alcance usan identidades explícitas.
    identidad = signal<IdentidadAutenticada | null>(crearIdentidad('Administrador'));
    tiempoReal = new TiempoRealServiceFalso();

    await TestBed.configureTestingModule({
      imports: [DashboardComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        // La vista no decide ámbito ni autorización (lo hace el servidor); aun
        // así se inyecta la identidad en el formato de la casa para cubrir el rol.
        { provide: AutenticacionService, useValue: { identidad } },
        // El hub real abriría `fetch` y dependería de Clerk; el doble permite
        // emitir frames de la Feature 028 sin conexión.
        { provide: TiempoRealService, useValue: tiempoReal },
      ],
    }).compileComponents();

    httpMock = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(DashboardComponent);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  /** Texto visible completo del dashboard. */
  function texto(): string {
    return (fixture.nativeElement as HTMLElement).textContent ?? '';
  }

  /** Dispara la carga inicial y resuelve la unica peticion con `dto`. */
  function montar(dto: DashboardAnalitico = crearDashboard()) {
    fixture.detectChanges();
    const peticion = httpMock.expectOne(RUTA_DASHBOARD);
    peticion.flush(dto);
    fixture.detectChanges();
    return peticion;
  }

  /** Boton de reintento del estado de error, por su texto accesible. */
  function botonReintentar(): HTMLButtonElement | undefined {
    const botones = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    );
    return botones.find((boton) => /reintentar/i.test(boton.textContent ?? ''));
  }

  // -------------------------------------------------------------------------
  // Carga y contrato HTTP
  // -------------------------------------------------------------------------

  it('AC-15: pide el dashboard una sola vez al inicializar', () => {
    fixture.detectChanges();

    const peticion = httpMock.expectOne(RUTA_DASHBOARD);
    expect(peticion.request.method).toBe('GET');
    peticion.flush(crearDashboard());
    fixture.detectChanges();

    // Sin peticiones duplicadas.
    httpMock.expectNone(RUTA_DASHBOARD);
  });

  it('AC-8: no envía institución ni parámetros de ámbito', () => {
    fixture.detectChanges();

    const peticion = httpMock.expectOne(RUTA_DASHBOARD);
    expect(peticion.request.params.keys()).toEqual([]);
    expect(peticion.request.body).toBeNull();
    expect(peticion.request.headers.get('X-Institucion-Id')).toBeNull();

    peticion.flush(crearDashboard());
    fixture.detectChanges();
  });

  it('AC-15: no consulta el historial de movimientos para armar la actividad', () => {
    montar();

    httpMock.expectNone(RUTA_MOVIMIENTOS);
  });

  // -------------------------------------------------------------------------
  // AC-1/AC-15: KPI y retiro del placeholder
  // -------------------------------------------------------------------------

  it('AC-1: las cuatro tarjetas usan sus etiquetas exactas', () => {
    montar();

    const etiquetas = [
      'Unidades en Stock',
      'Pedidos Activos',
      'Departamentos',
      'Alertas de Stock',
    ];
    for (const etiqueta of etiquetas) {
      expect(texto()).withContext(etiqueta).toContain(etiqueta);
    }
  });

  it('AC-1: muestra los valores numéricos del DTO', () => {
    montar();

    for (const valor of ['4321', '76', '87', '9']) {
      expect(texto()).withContext(valor).toContain(valor);
    }
  });

  it('AC-11: los cuatro KPI usan claves semánticas con tamaño 28', () => {
    montar();

    const iconos = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('app-icono[data-icono]'),
    ) as HTMLElement[];

    for (const clave of ['inventario', 'pedidos', 'departamentos', 'alerta']) {
      const icono = iconos.find(
        (elemento) => elemento.getAttribute('data-icono') === clave,
      );
      expect(icono).withContext(clave).toBeDefined();
      expect(
        (icono!.querySelector('ng-icon') as HTMLElement | null)?.style.getPropertyValue(
          '--ng-icon__size',
        ),
      )
        .withContext(clave)
        .toBe('28px');
    }
  });

  it('AC-11: la actividad distingue entrada y salida con tamaño 16', () => {
    montar(
      crearDashboard({
        actividad_movimientos: [
          ...crearDashboard().actividad_movimientos,
          ...crearDashboardActualizado().actividad_movimientos,
        ],
      }),
    );

    const iconos = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('app-icono[data-icono]'),
    ) as HTMLElement[];

    for (const clave of ['entrada', 'salida']) {
      const icono = iconos.find(
        (elemento) => elemento.getAttribute('data-icono') === clave,
      );
      expect(icono).withContext(clave).toBeDefined();
      expect(
        (icono!.querySelector('ng-icon') as HTMLElement | null)?.style.getPropertyValue(
          '--ng-icon__size',
        ),
      )
        .withContext(clave)
        .toBe('16px');
    }
  });

  it('AC-15: retira el placeholder «Estado de Sedes Descentralizadas»', () => {
    montar();

    expect(texto()).not.toContain('Estado de Sedes Descentralizadas');
  });

  it('AC-15: no presenta cifras ni actividad de ejemplo', () => {
    montar();

    expect(texto()).not.toContain('1,240');
    expect(texto()).not.toContain('Se añadieron 200 lápices');
  });

  // -------------------------------------------------------------------------
  // AC-5: log de alertas
  // -------------------------------------------------------------------------

  it('AC-5: lista las alertas con producto, sede, stock actual y mínimo', () => {
    montar();

    const visible = texto();
    expect(visible).toContain('Papel Bond');
    expect(visible).toContain('Sede Central');
    expect(visible).toContain('Toner HP');
    expect(visible).toContain('Bodega Norte');
  });

  // -------------------------------------------------------------------------
  // AC-6/AC-7: actividad reciente y atribución
  // -------------------------------------------------------------------------

  it('AC-6/AC-7: muestra la Actividad Reciente con movimientos y su atribución', () => {
    montar();

    const visible = texto();
    expect(visible).toContain('Actividad Reciente');
    expect(visible).toContain('Papel Bond');
    expect(visible).toContain('Instituto Alfa');
  });

  it('AC-7: cada alerta global conserva su institución', () => {
    montar();

    const visible = texto();
    expect(visible).toContain('Instituto Alfa');
    expect(visible).toContain('Instituto Beta');
  });

  // -------------------------------------------------------------------------
  // AC-10: Solicitante sin actividad
  // -------------------------------------------------------------------------

  it('AC-10: el Solicitante no ve actividad y no consulta el historial', () => {
    identidad.set(crearIdentidad('Solicitante'));

    montar(crearDashboardSolicitante());

    expect(texto()).not.toContain('Actividad Reciente');
    httpMock.expectNone(RUTA_MOVIMIENTOS);
  });

  // -------------------------------------------------------------------------
  // AC-15: estados de carga, vacío y error recuperable
  // -------------------------------------------------------------------------

  it('AC-15: durante la carga identifica el estado pendiente', () => {
    fixture.detectChanges();

    const indicador = (fixture.nativeElement as HTMLElement).querySelector(
      '[role="status"]',
    );
    expect(indicador).withContext('indicador de carga').toBeTruthy();

    // Se resuelve la lectura para no dejar peticiones pendientes.
    httpMock.expectOne(RUTA_DASHBOARD).flush(crearDashboard());
    fixture.detectChanges();
  });

  it('AC-15: sin datos muestra ceros y vacíos explícitos', () => {
    montar(crearDashboardVacio());

    const visible = texto();
    expect(visible).toContain('0');
    expect(visible.toLowerCase()).toContain('no hay alertas');
    expect(visible.toLowerCase()).toContain('sin movimientos');
  });

  it('AC-15: ante fallo informa un error recuperable con acción de reintento', () => {
    fixture.detectChanges();

    httpMock
      .expectOne(RUTA_DASHBOARD)
      .flush({ detail: 'boom' }, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();

    const alerta = (fixture.nativeElement as HTMLElement).querySelector(
      '[role="alert"]',
    );
    expect(alerta).withContext('alerta de error').toBeTruthy();
    expect(botonReintentar()).withContext('botón de reintento').toBeTruthy();
  });

  it('AC-15: el reintento vuelve a pedir el dashboard y limpia el error', () => {
    fixture.detectChanges();

    httpMock
      .expectOne(RUTA_DASHBOARD)
      .flush({ detail: 'boom' }, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();

    botonReintentar()?.click();
    fixture.detectChanges();

    const reintento = httpMock.expectOne(RUTA_DASHBOARD);
    reintento.flush(crearDashboard());
    fixture.detectChanges();

    expect(
      (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]'),
    ).toBeNull();
  });

  // -------------------------------------------------------------------------
  // Enmienda §10 (04/Dic/2026): nota/aviso de alcance y errores de ámbito
  // -------------------------------------------------------------------------

  /**
   * AC-26: la nota de alcance y el aviso de sede no asignada son **presentación**
   * derivada de `/auth/me`; no agregan peticiones, selectores ni parámetros. Los
   * 403/409 del Solicitante usan el estado de error existente (`role="alert"` y
   * «Reintentar») con los mensajes propios de D-16, nunca el `detail` crudo.
   */
  describe('alcance por rol (enmienda 009 §10, AC-26)', () => {
    const SEDE_MAIPU: NonNullable<IdentidadAutenticada['sede']> = {
      sede_id: 2,
      nombre: 'Sede Maipu',
    };
    const DEPARTAMENTO_BIBLIOTECA: NonNullable<
      IdentidadAutenticada['departamento']
    > = {
      departamento_id: 6,
      nombre: 'Biblioteca',
    };

    it('AC-26: el Bodeguero con sede ve la nota de su sede y no tiene selector', () => {
      identidad.set(crearIdentidad('Bodeguero', { sede: SEDE_MAIPU }));

      fixture.detectChanges();
      const peticion = httpMock.expectOne(RUTA_DASHBOARD);
      // La petición sigue siendo el único `GET /dashboard/` y no lleva ámbito.
      expect(peticion.request.params.keys()).toEqual([]);
      peticion.flush(crearDashboardVacio());
      fixture.detectChanges();

      expect(texto()).toContain('Datos de tu sede: Sede Maipu.');
      expect(
        (fixture.nativeElement as HTMLElement).querySelector('select'),
      )
        .withContext('sin selector de sede')
        .toBeNull();
      httpMock.expectNone(RUTA_MOVIMIENTOS);
    });

    it('AC-26: el Solicitante ve la nota de departamento y sede, sin actividad ni historial', () => {
      identidad.set(
        crearIdentidad('Solicitante', {
          sede: SEDE_MAIPU,
          departamento: DEPARTAMENTO_BIBLIOTECA,
        }),
      );

      montar(crearDashboardSolicitante());

      expect(texto()).toContain(
        'Tickets de tu departamento: Biblioteca; stock y alertas de la sede: Sede Maipu.',
      );
      expect(texto()).not.toContain('Actividad Reciente');
      httpMock.expectNone(RUTA_MOVIMIENTOS);
    });

    it('AC-26: el Administrador no ve nota de alcance', () => {
      montar(); // Identidad por defecto: Administrador.

      const visible = texto();
      expect(visible).not.toContain('Datos de tu sede');
      expect(visible).not.toContain('Tickets de tu departamento');
      expect(visible).not.toContain('no tiene una sede asignada');
    });

    it('AC-26: el Bodeguero sin sede ve el aviso informativo con los KPI en cero y sin role="alert"', () => {
      identidad.set(crearIdentidad('Bodeguero')); // Sin sede.

      montar(crearDashboardVacio());

      expect(texto()).toContain(
        'Tu usuario no tiene una sede asignada. Los indicadores aparecen en cero hasta que un administrador te asigne una sede.',
      );
      expect(fixture.componentInstance.kpi()).toEqual({
        unidades_en_stock: 0,
        tickets_activos: 0,
        total_departamentos: 0,
        total_alertas: 0,
      });
      expect(
        (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]'),
      )
        .withContext('el aviso informativo no es un error')
        .toBeNull();
      expect(botonReintentar()).withContext('sin reintento').toBeUndefined();
      expect(texto()).not.toContain('Datos de tu sede');
    });

    it('AC-26: el 403 del Solicitante sin departamento muestra el mensaje propio y no pinta el dashboard', () => {
      identidad.set(crearIdentidad('Solicitante')); // Sin departamento ni sede.

      fixture.detectChanges();
      httpMock.expectOne(RUTA_DASHBOARD).flush(
        { detail: 'La institución del usuario no pudo resolverse' },
        { status: 403, statusText: 'Forbidden' },
      );
      fixture.detectChanges();

      const alerta = (fixture.nativeElement as HTMLElement).querySelector(
        '[role="alert"]',
      );
      expect(alerta).withContext('estado de error de ámbito').toBeTruthy();
      const mensaje = alerta?.textContent ?? '';
      expect(mensaje).toContain(
        'Tu usuario no tiene un departamento asignado. El dashboard no está disponible hasta que un administrador te asigne uno.',
      );
      expect(mensaje).not.toContain('La institución del usuario no pudo resolverse');
      expect(texto()).not.toContain('Unidades en Stock');
      expect(texto()).not.toContain('Alertas de Stock');
      expect(botonReintentar()).withContext('reintento').toBeTruthy();

      botonReintentar()?.click();
      fixture.detectChanges();

      const reintento = httpMock.expectOne(RUTA_DASHBOARD);
      reintento.flush(crearDashboardSolicitante());
      fixture.detectChanges();

      expect(
        (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]'),
      ).toBeNull();
    });

    it('AC-26: el 409 del departamento sin sede muestra el mensaje propio y el reintento relee', () => {
      identidad.set(
        crearIdentidad('Solicitante', {
          departamento: DEPARTAMENTO_BIBLIOTECA,
        }), // Departamento sin sede.
      );

      fixture.detectChanges();
      httpMock.expectOne(RUTA_DASHBOARD).flush(
        { detail: 'El departamento del solicitante no tiene una sede asignada' },
        { status: 409, statusText: 'Conflict' },
      );
      fixture.detectChanges();

      const alerta = (fixture.nativeElement as HTMLElement).querySelector(
        '[role="alert"]',
      );
      expect(alerta).withContext('estado de error de ámbito').toBeTruthy();
      const mensaje = alerta?.textContent ?? '';
      expect(mensaje).toContain(
        'La sede de tu departamento no está asignada. El dashboard de stock y alertas no está disponible hasta que un administrador la asigne.',
      );
      expect(mensaje).not.toContain(
        'El departamento del solicitante no tiene una sede asignada',
      );
      expect(texto()).not.toContain('Unidades en Stock');
      expect(texto()).not.toContain('Tickets de tu departamento');

      botonReintentar()?.click();
      fixture.detectChanges();

      const reintento = httpMock.expectOne(RUTA_DASHBOARD);
      reintento.flush(crearDashboardSolicitante());
      fixture.detectChanges();

      expect(
        (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]'),
      ).toBeNull();
    });
  });

  /**
   * Feature 028, T19: el dashboard se suscribe al hub y relee el DTO
   * consolidado de forma silenciosa ante `pedidos`, `inventario` y la marca
   * sintética `dashboard`. El refresco no enciende `cargando`, no muestra el
   * placeholder inicial, conserva los datos previos si falla y no añade
   * lecturas (spec §5.4, AC-12/AC-28).
   */
  describe('actualización en tiempo real (Feature 028, T19)', () => {
    /** Indicador del placeholder de carga inicial, por su rol ARIA. */
    function placeholder(): Element | null {
      return (fixture.nativeElement as HTMLElement).querySelector(
        '[role="status"]',
      );
    }

    it('se suscribe una sola vez a pedidos, inventario y la marca dashboard', () => {
      montar();

      expect(tiempoReal.dominiosSuscritos).toEqual([
        ['pedidos', 'inventario', 'dashboard'],
      ]);
      expect(tiempoReal.suscripcionesActivas).toBe(2);
    });

    it('un frame pedidos relee el dashboard una vez y actualiza KPI, alertas y actividad', fakeAsync(() => {
      montar();
      expect(texto()).toContain('4321');
      httpMock.expectNone(RUTA_DASHBOARD);

      tiempoReal.emitirCambio(['pedidos'], 'alta');

      // La agrupación espera la ventana de silencio de 250 ms.
      tick(249);
      httpMock.expectNone(RUTA_DASHBOARD);

      tick(1);
      const peticiones = httpMock.match(RUTA_DASHBOARD);
      expect(peticiones.length).toBe(1);

      // En vuelo: ni placeholder ni pérdida de los KPI ya visibles.
      fixture.detectChanges();
      expect(fixture.componentInstance.cargando()).toBe(false);
      expect(placeholder()).toBeNull();
      expect(texto()).toContain('4321');

      peticiones[0].flush(crearDashboardActualizado());
      tick();
      fixture.detectChanges();

      // El DTO nuevo reemplaza KPI, alertas y actividad en una sola lectura.
      expect(texto()).toContain('9876');
      expect(texto()).toContain('Grapas Grandes');
      expect(texto()).toContain('Bodega Sur');
      expect(texto()).not.toContain('Papel Bond');
      // El refresco no consulta el historial ni repite la lectura.
      httpMock.expectNone(RUTA_MOVIMIENTOS);
      httpMock.expectNone(RUTA_DASHBOARD);
      expect(placeholder()).toBeNull();
    }));

    it('un frame inventario también refresca el dashboard una vez', fakeAsync(() => {
      montar();

      tiempoReal.emitirCambio(['inventario'], 'movimiento');
      tick(250);

      const peticiones = httpMock.match(RUTA_DASHBOARD);
      expect(peticiones.length).toBe(1);

      peticiones[0].flush(crearDashboardActualizado());
      tick();
      fixture.detectChanges();

      expect(fixture.componentInstance.kpi()?.unidades_en_stock).toBe(9876);
      expect(texto()).toContain('9876');
      httpMock.expectNone(RUTA_MOVIMIENTOS);
    }));

    it('un frame dashboard sintético refresca sin exponer el dominio oculto', fakeAsync(() => {
      montar();

      // La conexión solo conoce la marca: `pedidos`/`inventario` pueden estar
      // ocultos por capacidad y el frame no los nombra (AC-28).
      tiempoReal.emitirCambio(['dashboard'], 'cambio');
      tick(250);

      const peticiones = httpMock.match(RUTA_DASHBOARD);
      expect(peticiones.length).toBe(1);
      expect(tiempoReal.ultimoCambio).toEqual({
        dominios: ['dashboard'],
        motivo: 'cambio',
      });

      peticiones[0].flush(crearDashboardActualizado());
      tick();
      fixture.detectChanges();

      expect(texto()).toContain('9876');
      expect(texto()).toContain('Grapas Grandes');
      // La marca solo invalida el dashboard: ninguna otra lectura (§5.4 regla 7).
      httpMock.expectNone(RUTA_MOVIMIENTOS);
      httpMock.expectNone(RUTA_DASHBOARD);
    }));

    it('una ráfaga de resincronización y cambio comparte el agrupador', fakeAsync(() => {
      montar();

      tiempoReal.emitirCambio(['pedidos'], 'aprobacion');
      tiempoReal.emitirResincronizacion();
      tick(250);

      const peticiones = httpMock.match(RUTA_DASHBOARD);
      expect(peticiones.length).toBe(1);

      peticiones[0].flush(crearDashboardActualizado());
      tick();
    }));

    it('no enciende cargando y un fallo conserva datos y KPI previos', fakeAsync(() => {
      montar();
      const previos = fixture.componentInstance.datos();

      tiempoReal.emitirCambio(['pedidos'], 'retiro');
      tick(250);

      const peticion = httpMock.expectOne(RUTA_DASHBOARD);
      // En vuelo: sin placeholder y con los KPI anteriores a la vista.
      fixture.detectChanges();
      expect(fixture.componentInstance.cargando()).toBe(false);
      expect(placeholder()).toBeNull();
      expect(texto()).toContain('4321');

      peticion.flush(
        { detail: 'boom' },
        { status: 500, statusText: 'Server Error' },
      );
      tick();
      fixture.detectChanges();

      // Un fallo del refresco no borra lo mostrado ni publica error global.
      expect(fixture.componentInstance.datos()).toBe(previos);
      expect(fixture.componentInstance.cargando()).toBe(false);
      expect(fixture.componentInstance.mensajeError()).toBeNull();
      expect(texto()).toContain('4321');
      expect(texto()).not.toContain('No se pudo cargar el dashboard');
      expect(
        (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]'),
      ).toBeNull();

      // El agrupador quedó libre: una nueva invalidación vuelve a releer.
      tiempoReal.emitirCambio(['pedidos'], 'edicion');
      tick(250);
      httpMock.expectOne(RUTA_DASHBOARD).flush(crearDashboardActualizado());
      tick();
      fixture.detectChanges();
      expect(texto()).toContain('9876');
    }));

    it('el Solicitante sigue sin actividad y no consulta /inventario/movimientos', fakeAsync(() => {
      identidad.set(crearIdentidad('Solicitante'));
      montar(crearDashboardSolicitante());

      tiempoReal.emitirCambio(['inventario'], 'movimiento');
      tick(250);

      httpMock.expectOne(RUTA_DASHBOARD).flush(crearDashboardSolicitante());
      tick();
      fixture.detectChanges();

      expect(fixture.componentInstance.actividadDisponible()).toBe(false);
      expect(texto()).not.toContain('Actividad Reciente');
      httpMock.expectNone(RUTA_MOVIMIENTOS);
    }));

    it('ngOnDestroy cancela las suscripciones y el agrupador', fakeAsync(() => {
      montar();
      expect(tiempoReal.suscripcionesActivas).toBe(2);

      // Deja un refresco programado y destruye antes de que dispare.
      tiempoReal.emitirCambio(['pedidos'], 'alta');
      tick(100);
      fixture.destroy();

      expect(tiempoReal.suscripcionesActivas).toBe(0);

      tiempoReal.emitirCambio(['pedidos'], 'alta');
      tiempoReal.emitirResincronizacion();
      tick(1_000);
      httpMock.expectNone(RUTA_DASHBOARD);
    }));
  });

  /**
   * Feature 029, enmienda EC (T15, AC-27): el dashboard sustituye el marcador
   * «Cargando dashboard...» por tres bloques de esqueleto —indicadores, alertas
   * de stock y actividad— con una región `role="status"` propia por bloque. La
   * actividad solo aparece si `actividadDisponible()` es verdadero, esto es,
   * cuando la vista ya conoce datos previos que la autorizan (tras una lectura
   * correcta); en la primera carga el bloque no se renderiza y solo quedan los
   * dos fijos.
   */
  describe('estados de carga por bloques (Feature 029, enmienda EC)', () => {
    /** Esqueletos renderizados, en orden de plantilla. */
    function esqueletos(): HTMLElement[] {
      return Array.from(
        (fixture.nativeElement as HTMLElement).querySelectorAll('app-esqueleto'),
      ) as HTMLElement[];
    }

    /** Esqueleto de una variante concreta, o `undefined` si no está. */
    function esqueletoDe(variante: string): HTMLElement | undefined {
      return esqueletos().find(
        (elemento) => elemento.getAttribute('data-variante') === variante,
      );
    }

    /** Regiones vivas de la vista: una por esqueleto visible. */
    function regionesEstado(): Element[] {
      return Array.from(
        (fixture.nativeElement as HTMLElement).querySelectorAll('[role="status"]'),
      );
    }

    /** Resuelve la lectura en vuelo para no dejar peticiones pendientes. */
    function resolverCarga(dto: DashboardAnalitico = crearDashboard()): void {
      httpMock.expectOne(RUTA_DASHBOARD).flush(dto);
      fixture.detectChanges();
    }

    it('AC-27: durante la carga pinta indicadores y alertas de stock con sus etiquetas', () => {
      fixture.detectChanges();

      const tarjetas = esqueletoDe('tarjetas');
      const tabla = esqueletoDe('tabla');
      expect(tarjetas).withContext('bloque de indicadores').toBeTruthy();
      expect(tabla).withContext('bloque de alertas').toBeTruthy();
      expect(tarjetas!.textContent).toContain('Cargando indicadores');
      expect(tabla!.textContent).toContain('Cargando alertas de stock');
      // El marcador de texto anterior ya no existe (AC-32, parcial).
      expect(texto()).not.toContain('Cargando dashboard');

      resolverCarga();
    });

    it('AC-27: la primera carga no pinta la actividad, que aún no está disponible', () => {
      fixture.detectChanges();

      expect(fixture.componentInstance.actividadDisponible()).toBe(false);
      // Los dos bloques fijos sí están: solo desaparecen ellos.
      expect(esqueletoDe('tarjetas')).toBeTruthy();
      expect(esqueletoDe('tabla')).toBeTruthy();
      expect(esqueletoDe('lista'))
        .withContext('bloque de actividad')
        .toBeUndefined();
      expect(texto()).not.toContain('Cargando actividad reciente');

      resolverCarga();
    });

    it('AC-27: cada bloque visible es una región role="status" y ninguna sobrevive a la lectura', () => {
      fixture.detectChanges();

      // El selector del caso de la Feature 009 sigue encontrando una región por
      // bloque visible: los esqueletos no las fusionan.
      expect(regionesEstado().length).toBe(esqueletos().length);
      expect(regionesEstado().length).toBe(2);
      for (const esqueleto of esqueletos()) {
        expect(esqueleto.getAttribute('role')).toBe('status');
        expect(esqueleto.getAttribute('aria-live')).toBe('polite');
      }

      resolverCarga();

      expect(regionesEstado()).toEqual([]);
      expect(esqueletos()).toEqual([]);
    });

    it('AC-27: el reintento con datos previos añade el bloque de actividad reciente', () => {
      montar();

      // La lectura previa autorizó la actividad y no hay esqueleto con datos.
      expect(fixture.componentInstance.actividadDisponible()).toBe(true);
      expect(esqueletoDe('lista')).toBeUndefined();

      fixture.componentInstance.reintentar();
      fixture.detectChanges();

      const lista = esqueletoDe('lista');
      expect(lista).withContext('bloque de actividad').toBeTruthy();
      expect(lista!.textContent).toContain('Cargando actividad reciente');
      expect(esqueletoDe('tarjetas')).toBeTruthy();
      expect(esqueletoDe('tabla')).toBeTruthy();
      expect(regionesEstado().length).toBe(3);

      resolverCarga(crearDashboardActualizado());
    });

    it('AC-27: el reintento sin actividad disponible mantiene oculto el bloque de actividad', () => {
      montar(crearDashboardSolicitante());

      expect(fixture.componentInstance.actividadDisponible()).toBe(false);

      fixture.componentInstance.reintentar();
      fixture.detectChanges();

      expect(esqueletoDe('tarjetas')).toBeTruthy();
      expect(esqueletoDe('tabla')).toBeTruthy();
      expect(esqueletoDe('lista'))
        .withContext('bloque de actividad')
        .toBeUndefined();
      expect(texto()).not.toContain('Cargando actividad reciente');

      resolverCarga(crearDashboardSolicitante());
    });
  });

  /**
   * Feature 031, T8/AC-14/AC-15: auditoría de F-02. La medición real a
   * 320/375 px con sesión se registra en T15; aquí se monta la raíz en un
   * contenedor de 320 px y se verifica que no desborde, además de la grilla de
   * KPI y el scroll interno de la tabla de alertas.
   */
  describe('responsive a 320 px (Feature 031, T8)', () => {
    function raiz(ancho = 320): HTMLElement {
      const host = fixture.nativeElement as HTMLElement;
      host.style.display = 'block';
      host.style.width = `${ancho}px`;
      const elemento = host.firstElementChild as HTMLElement | null;
      if (elemento === null) {
        throw new Error('El dashboard no tiene raíz');
      }
      // Fuerza el cálculo de layout antes de leer las medidas.
      void elemento.offsetWidth;
      return elemento;
    }

    it('AC-14: la raíz de F-02 no desborda a 320 px (y en los 288 px útiles del main)', () => {
      montar();

      for (const ancho of [320, 288]) {
        const contenedor = raiz(ancho);

        expect(contenedor.clientWidth).withContext(`${ancho} px`).toBe(ancho);
        expect(contenedor.scrollWidth)
          .withContext(`${ancho} px`)
          .toBeLessThanOrEqual(contenedor.clientWidth);
      }
    });

    it('AC-15: los KPI apilan a una columna y la tabla de alertas scrollea dentro', () => {
      montar();

      const host = fixture.nativeElement as HTMLElement;
      const grillaKpi = host.querySelector<HTMLElement>('.grid.grid-cols-1');
      const tabla = host.querySelector<HTMLTableElement>('table');

      expect(grillaKpi).not.toBeNull();
      expect(grillaKpi!.classList.contains('md:grid-cols-4')).toBeTrue();
      expect(tabla).not.toBeNull();
      expect(
        tabla!.parentElement?.classList.contains('overflow-x-auto'),
      ).toBeTrue();
    });
  });
});
