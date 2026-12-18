import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  TestRequest,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed, fakeAsync, flushMicrotasks, tick } from '@angular/core/testing';

import { URL_API } from '../../shared/config/url-api';
import { AccionesPendientesService } from './acciones-pendientes.service';
import { AutenticacionService } from './auth.service';
import {
  CambioTiempoReal,
  DominioTiempoReal,
  TiempoRealService,
} from './tiempo-real.service';

const URL_ACCIONES = `${URL_API}/tickets/acciones-pendientes`;

/**
 * Doble del hub de la 028. El contador de acciones solo consume `alCambio` y
 * `alResincronizar`: no debe arrancar el hub, ni usar `alEstado`, ni abrir una
 * conexión propia (`EventSource`/`fetch`). Por eso `iniciar` es un espía que se
 * espera sin llamadas.
 */
class HubTiempoRealFalso {
  readonly iniciar = jasmine.createSpy('iniciar');
  readonly detener = jasmine.createSpy('detener');

  private readonly cambios = new Set<{
    dominios: Set<DominioTiempoReal>;
    callback: (cambio: CambioTiempoReal) => void;
  }>();
  private readonly resincronizaciones = new Set<() => void>();

  get suscripciones(): number {
    return this.cambios.size + this.resincronizaciones.size;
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
}

class AutenticacionFalsa {
  autenticado = true;
  readonly estaAutenticado = (): boolean => this.autenticado;
}

/**
 * Contador de acciones pendientes de «Pedidos» (Feature 016, AC-27; spec
 * §8.5/§10.4).
 *
 * Los specs fijan el contrato sin red real: `HttpTestingController` cubre el
 * `GET /tickets/acciones-pendientes`, un doble del hub de la 028 permite emitir
 * frames y resincronizaciones, y `fakeAsync` controla el agrupador (250 ms/1 s).
 * El servicio cuenta **tickets**, no notificaciones: no lee `no_leidas` ni la
 * campana, y nunca abre una segunda conexión.
 */
describe('AccionesPendientesService (Feature 016, AC-27)', () => {
  let servicio: AccionesPendientesService;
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
    servicio = TestBed.inject(AccionesPendientesService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  /** La única petición del contador pendiente (falla si hay 0 o más de una). */
  function peticionAcciones(): TestRequest {
    return httpMock.expectOne((peticion) => peticion.url === URL_ACCIONES);
  }

  function sinPeticiones(): void {
    httpMock.expectNone((peticion) => peticion.url === URL_ACCIONES);
  }

  it('parte sin total, sin carga, sin error y con el badge habilitado', () => {
    expect(servicio.total()).toBe(0);
    expect(servicio.cargando()).toBeFalse();
    expect(servicio.error()).toBeNull();
    expect(servicio.oculto()).toBeFalse();
  });

  it('obtener() hace GET sin query ni cuerpo y publica el total del servidor', async () => {
    const carga = servicio.obtener();
    expect(servicio.cargando()).toBeTrue();

    const peticion = peticionAcciones();
    expect(peticion.request.method).toBe('GET');
    expect(peticion.request.params.keys().length).toBe(0);
    expect(peticion.request.body).toBeNull();

    peticion.flush({ total: 7 });
    await carga;

    expect(servicio.total()).toBe(7);
    expect(servicio.cargando()).toBeFalse();
    expect(servicio.error()).toBeNull();
    expect(servicio.oculto()).toBeFalse();
  });

  it('el total es siempre el valor del servidor, incluido volver a 0', async () => {
    const primera = servicio.obtener();
    peticionAcciones().flush({ total: 5 });
    await primera;
    expect(servicio.total()).toBe(5);

    const segunda = servicio.obtener();
    peticionAcciones().flush({ total: 0 });
    await segunda;
    expect(servicio.total()).toBe(0);
  });

  it('iniciar() hace el GET inicial y se engancha al hub sin abrir otra conexión', fakeAsync(() => {
    const espiaEventSource = spyOn(window, 'EventSource');
    const espiaFetch = spyOn(window, 'fetch');

    servicio.iniciar();

    const peticion = peticionAcciones();
    expect(peticion.request.method).toBe('GET');
    peticion.flush({ total: 3 });
    flushMicrotasks();

    expect(servicio.total()).toBe(3);
    // Una suscripción de cambio y una de resincronización; sin `alEstado`.
    expect(hub.suscripciones).toBe(2);
    expect(hub.iniciar).not.toHaveBeenCalled();
    expect(espiaEventSource).not.toHaveBeenCalled();
    expect(espiaFetch).not.toHaveBeenCalled();
  }));

  it('iniciar() es idempotente: no duplica suscripciones ni el GET inicial', fakeAsync(() => {
    servicio.iniciar();
    servicio.iniciar();

    peticionAcciones().flush({ total: 1 });
    flushMicrotasks();

    expect(hub.suscripciones).toBe(2);
    expect(servicio.total()).toBe(1);
    sinPeticiones();
  }));

  it('agrupa una ráfaga de pedidos e inventario en un único GET tras 250 ms', fakeAsync(() => {
    servicio.iniciar();
    peticionAcciones().flush({ total: 0 });
    flushMicrotasks();

    hub.emitirCambio(['pedidos']);
    hub.emitirCambio(['inventario']);
    hub.emitirCambio(['pedidos', 'dashboard']);

    tick(249);
    sinPeticiones();

    tick(1);
    const refresco = peticionAcciones();
    refresco.flush({ total: 2 });
    flushMicrotasks();

    tick(5_000);
    sinPeticiones();
    expect(servicio.total()).toBe(2);
  }));

  it('un frame de otro dominio no refresca el contador', fakeAsync(() => {
    servicio.iniciar();
    peticionAcciones().flush({ total: 1 });
    flushMicrotasks();

    hub.emitirCambio(['compras']);
    tick(1_000);

    sinPeticiones();
    expect(servicio.total()).toBe(1);
    expect(hub.suscripciones).toBe(2);
  }));

  it('respeta el tope de 1 s aunque la ráfaga no deje 250 ms de silencio', fakeAsync(() => {
    servicio.iniciar();
    peticionAcciones().flush({ total: 0 });
    flushMicrotasks();

    for (let indice = 0; indice < 5; indice += 1) {
      hub.emitirCambio(['pedidos']);
      tick(200);
    }

    const refresco = peticionAcciones();
    refresco.flush({ total: 4 });
    flushMicrotasks();
    expect(servicio.total()).toBe(4);

    tick(5_000);
    sinPeticiones();
  }));

  it('alResincronizar() relee el contador con el agrupador', fakeAsync(() => {
    servicio.iniciar();
    peticionAcciones().flush({ total: 0 });
    flushMicrotasks();

    hub.emitirResincronizacion();
    tick(250);

    const relectura = peticionAcciones();
    relectura.flush({ total: 6 });
    flushMicrotasks();

    expect(servicio.total()).toBe(6);
  }));

  it('un 403 de tickets oculta el badge sin error visible y no vuelve a pedir', fakeAsync(() => {
    servicio.iniciar();
    peticionAcciones().flush(
      { detail: 'La capacidad tickets está apagada.' },
      { status: 403, statusText: 'Forbidden' },
    );
    flushMicrotasks();

    expect(servicio.oculto()).toBeTrue();
    expect(servicio.total()).toBe(0);
    expect(servicio.error()).toBeNull();
    expect(servicio.cargando()).toBeFalse();

    // Ni un frame ni un obtener() manual vuelven a consultar.
    hub.emitirCambio(['pedidos']);
    tick(1_000);
    void servicio.obtener();
    flushMicrotasks();
    sinPeticiones();
    expect(servicio.error()).toBeNull();
  }));

  it('un 401 sin sesión también oculta el badge sin error', fakeAsync(() => {
    servicio.iniciar();
    peticionAcciones().flush(
      { detail: 'No autenticado.' },
      { status: 401, statusText: 'Unauthorized' },
    );
    flushMicrotasks();

    expect(servicio.oculto()).toBeTrue();
    expect(servicio.error()).toBeNull();
  }));

  it('un error de red deja error visible y permite reintentar', async () => {
    const fallida = servicio.obtener();
    peticionAcciones().error(new ProgressEvent('error'));
    await fallida;

    expect(servicio.error()).not.toBeNull();
    expect(servicio.oculto()).toBeFalse();
    expect(servicio.cargando()).toBeFalse();

    const reintento = servicio.obtener();
    expect(servicio.error()).toBeNull();
    peticionAcciones().flush({ total: 2 });
    await reintento;

    expect(servicio.error()).toBeNull();
    expect(servicio.total()).toBe(2);
  });

  it('detener() cancela el agrupador y las suscripciones sin dejar timers', fakeAsync(() => {
    servicio.iniciar();
    peticionAcciones().flush({ total: 3 });
    flushMicrotasks();
    expect(hub.suscripciones).toBe(2);

    hub.emitirCambio(['pedidos']);
    servicio.detener();

    tick(5_000);
    sinPeticiones();
    expect(hub.suscripciones).toBe(0);
    expect(servicio.cargando()).toBeFalse();
    expect(servicio.total()).toBe(0);

    // Sin suscripciones, un frame nuevo ya no toca el contador.
    hub.emitirCambio(['inventario']);
    hub.emitirResincronizacion();
    tick(1_000);
    sinPeticiones();
  }));

  it('detener() rehabilita el badge tras un 403 para la siguiente sesión', fakeAsync(() => {
    servicio.iniciar();
    peticionAcciones().flush(
      { detail: 'La capacidad tickets está apagada.' },
      { status: 403, statusText: 'Forbidden' },
    );
    flushMicrotasks();
    expect(servicio.oculto()).toBeTrue();

    servicio.detener();
    expect(servicio.oculto()).toBeFalse();

    servicio.iniciar();
    peticionAcciones().flush({ total: 1 });
    flushMicrotasks();
    expect(servicio.total()).toBe(1);
  }));

  it('sin sesión no pide nada y deja el badge oculto', fakeAsync(() => {
    autenticacion.autenticado = false;

    servicio.iniciar();
    tick(1_000);

    sinPeticiones();
    expect(servicio.oculto()).toBeTrue();
    expect(servicio.total()).toBe(0);
    expect(hub.suscripciones).toBe(0);
    expect(hub.iniciar).not.toHaveBeenCalled();
  }));

  it('no hace polling: tras el GET inicial no hay peticiones sin frames', fakeAsync(() => {
    servicio.iniciar();
    peticionAcciones().flush({ total: 4 });
    flushMicrotasks();

    tick(60_000);

    sinPeticiones();
    expect(servicio.total()).toBe(4);
  }));
});
