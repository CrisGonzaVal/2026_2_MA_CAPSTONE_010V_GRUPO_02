import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  TestRequest,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed, fakeAsync, flushMicrotasks, tick } from '@angular/core/testing';

import { URL_API } from '../../shared/config/url-api';
import { Notificacion } from '../../shared/interfaces';
import { AutenticacionService } from './auth.service';
import { NotificacionService } from './notificacion.service';
import {
  CambioTiempoReal,
  DominioTiempoReal,
  EstadoTiempoReal,
  TiempoRealService,
} from './tiempo-real.service';

const URL_LISTADO = `${URL_API}/notificaciones/`;
const URL_UNA = (id: number): string => `${URL_API}/notificaciones/${id}`;
const URL_LEIDAS = `${URL_API}/notificaciones/leidas`;

const NO_LEIDA: Notificacion = {
  notificacion_id: 7,
  tipo: 'pedido_creado',
  titulo: 'Nuevo pedido por aprobar',
  mensaje: 'La Solicitante Ana creó el pedido #12 «Papel bond».',
  ticket_id: 12,
  leida: false,
  fecha_creacion: '2026-11-29T11:00:00',
  fecha_lectura: null,
  accion_pendiente: 'aprobar',
};

const OTRA_NO_LEIDA: Notificacion = {
  ...NO_LEIDA,
  notificacion_id: 8,
  tipo: 'pedido_retirado',
  titulo: 'Pedido retirado',
  mensaje: 'El Bodeguero Luis retiró el pedido #15 «Tóner».',
  ticket_id: 15,
  accion_pendiente: 'confirmar_entrega',
};

const LEIDA: Notificacion = {
  ...NO_LEIDA,
  notificacion_id: 9,
  tipo: 'pedido_confirmado',
  titulo: 'Entrega confirmada',
  mensaje: 'La Solicitante Ana confirmó la entrega del pedido #10 «Lápices».',
  ticket_id: 10,
  leida: true,
  fecha_lectura: '2026-11-29T11:30:00',
  accion_pendiente: null,
};

function pagina(desde: number, cantidad: number): Notificacion[] {
  const items: Notificacion[] = [];
  for (let indice = 0; indice < cantidad; indice += 1) {
    const identificador = desde + indice + 1;
    items.push({ ...NO_LEIDA, notificacion_id: identificador, ticket_id: identificador });
  }
  return items;
}

/**
 * Doble del hub de la 028. `NotificacionService` solo consume sus tres costuras
 * (`alCambio`, `alResincronizar`, `alEstado`) y nunca debe arrancarlo ni abrir
 * una conexión propia: por eso `iniciar` es un espía que se espera sin llamadas.
 */
class HubTiempoRealFalso {
  readonly iniciar = jasmine.createSpy('iniciar');
  readonly detener = jasmine.createSpy('detener');
  estadoActual: EstadoTiempoReal = 'inactivo';

  private readonly cambios = new Set<{
    dominios: Set<DominioTiempoReal>;
    callback: (cambio: CambioTiempoReal) => void;
  }>();
  private readonly resincronizaciones = new Set<() => void>();
  private readonly estados = new Set<(estado: EstadoTiempoReal) => void>();

  get suscripciones(): number {
    return (
      this.cambios.size + this.resincronizaciones.size + this.estados.size
    );
  }

  alCambio(
    dominios: readonly DominioTiempoReal[],
    callback: (cambio: CambioTiempoReal) => void,
  ): () => void {
    const suscripcion = { dominios: new Set(dominios), callback };
    this.cambios.add(suscripcion);
    return () => {
      this.cambios.delete(suscripcion);
    };
  }

  alResincronizar(callback: () => void): () => void {
    this.resincronizaciones.add(callback);
    return () => {
      this.resincronizaciones.delete(callback);
    };
  }

  alEstado(callback: (estado: EstadoTiempoReal) => void): () => void {
    this.estados.add(callback);
    callback(this.estadoActual);
    return () => {
      this.estados.delete(callback);
    };
  }

  emitirCambio(dominios: readonly DominioTiempoReal[]): void {
    const cambio: CambioTiempoReal = { dominios, motivo: 'cambio' };
    for (const suscripcion of [...this.cambios]) {
      if (cambio.dominios.some((dominio) => suscripcion.dominios.has(dominio))) {
        suscripcion.callback(cambio);
      }
    }
  }

  emitirResincronizacion(): void {
    for (const callback of [...this.resincronizaciones]) {
      callback();
    }
  }

  emitirEstado(estado: EstadoTiempoReal): void {
    this.estadoActual = estado;
    for (const callback of [...this.estados]) {
      callback(estado);
    }
  }
}

class AutenticacionFalsa {
  autenticado = true;
  readonly estaAutenticado = (): boolean => this.autenticado;
}

/**
 * Servicio root de la campana de notificaciones (Feature 016, T5; spec §10.3).
 *
 * Los specs fijan el contrato del servicio sin red real: `HttpTestingController`
 * cubre el GET/PATCH, un doble del hub de la 028 permite emitir frames y
 * estados, y `fakeAsync` controla el agrupador (250 ms/1 s) sin esperas reales.
 * El servicio no abre una conexión propia ni arranca el hub: solo consume sus
 * callbacks.
 */
describe('NotificacionService (Feature 016, T5)', () => {
  let servicio: NotificacionService;
  let httpMock: HttpTestingController;
  let hub: HubTiempoRealFalso;
  let autenticacion: AutenticacionFalsa;

  beforeEach(() => {
    autenticacion = new AutenticacionFalsa();
    hub = new HubTiempoRealFalso();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AutenticacionService, useValue: autenticacion },
        { provide: TiempoRealService, useValue: hub },
      ],
    });
    servicio = TestBed.inject(NotificacionService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  /** La única petición de listado pendiente (falla si hay 0 o más de una). */
  function peticionListado(): TestRequest {
    return httpMock.expectOne((peticion) => peticion.url === URL_LISTADO);
  }

  function sinPeticionesPendientes(): void {
    httpMock.expectNone((peticion) => peticion.url === URL_LISTADO);
  }

  it('parte inactivo, sin contador, sin lista y sin error', () => {
    expect(servicio.estado()).toBe('inactivo');
    expect(servicio.noLeidas()).toBe(0);
    expect(servicio.total()).toBe(0);
    expect(servicio.notificaciones()).toEqual([]);
    expect(servicio.cargando()).toBeFalse();
    expect(servicio.error()).toBeNull();
  });

  it('obtener() pide 20/0 y publica noLeidas, total y notificaciones', async () => {
    const carga = servicio.obtener();
    expect(servicio.cargando()).toBeTrue();

    const peticion = peticionListado();
    expect(peticion.request.method).toBe('GET');
    expect(peticion.request.params.get('limite')).toBe('20');
    expect(peticion.request.params.get('desplazamiento')).toBe('0');

    peticion.flush({
      no_leidas: 2,
      total: 25,
      notificaciones: [NO_LEIDA, OTRA_NO_LEIDA],
    });
    await carga;

    expect(servicio.noLeidas()).toBe(2);
    expect(servicio.total()).toBe(25);
    expect(servicio.notificaciones()).toEqual([NO_LEIDA, OTRA_NO_LEIDA]);
    expect(servicio.cargando()).toBeFalse();
    expect(servicio.error()).toBeNull();
  });

  it('obtener(limite, desplazamiento) respeta la paginación pedida', async () => {
    const carga = servicio.obtener(10, 40);

    const peticion = peticionListado();
    expect(peticion.request.params.get('limite')).toBe('10');
    expect(peticion.request.params.get('desplazamiento')).toBe('40');
    peticion.flush({ no_leidas: 0, total: 60, notificaciones: [] });
    await carga;

    expect(servicio.total()).toBe(60);
    expect(servicio.notificaciones()).toEqual([]);
  });

  it('iniciar() hace el GET inicial y se engancha al hub sin abrir otra conexión', fakeAsync(() => {
    const espiaEventSource = spyOn(window, 'EventSource');

    servicio.iniciar();

    const peticion = peticionListado();
    expect(peticion.request.method).toBe('GET');
    peticion.flush({ no_leidas: 1, total: 1, notificaciones: [NO_LEIDA] });
    flushMicrotasks();

    expect(servicio.noLeidas()).toBe(1);
    // Una suscripción de cambio, una de resincronización y una de estado.
    expect(hub.suscripciones).toBe(3);
    expect(hub.iniciar).not.toHaveBeenCalled();
    expect(espiaEventSource).not.toHaveBeenCalled();
  }));

  it('iniciar() es idempotente: no duplica suscripciones ni el GET inicial', fakeAsync(() => {
    servicio.iniciar();
    servicio.iniciar();

    // `expectOne` falla si el doble GET inicial dejó dos peticiones pendientes.
    peticionListado().flush({ no_leidas: 0, total: 0, notificaciones: [] });
    flushMicrotasks();

    expect(hub.suscripciones).toBe(3);
    sinPeticionesPendientes();
  }));

  it('agrupa una ráfaga de pedidos e inventario en un único GET tras 250 ms', fakeAsync(() => {
    servicio.iniciar();
    peticionListado().flush({ no_leidas: 0, total: 0, notificaciones: [] });
    flushMicrotasks();

    hub.emitirCambio(['pedidos']);
    hub.emitirCambio(['inventario']);
    hub.emitirCambio(['pedidos', 'dashboard']);

    tick(249);
    sinPeticionesPendientes();

    tick(1);
    const refresco = peticionListado();
    refresco.flush({ no_leidas: 1, total: 1, notificaciones: [NO_LEIDA] });
    flushMicrotasks();

    tick(5_000);
    sinPeticionesPendientes();
    expect(servicio.noLeidas()).toBe(1);
  }));

  it('un frame de otro dominio no refresca la campana', fakeAsync(() => {
    servicio.iniciar();
    peticionListado().flush({ no_leidas: 0, total: 0, notificaciones: [] });
    flushMicrotasks();

    hub.emitirCambio(['compras']);
    tick(1_000);

    sinPeticionesPendientes();
    expect(servicio.noLeidas()).toBe(0);
    expect(hub.suscripciones).toBe(3);
  }));

  it('alResincronizar() relee la campana con el agrupador', fakeAsync(() => {
    servicio.iniciar();
    peticionListado().flush({ no_leidas: 0, total: 0, notificaciones: [] });
    flushMicrotasks();

    hub.emitirResincronizacion();
    tick(250);

    const relectura = peticionListado();
    relectura.flush({ no_leidas: 4, total: 4, notificaciones: [NO_LEIDA] });
    flushMicrotasks();

    expect(servicio.noLeidas()).toBe(4);
  }));

  it('alEstado traslada conectando/reconectando a cargando y degradado a degradado', fakeAsync(() => {
    servicio.iniciar();
    peticionListado().flush({ no_leidas: 0, total: 0, notificaciones: [] });
    flushMicrotasks();

    hub.emitirEstado('conectando');
    expect(servicio.estado()).toBe('cargando');

    hub.emitirEstado('conectado');
    expect(servicio.estado()).toBe('conectado');

    hub.emitirEstado('degradado');
    expect(servicio.estado()).toBe('degradado');

    hub.emitirEstado('reconectando');
    expect(servicio.estado()).toBe('cargando');
  }));

  it('volver a conectado tras degradado produce una sola relectura', fakeAsync(() => {
    servicio.iniciar();
    peticionListado().flush({ no_leidas: 1, total: 1, notificaciones: [NO_LEIDA] });
    flushMicrotasks();

    hub.emitirEstado('conectado');
    hub.emitirEstado('degradado');
    expect(servicio.estado()).toBe('degradado');

    // El hub real emite el estado y la resincronización al recuperarse.
    hub.emitirEstado('conectado');
    hub.emitirResincronizacion();

    tick(250);
    const relectura = peticionListado();
    relectura.flush({ no_leidas: 0, total: 1, notificaciones: [LEIDA] });
    flushMicrotasks();

    tick(1_000);
    sinPeticionesPendientes();
    expect(servicio.estado()).toBe('conectado');
    expect(servicio.noLeidas()).toBe(0);
  }));

  it('marcarLeida() fija el badge al no_leidas del servidor, no a cero', async () => {
    const carga = servicio.obtener();
    peticionListado().flush({
      no_leidas: 3,
      total: 3,
      notificaciones: [NO_LEIDA, OTRA_NO_LEIDA, LEIDA],
    });
    await carga;
    expect(servicio.noLeidas()).toBe(3);

    const marca = servicio.marcarLeida(NO_LEIDA.notificacion_id);
    const peticion = httpMock.expectOne(URL_UNA(NO_LEIDA.notificacion_id));
    expect(peticion.request.method).toBe('PATCH');
    expect(peticion.request.body).toEqual({ leida: true });

    // Una notificación concurrente deja el contador en 2: no se fija en 0.
    peticion.flush({
      notificacion: { ...NO_LEIDA, leida: true, fecha_lectura: '2026-11-29T12:00:00' },
      no_leidas: 2,
    });
    await marca;

    expect(servicio.noLeidas()).toBe(2);
    expect(
      servicio
        .notificaciones()
        .find((notificacion) => notificacion.notificacion_id === NO_LEIDA.notificacion_id)
        ?.leida,
    ).toBeTrue();
  });

  it('marcarTodas() hace PATCH sin cuerpo y fija el badge al valor real', async () => {
    const carga = servicio.obtener();
    peticionListado().flush({
      no_leidas: 2,
      total: 3,
      notificaciones: [NO_LEIDA, OTRA_NO_LEIDA, LEIDA],
    });
    await carga;

    const marca = servicio.marcarTodas();
    const peticion = httpMock.expectOne(URL_LEIDAS);
    expect(peticion.request.method).toBe('PATCH');
    expect(peticion.request.body).toBeNull();
    peticion.flush({ actualizadas: 2, no_leidas: 1 });
    await marca;

    expect(servicio.noLeidas()).toBe(1);
    expect(servicio.notificaciones().every((notificacion) => notificacion.leida)).toBeTrue();
  });

  it('un 403 del GET deja estado oculta sin error visible y no se reabre', fakeAsync(() => {
    servicio.iniciar();
    peticionListado().flush(
      { detail: 'La capacidad tickets está apagada.' },
      { status: 403, statusText: 'Forbidden' },
    );
    flushMicrotasks();

    expect(servicio.estado()).toBe('oculta');
    expect(servicio.error()).toBeNull();
    expect(servicio.cargando()).toBeFalse();

    hub.emitirEstado('degradado');
    hub.emitirEstado('conectado');
    hub.emitirEstado('inactivo');
    expect(servicio.estado()).toBe('oculta');

    hub.emitirCambio(['pedidos']);
    tick(1_000);
    sinPeticionesPendientes();
    expect(servicio.estado()).toBe('oculta');
  }));

  it('sin sesión no pide nada y deja estado oculta', fakeAsync(() => {
    autenticacion.autenticado = false;

    servicio.iniciar();
    tick(1_000);

    sinPeticionesPendientes();
    expect(servicio.estado()).toBe('oculta');
    expect(hub.suscripciones).toBe(0);
  }));

  it('cargarMas() usa el desplazamiento actual y acumula la página', async () => {
    const carga = servicio.obtener();
    peticionListado().flush({
      no_leidas: 20,
      total: 25,
      notificaciones: pagina(0, 20),
    });
    await carga;
    expect(servicio.notificaciones().length).toBe(20);

    const mas = servicio.cargarMas();
    const peticion = peticionListado();
    expect(peticion.request.params.get('limite')).toBe('20');
    expect(peticion.request.params.get('desplazamiento')).toBe('20');
    peticion.flush({ no_leidas: 20, total: 25, notificaciones: pagina(20, 5) });
    await mas;

    expect(servicio.notificaciones().length).toBe(25);
    expect(servicio.notificaciones()[24].notificacion_id).toBe(25);
    expect(servicio.total()).toBe(25);
  });

  it('un error de red deja error y permite reintentar', async () => {
    const fallida = servicio.obtener();
    peticionListado().error(new ProgressEvent('error'));
    await fallida;

    expect(servicio.error()).not.toBeNull();
    expect(servicio.estado()).not.toBe('oculta');
    expect(servicio.cargando()).toBeFalse();

    const reintento = servicio.obtener();
    expect(servicio.error()).toBeNull();
    peticionListado().flush({ no_leidas: 1, total: 1, notificaciones: [NO_LEIDA] });
    await reintento;

    expect(servicio.error()).toBeNull();
    expect(servicio.noLeidas()).toBe(1);
  });

  it('detener() cancela el agrupador y las suscripciones sin dejar timers', fakeAsync(() => {
    servicio.iniciar();
    peticionListado().flush({ no_leidas: 0, total: 0, notificaciones: [] });
    flushMicrotasks();
    expect(hub.suscripciones).toBe(3);

    hub.emitirCambio(['pedidos']);
    servicio.detener();

    tick(5_000);
    sinPeticionesPendientes();
    expect(hub.suscripciones).toBe(0);
    expect(servicio.estado()).toBe('inactivo');

    // Sin suscripciones, un frame o un estado nuevo ya no toca la campana.
    hub.emitirEstado('conectado');
    hub.emitirCambio(['inventario']);
    tick(1_000);

    sinPeticionesPendientes();
    expect(servicio.estado()).toBe('inactivo');
  }));

  /**
   * Feature 016, T12/AC-17: los cinco estados del contrato tienen un recorrido
   * observable. `oculta` es terminal y no se reabre con estados del hub.
   */
  it('expone los cinco estados: inactivo, cargando, conectado, degradado y oculta', fakeAsync(() => {
    expect(servicio.estado()).toBe('inactivo');

    hub.estadoActual = 'conectando';
    servicio.iniciar();
    peticionListado().flush({ no_leidas: 0, total: 0, notificaciones: [] });
    flushMicrotasks();
    expect(servicio.estado()).toBe('cargando');

    hub.emitirEstado('conectado');
    expect(servicio.estado()).toBe('conectado');

    hub.emitirEstado('degradado');
    expect(servicio.estado()).toBe('degradado');

    // Recuperación: vuelve a conectado y agenda una relectura con el agrupador.
    hub.emitirEstado('conectado');
    expect(servicio.estado()).toBe('conectado');
    tick(250);
    peticionListado().flush(
      { detail: 'La capacidad tickets está apagada.' },
      { status: 403, statusText: 'Forbidden' },
    );
    flushMicrotasks();

    expect(servicio.estado()).toBe('oculta');
    expect(servicio.error()).toBeNull();
  }));

  /**
   * Feature 016, T12/AC-16: dos pestañas comparten al servidor como única
   * fuente del contador. La que marca fija su badge al `no_leidas` devuelto; la
   * otra conserva su valor hasta la próxima resincronización (foco/`listo`),
   * donde relee y converge. No hay evento de lectura entre pestañas.
   */
  it('dos pestañas: la que marca usa el servidor y la otra se reconcilia al resincronizar', fakeAsync(() => {
    const otraPestana = TestBed.runInInjectionContext(
      () => new NotificacionService(),
    );

    try {
      servicio.iniciar();
      otraPestana.iniciar();

      const iniciales = httpMock.match(
        (peticion) => peticion.url === URL_LISTADO,
      );
      expect(iniciales.length).toBe(2);
      for (const peticion of iniciales) {
        peticion.flush({
          no_leidas: 2,
          total: 2,
          notificaciones: [NO_LEIDA, OTRA_NO_LEIDA],
        });
      }
      flushMicrotasks();

      expect(servicio.noLeidas()).toBe(2);
      expect(otraPestana.noLeidas()).toBe(2);

      void servicio.marcarLeida(NO_LEIDA.notificacion_id);
      httpMock.expectOne(URL_UNA(NO_LEIDA.notificacion_id)).flush({
        notificacion: {
          ...NO_LEIDA,
          leida: true,
          fecha_lectura: '2026-11-29T12:00:00',
        },
        no_leidas: 1,
      });
      flushMicrotasks();

      // La pestaña que marca obedece al servidor; la otra aún no resincronizó.
      expect(servicio.noLeidas()).toBe(1);
      expect(otraPestana.noLeidas()).toBe(2);

      hub.emitirResincronizacion();
      tick(250);

      const relecturas = httpMock.match(
        (peticion) => peticion.url === URL_LISTADO,
      );
      expect(relecturas.length).toBe(2);
      for (const peticion of relecturas) {
        peticion.flush({
          no_leidas: 1,
          total: 2,
          notificaciones: [
            { ...NO_LEIDA, leida: true, fecha_lectura: '2026-11-29T12:00:00' },
            OTRA_NO_LEIDA,
          ],
        });
      }
      flushMicrotasks();

      expect(otraPestana.noLeidas()).toBe(1);
      expect(servicio.noLeidas()).toBe(1);
    } finally {
      otraPestana.detener();
    }
  }));

  it('marcar dos veces no duplica la lista ni altera el contador del servidor', async () => {
    const carga = servicio.obtener();
    peticionListado().flush({
      no_leidas: 2,
      total: 2,
      notificaciones: [NO_LEIDA, OTRA_NO_LEIDA],
    });
    await carga;

    for (let intento = 0; intento < 2; intento += 1) {
      const marca = servicio.marcarLeida(NO_LEIDA.notificacion_id);
      httpMock.expectOne(URL_UNA(NO_LEIDA.notificacion_id)).flush({
        notificacion: {
          ...NO_LEIDA,
          leida: true,
          fecha_lectura: '2026-11-29T12:00:00',
        },
        no_leidas: 1,
      });
      await marca;
    }

    expect(servicio.notificaciones().length).toBe(2);
    expect(servicio.noLeidas()).toBe(1);
  });

  it('«marcar todas» dos veces es idempotente y el badge nunca baja de 0', async () => {
    const carga = servicio.obtener();
    peticionListado().flush({
      no_leidas: 2,
      total: 2,
      notificaciones: [NO_LEIDA, OTRA_NO_LEIDA],
    });
    await carga;

    const primera = servicio.marcarTodas();
    httpMock.expectOne(URL_LEIDAS).flush({ actualizadas: 2, no_leidas: 0 });
    await primera;
    expect(servicio.noLeidas()).toBe(0);

    const segunda = servicio.marcarTodas();
    httpMock.expectOne(URL_LEIDAS).flush({ actualizadas: 0, no_leidas: 0 });
    await segunda;

    expect(servicio.noLeidas()).toBe(0);
    expect(servicio.notificaciones().length).toBe(2);
    expect(
      servicio.notificaciones().every((notificacion) => notificacion.leida),
    ).toBeTrue();
  });

  /**
   * Feature 016, T12/AC-14: inspección de red. La campana no abre una conexión
   * propia (ni `EventSource` ni `fetch`) y no arranca el hub: solo se engancha a
   * sus callbacks, así que la única conexión SSE sigue siendo la de la 028.
   */
  it('no abre una segunda conexión: ni EventSource ni fetch propio, y no arranca el hub', fakeAsync(() => {
    const espiaEventSource = spyOn(window, 'EventSource');
    const espiaFetch = spyOn(window, 'fetch');

    servicio.iniciar();
    peticionListado().flush({ no_leidas: 0, total: 0, notificaciones: [] });
    flushMicrotasks();

    expect(espiaEventSource).not.toHaveBeenCalled();
    expect(espiaFetch).not.toHaveBeenCalled();
    expect(hub.iniciar).not.toHaveBeenCalled();
    expect(hub.suscripciones).toBe(3);
  }));
});
