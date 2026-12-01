import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  TestRequest,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { ComponentFixture, TestBed, fakeAsync, flushMicrotasks, tick } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';

import { AutenticacionService } from '../../../core/services/auth.service';
import { NotificacionService } from '../../../core/services/notificacion.service';
import {
  CambioTiempoReal,
  DominioTiempoReal,
  EstadoTiempoReal,
  TiempoRealService,
} from '../../../core/services/tiempo-real.service';
import { URL_API } from '../../config/url-api';
import { Notificacion } from '../../interfaces';
import { CampanaNotificacionesComponent } from './campana-notificaciones.component';

const URL_LISTADO = `${URL_API}/notificaciones/`;
const URL_UNA = (id: number): string => `${URL_API}/notificaciones/${id}`;
const URL_LEIDAS = `${URL_API}/notificaciones/leidas`;

function haceMinutos(minutos: number): string {
  return new Date(Date.now() - minutos * 60_000).toISOString();
}

const NO_LEIDA: Notificacion = {
  notificacion_id: 7,
  tipo: 'pedido_creado',
  titulo: 'Nuevo pedido por aprobar',
  mensaje: 'La Solicitante Ana creó el pedido #12 «Papel bond».',
  ticket_id: 12,
  leida: false,
  fecha_creacion: haceMinutos(5),
  fecha_lectura: null,
  accion_pendiente: 'aprobar',
};

const LEIDA: Notificacion = {
  notificacion_id: 9,
  tipo: 'pedido_confirmado',
  titulo: 'Entrega confirmada',
  mensaje: 'La Solicitante Ana confirmó la entrega del pedido #10 «Lápices».',
  ticket_id: 10,
  leida: true,
  fecha_creacion: haceMinutos(35),
  fecha_lectura: haceMinutos(30),
  accion_pendiente: null,
};

const PAGINA = {
  no_leidas: 2,
  total: 4,
  notificaciones: [NO_LEIDA, LEIDA],
};

const VACIA = { no_leidas: 0, total: 0, notificaciones: [] };

/**
 * Doble del hub de la 028. La campana consume el servicio de notificaciones, que
 * a su vez solo usa `alCambio`/`alResincronizar`/`alEstado`: nunca debe abrir una
 * conexión propia ni arrancar el hub (`iniciar` queda como espía).
 */
class HubTiempoRealFalso {
  readonly iniciar = jasmine.createSpy('iniciar');
  readonly detener = jasmine.createSpy('detener');
  estadoActual: EstadoTiempoReal = 'inactivo';

  private readonly estados = new Set<(estado: EstadoTiempoReal) => void>();

  alCambio(
    _dominios: readonly DominioTiempoReal[],
    _callback: (cambio: CambioTiempoReal) => void,
  ): () => void {
    return () => undefined;
  }

  alResincronizar(_callback: () => void): () => void {
    return () => undefined;
  }

  alEstado(callback: (estado: EstadoTiempoReal) => void): () => void {
    this.estados.add(callback);
    callback(this.estadoActual);
    return () => {
      this.estados.delete(callback);
    };
  }

  emitirEstado(estado: EstadoTiempoReal): void {
    this.estadoActual = estado;
    for (const callback of [...this.estados]) {
      callback(estado);
    }
  }
}

describe('CampanaNotificacionesComponent (016, T6)', () => {
  let fixture: ComponentFixture<CampanaNotificacionesComponent> | null = null;
  let componente: CampanaNotificacionesComponent;
  let compilado: HTMLElement;
  let httpMock: HttpTestingController;
  let servicio: NotificacionService;
  let hub: HubTiempoRealFalso;

  beforeEach(async () => {
    hub = new HubTiempoRealFalso();

    await TestBed.configureTestingModule({
      imports: [CampanaNotificacionesComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        { provide: AutenticacionService, useValue: { estaAutenticado: () => true } },
        { provide: TiempoRealService, useValue: hub },
      ],
    }).compileComponents();

    httpMock = TestBed.inject(HttpTestingController);
    servicio = TestBed.inject(NotificacionService);
  });

  afterEach(() => {
    fixture?.destroy();
    fixture = null;
    // La campana de producción arranca el servicio desde el shell; en la prueba
    // se detiene aquí para no dejar temporizadores del agrupador.
    servicio.detener();
    httpMock.verify({ ignoreCancelled: true });
  });

  function esperarListado(desplazamiento = '0'): TestRequest {
    return httpMock.expectOne(
      (peticion) =>
        peticion.url === URL_LISTADO &&
        peticion.method === 'GET' &&
        peticion.params.get('limite') === '20' &&
        peticion.params.get('desplazamiento') === desplazamiento,
    );
  }

  /** Monta el componente con la página inicial ya resuelta por el servidor. */
  async function montar(
    pagina: {
      no_leidas: number;
      total: number;
      notificaciones: Notificacion[];
    } = PAGINA,
  ): Promise<void> {
    servicio.iniciar();
    esperarListado().flush(pagina);
    await Promise.resolve();
    await Promise.resolve();

    fixture = TestBed.createComponent(CampanaNotificacionesComponent);
    fixture.detectChanges();
    componente = fixture.componentInstance;
    compilado = fixture.nativeElement as HTMLElement;
  }

  /** Variante síncrona para los casos dentro de `fakeAsync` (estados/timers). */
  function montarSincrono(
    pagina: {
      no_leidas: number;
      total: number;
      notificaciones: Notificacion[];
    } = PAGINA,
  ): void {
    servicio.iniciar();
    esperarListado().flush(pagina);
    flushMicrotasks();

    fixture = TestBed.createComponent(CampanaNotificacionesComponent);
    fixture.detectChanges();
    componente = fixture.componentInstance;
    compilado = fixture.nativeElement as HTMLElement;
  }

  function botonCampana(): HTMLButtonElement {
    const boton = compilado.querySelector<HTMLButtonElement>(
      '[aria-label^="Notificaciones"]',
    );
    if (boton === null) {
      throw new Error('No se encontró el botón de la campana');
    }
    return boton;
  }

  function dialogo(): HTMLDialogElement {
    const nativo = compilado.querySelector('dialog');
    if (nativo === null) {
      throw new Error('No se encontró el panel de la campana');
    }
    return nativo;
  }

  function abrirPanel(): void {
    botonCampana().click();
    fixture!.detectChanges();
  }

  function items(): HTMLButtonElement[] {
    return Array.from(compilado.querySelectorAll<HTMLButtonElement>('ul li button'));
  }

  describe('campana y badge', () => {
    it('presenta el contador del servidor y anuncia el cambio con aria-live', async () => {
      await montar();

      const badge = compilado.querySelector('[data-badge-no-leidas]');
      expect(badge?.textContent?.trim()).toBe('2');
      expect(botonCampana().getAttribute('aria-label')).toContain('2');
      expect(botonCampana().getAttribute('aria-expanded')).toBe('false');
      expect(botonCampana().getAttribute('aria-controls')).toBe('panel-notificaciones');
      expect(
        botonCampana().querySelector('app-icono[data-icono="campana"]'),
      ).not.toBeNull();

      const region = compilado.querySelector('[aria-live="polite"]');
      expect(region).not.toBeNull();
      expect(region?.textContent).toContain('2');
    });

    it('oculta el badge cuando el contador es 0', async () => {
      await montar(VACIA);

      expect(compilado.querySelector('[data-badge-no-leidas]')).toBeNull();
      expect(botonCampana().getAttribute('aria-label')).toContain('0');
    });

    it('muestra 99+ desde 100 sin perder el número en el nombre accesible', async () => {
      await montar({ no_leidas: 104, total: 0, notificaciones: [] });

      const badge = compilado.querySelector('[data-badge-no-leidas]');
      expect(badge?.textContent?.trim()).toBe('99+');
      expect(badge?.getAttribute('aria-hidden')).toBe('true');
      expect(botonCampana().getAttribute('aria-label')).toContain('104');
    });

    it('no arranca el hub de la 028: usa el servicio de notificaciones', async () => {
      await montar();

      expect(hub.iniciar).not.toHaveBeenCalled();
    });
  });

  describe('panel <dialog>', () => {
    it('abre con showModal (top layer), foco en el primer ítem y aria-expanded', async () => {
      const espiado = spyOn(HTMLDialogElement.prototype, 'showModal').and.callThrough();
      await montar();

      abrirPanel();

      expect(espiado).toHaveBeenCalled();
      expect(dialogo().open).toBeTrue();
      expect(botonCampana().getAttribute('aria-expanded')).toBe('true');
      expect(dialogo().getAttribute('aria-labelledby')).toBe(
        'panel-notificaciones-titulo',
      );
      expect(document.activeElement).toBe(
        dialogo().querySelector('[data-primer-item]'),
      );
    });

    it('cierra con Esc, previene el cierre nativo y devuelve el foco a la campana', async () => {
      await montar();
      abrirPanel();

      const evento = new Event('cancel', { cancelable: true });
      dialogo().dispatchEvent(evento);
      fixture!.detectChanges();

      expect(evento.defaultPrevented).toBeTrue();
      expect(dialogo().open).toBeFalse();
      expect(document.activeElement).toBe(botonCampana());
    });

    it('cierra al hacer clic fuera del panel y devuelve el foco', async () => {
      await montar();
      abrirPanel();

      dialogo().dispatchEvent(new MouseEvent('click', { bubbles: false }));
      fixture!.detectChanges();

      expect(dialogo().open).toBeFalse();
      expect(document.activeElement).toBe(botonCampana());
    });

    it('no cierra cuando el clic ocurre dentro del contenido', async () => {
      await montar();
      abrirPanel();

      const titulo = dialogo().querySelector('h2');
      titulo?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      fixture!.detectChanges();

      expect(dialogo().open).toBeTrue();
    });

    it('cierra con el botón de cerrar y devuelve el foco a la campana', async () => {
      await montar();
      abrirPanel();

      const cerrar = dialogo().querySelector('[data-cerrar]') as HTMLButtonElement;
      expect(cerrar.querySelector('app-icono[data-icono="cerrar"]')).not.toBeNull();
      expect(cerrar.textContent?.trim()).toBe('');
      expect(cerrar.classList.contains('inline-flex')).toBeTrue();
      expect(cerrar.classList.contains('items-center')).toBeTrue();
      expect(cerrar.classList.contains('justify-center')).toBeTrue();

      cerrar.click();
      fixture!.detectChanges();

      expect(dialogo().open).toBeFalse();
      expect(botonCampana().getAttribute('aria-expanded')).toBe('false');
      expect(document.activeElement).toBe(botonCampana());
    });
  });

  describe('lista', () => {
    it('pinta icono, título, mensaje, fecha relativa y acción pendiente', async () => {
      await montar();
      abrirPanel();

      const lista = items();
      expect(lista.length).toBe(2);

      const noLeida = lista[0];
      expect(noLeida.textContent).toContain('Nuevo pedido por aprobar');
      expect(noLeida.textContent).toContain('La Solicitante Ana creó el pedido #12');
      expect(noLeida.textContent).toContain('hace 5 min');
      expect(noLeida.querySelector('app-icono[data-icono="nuevo"]')).not.toBeNull();
      expect(noLeida.textContent).toContain('Pendiente de tu aprobación');

      const leida = lista[1];
      expect(leida.textContent).toContain('Entrega confirmada');
      expect(leida.querySelector('app-icono[data-icono="confirmado"]')).not.toBeNull();
      expect(leida.textContent).not.toContain('Pendiente de tu aprobación');
    });

    it('destaca las no leídas con punto, peso y aria-label «no leída»', async () => {
      await montar();
      abrirPanel();

      const [noLeida, leida] = items();

      expect(noLeida.getAttribute('aria-label')).toContain('no leída');
      expect(
        noLeida.querySelector('.font-semibold'),
      ).not.toBeNull();
      expect(noLeida.querySelector('[class*="bg-[#1a5296]"]')).not.toBeNull();

      expect(leida.getAttribute('aria-label')).not.toContain('no leída');
      expect(leida.querySelector('.font-semibold')).toBeNull();
      expect(leida.querySelector('[class*="bg-[#1a5296]"]')).toBeNull();
    });

    it('muestra el estado vacío', async () => {
      await montar(VACIA);
      abrirPanel();

      expect(compilado.textContent).toContain('No tienes notificaciones');
      expect(items().length).toBe(0);
    });

    it('muestra el estado de carga con aria-busy', async () => {
      await montar(VACIA);

      void servicio.obtener();
      fixture!.detectChanges();

      expect(compilado.querySelector('[aria-busy="true"]')).not.toBeNull();
      expect(compilado.textContent).toContain('Cargando notificaciones');

      esperarListado().flush(VACIA);
      await Promise.resolve();
      await Promise.resolve();
    });

    it('muestra el error con role=alert y permite reintentar', async () => {
      await montar();

      void servicio.obtener();
      esperarListado().flush('Falla', { status: 500, statusText: 'Server Error' });
      await Promise.resolve();
      await Promise.resolve();
      fixture!.detectChanges();

      const alerta = compilado.querySelector('[role="alert"]');
      expect(alerta).not.toBeNull();
      expect(componente.error()).toBeTruthy();

      (alerta?.querySelector('button') as HTMLButtonElement).click();
      esperarListado().flush(PAGINA);
      await Promise.resolve();
      await Promise.resolve();
      fixture!.detectChanges();

      expect(componente.error()).toBeNull();
      expect(compilado.querySelector('[role="alert"]')).toBeNull();
    });

    it('avisa que las actualizaciones están en pausa si el hub está degradado', async () => {
      await montar();

      hub.emitirEstado('degradado');
      fixture!.detectChanges();

      expect(compilado.textContent).toContain('Actualizaciones en pausa');
    });

    it('usa el ancho disponible, un máximo y scroll interno en móvil', async () => {
      await montar();

      expect(dialogo().className).toContain('max-w-md');
      expect(dialogo().className).toContain('w-[calc(100vw-2rem)]');
      expect(dialogo().className).toContain('max-h-');

      const zona = componente.zonaLista().nativeElement;
      expect(zona.classList.contains('overflow-y-auto')).toBeTrue();
      expect(zona.classList.contains('min-h-0')).toBeTrue();
    });
  });

  describe('acciones', () => {
    it('al hacer clic en una no leída la marca, cierra y navega al pedido', async () => {
      const router = TestBed.inject(Router);
      spyOn(router, 'navigate').and.resolveTo(true);
      await montar();
      abrirPanel();

      items()[0].click();
      const peticion = httpMock.expectOne(URL_UNA(NO_LEIDA.notificacion_id));
      expect(peticion.request.method).toBe('PATCH');
      expect(peticion.request.body).toEqual({ leida: true });
      peticion.flush({
        notificacion: { ...NO_LEIDA, leida: true, fecha_lectura: haceMinutos(0) },
        no_leidas: 1,
      });
      await Promise.resolve();
      await Promise.resolve();
      fixture!.detectChanges();

      expect(router.navigate).toHaveBeenCalledWith(['/tickets', NO_LEIDA.ticket_id]);
      expect(dialogo().open).toBeFalse();
      expect(componente.noLeidas()).toBe(1);
    });

    it('una leída no repite el PATCH y navega igual', async () => {
      const router = TestBed.inject(Router);
      spyOn(router, 'navigate').and.resolveTo(true);
      await montar();
      abrirPanel();

      items()[1].click();
      httpMock.expectNone(URL_UNA(LEIDA.notificacion_id));
      await Promise.resolve();
      fixture!.detectChanges();

      expect(router.navigate).toHaveBeenCalledWith(['/tickets', LEIDA.ticket_id]);
      expect(dialogo().open).toBeFalse();
    });

    it('si el PATCH falla no baja el contador, muestra el error y no bloquea la navegación', async () => {
      const router = TestBed.inject(Router);
      spyOn(router, 'navigate').and.resolveTo(true);
      await montar();
      abrirPanel();

      items()[0].click();
      httpMock
        .expectOne(URL_UNA(NO_LEIDA.notificacion_id))
        .flush('Falla', { status: 500, statusText: 'Server Error' });
      await Promise.resolve();
      await Promise.resolve();
      fixture!.detectChanges();

      expect(componente.noLeidas()).toBe(2);
      expect(componente.error()).toBeTruthy();
      expect(router.navigate).toHaveBeenCalledWith(['/tickets', NO_LEIDA.ticket_id]);
      expect(dialogo().open).toBeFalse();
    });

    it('deshabilita «Marcar todas» cuando no hay no leídas', async () => {
      await montar(VACIA);
      abrirPanel();

      const boton = compilado.querySelector<HTMLButtonElement>('[data-marcar-todas]');
      expect(boton?.disabled).toBeTrue();
    });

    it('«Marcar todas» fija el badge al contador real del servidor, no a 0', async () => {
      await montar();
      abrirPanel();

      const boton = compilado.querySelector<HTMLButtonElement>('[data-marcar-todas]');
      expect(boton?.disabled).toBeFalse();
      (boton as HTMLButtonElement).click();

      const peticion = httpMock.expectOne(URL_LEIDAS);
      expect(peticion.request.method).toBe('PATCH');
      expect(peticion.request.body).toBeNull();
      peticion.flush({ actualizadas: 2, no_leidas: 3 });
      await Promise.resolve();
      await Promise.resolve();
      fixture!.detectChanges();

      expect(componente.noLeidas()).toBe(3);
      expect(
        compilado.querySelector('[data-badge-no-leidas]')?.textContent?.trim(),
      ).toBe('3');
    });

    it('«Cargar más» pide la página siguiente y acumula sin perder el scroll', async () => {
      await montar();

      abrirPanel();
      const zona = componente.zonaLista().nativeElement;
      Object.defineProperty(zona, 'scrollTop', { configurable: true, writable: true, value: 48 });
      const boton = compilado.querySelector<HTMLButtonElement>('[data-cargar-mas]');
      expect(boton).not.toBeNull();
      (boton as HTMLButtonElement).click();

      esperarListado('2').flush({
        no_leidas: 2,
        total: 4,
        notificaciones: [
          { ...LEIDA, notificacion_id: 11, ticket_id: 11 },
          { ...LEIDA, notificacion_id: 13, ticket_id: 13 },
        ],
      });
      await Promise.resolve();
      await Promise.resolve();
      fixture!.detectChanges();

      expect(items().length).toBe(4);
      expect(componente.zonaLista().nativeElement.scrollTop).toBe(48);
    });
  });

  /**
   * Feature 016, T12/AC-16: el panel separa «Todas» y «No leídas» con roles
   * ARIA de tablist/tab/tabpanel. Los conteos son los del servidor (`total` y
   * `no_leidas`), no los de la página cargada, y «Marcar todas» sigue usando el
   * `no_leidas` real aunque la pestaña filtrada quede vacía.
   */
  describe('dos pestañas (T12)', () => {
    function pestanas(): HTMLButtonElement[] {
      return Array.from(
        compilado.querySelectorAll<HTMLButtonElement>('[role="tab"]'),
      );
    }

    it('expone tablist/tab/tabpanel con los conteos del servidor y filtra', async () => {
      await montar();
      abrirPanel();

      expect(compilado.querySelector('[role="tablist"]')).not.toBeNull();
      const [todas, noLeidas] = pestanas();
      expect(pestanas().length).toBe(2);
      expect(todas.textContent).toContain('Todas');
      expect(todas.textContent).toContain('4');
      expect(noLeidas.textContent).toContain('No leídas');
      expect(noLeidas.textContent).toContain('2');
      expect(todas.getAttribute('aria-selected')).toBe('true');
      expect(noLeidas.getAttribute('aria-selected')).toBe('false');
      expect(todas.getAttribute('aria-controls')).toBe(
        'panel-notificaciones-lista',
      );
      expect(todas.tabIndex).toBe(0);
      expect(noLeidas.tabIndex).toBe(-1);

      const panel = compilado.querySelector('[role="tabpanel"]');
      expect(panel?.getAttribute('aria-labelledby')).toBe('pestana-todas');
      expect(items().length).toBe(2);

      noLeidas.click();
      fixture!.detectChanges();

      expect(items().length).toBe(1);
      expect(items()[0].textContent).toContain('Nuevo pedido por aprobar');
      expect(
        compilado
          .querySelector('[role="tabpanel"]')
          ?.getAttribute('aria-labelledby'),
      ).toBe('pestana-no_leidas');
      expect(noLeidas.getAttribute('aria-selected')).toBe('true');
      expect(noLeidas.tabIndex).toBe(0);
      expect(todas.tabIndex).toBe(-1);
    });

    it('«Marcar todas» usa el no_leidas del servidor y repetirlo no duplica', async () => {
      // La página cargada solo trae una leída, pero el servidor dice 2 no leídas.
      await montar({ no_leidas: 2, total: 3, notificaciones: [LEIDA] });
      abrirPanel();

      pestanas()[1].click();
      fixture!.detectChanges();
      expect(compilado.textContent).toContain(
        'No hay notificaciones sin leer en lo cargado',
      );

      const boton = compilado.querySelector<HTMLButtonElement>(
        '[data-marcar-todas]',
      ) as HTMLButtonElement;
      expect(boton.disabled).toBeFalse();
      boton.click();
      httpMock.expectOne(URL_LEIDAS).flush({ actualizadas: 2, no_leidas: 1 });
      await Promise.resolve();
      await Promise.resolve();
      fixture!.detectChanges();

      // Una notificación concurrente deja el badge en 1: no se fija en 0.
      expect(componente.noLeidas()).toBe(1);
      expect(
        compilado.querySelector('[data-badge-no-leidas]')?.textContent?.trim(),
      ).toBe('1');
      expect(items().length).toBe(0);

      boton.click();
      httpMock.expectOne(URL_LEIDAS).flush({ actualizadas: 0, no_leidas: 1 });
      await Promise.resolve();
      await Promise.resolve();
      fixture!.detectChanges();

      expect(componente.noLeidas()).toBe(1);
      expect(items().length).toBe(0);
    });

    it('cambia de pestaña con las flechas del teclado y mueve el foco', async () => {
      await montar();
      abrirPanel();

      const [todas, noLeidas] = pestanas();
      todas.focus();
      todas.dispatchEvent(
        new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }),
      );
      fixture!.detectChanges();

      expect(componente.pestana()).toBe('no_leidas');
      expect(document.activeElement).toBe(noLeidas);
      expect(noLeidas.getAttribute('aria-selected')).toBe('true');

      noLeidas.dispatchEvent(
        new KeyboardEvent('keydown', { key: 'ArrowLeft', bubbles: true }),
      );
      fixture!.detectChanges();

      expect(componente.pestana()).toBe('todas');
      expect(document.activeElement).toBe(todas);
      expect(todas.getAttribute('aria-selected')).toBe('true');
    });
  });

  /**
   * Feature 016, T12/AC-15: foco, teclado, aviso de pausa, contraste y móvil.
   * La trampa de foco del `<dialog>` modal se refuerza con Tab/Shift+Tab en los
   * extremos, y el aviso de pausa no bloquea la lectura ni el marcado.
   */
  describe('accesibilidad y estados (T12)', () => {
    it('atrapa el foco: Tab en el último control vuelve al primero y Shift+Tab al último', async () => {
      await montar();
      abrirPanel();

      const nativo = dialogo();
      const enfocables = Array.from(
        nativo.querySelectorAll<HTMLButtonElement>('button:not([disabled])'),
      );
      const primero = enfocables[0];
      const ultimo = enfocables[enfocables.length - 1];

      expect(primero === nativo.querySelector('[data-marcar-todas]')).toBeTrue();
      expect(ultimo === nativo.querySelector('[data-cargar-mas]')).toBeTrue();

      ultimo.focus();
      ultimo.dispatchEvent(
        new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }),
      );
      expect(document.activeElement).toBe(primero);

      primero.focus();
      primero.dispatchEvent(
        new KeyboardEvent('keydown', {
          key: 'Tab',
          shiftKey: true,
          bubbles: true,
        }),
      );
      expect(document.activeElement).toBe(ultimo);
    });

    it('degradado avisa sin bloquear y conectado lo retira y resincroniza', fakeAsync(() => {
      montarSincrono();

      hub.emitirEstado('degradado');
      fixture!.detectChanges();

      const aviso = Array.from(compilado.querySelectorAll('p')).find((parrafo) =>
        parrafo.textContent?.includes('Actualizaciones en pausa'),
      );
      expect(aviso).not.toBeUndefined();
      expect(aviso?.className).toContain('text-amber-800');
      // No bloquea: la lista sigue visible y «Marcar todas» sigue operativo.
      expect(items().length).toBe(2);
      expect(
        (compilado.querySelector('[data-marcar-todas]') as HTMLButtonElement)
          .disabled,
      ).toBeFalse();

      hub.emitirEstado('conectado');
      fixture!.detectChanges();
      expect(compilado.textContent).not.toContain('Actualizaciones en pausa');
      expect(componente.estado()).toBe('conectado');

      tick(250);
      esperarListado().flush(PAGINA);
      flushMicrotasks();
      fixture!.detectChanges();

      expect(items().length).toBe(2);
    }));

    it('anuncia el contador en aria-live y lo actualiza al marcar todas', async () => {
      await montar();
      abrirPanel();

      const region = compilado.querySelector('[aria-live="polite"]');
      expect(region?.textContent).toContain('2');

      (compilado.querySelector('[data-marcar-todas]') as HTMLButtonElement).click();
      httpMock.expectOne(URL_LEIDAS).flush({ actualizadas: 2, no_leidas: 0 });
      await Promise.resolve();
      await Promise.resolve();
      fixture!.detectChanges();

      expect(region?.textContent).toContain('No tienes notificaciones sin leer');
    });

    it('el estado no depende solo del color: texto oscuro, punto, peso y aria-label', async () => {
      await montar();
      abrirPanel();

      const [noLeida] = items();
      expect(noLeida.getAttribute('aria-label')).toContain('no leída');
      expect(noLeida.querySelector('.font-semibold')).not.toBeNull();
      expect(noLeida.querySelector('[class*="bg-[#1a5296]"]')).not.toBeNull();
      expect(noLeida.querySelector('.text-slate-800')).not.toBeNull();
      expect(noLeida.querySelector('.text-slate-400')).toBeNull();

      const badge = compilado.querySelector('[data-badge-no-leidas]');
      expect(badge?.classList.contains('bg-rose-600')).toBeTrue();
      expect(badge?.classList.contains('text-white')).toBeTrue();
    });

    it('no desborda en móvil: cabecera truncada, pestañas desplazables y scroll interno', async () => {
      await montar();
      abrirPanel();

      expect(dialogo().classList.contains('w-[calc(100vw-2rem)]')).toBeTrue();
      expect(dialogo().classList.contains('max-w-md')).toBeTrue();
      expect(dialogo().querySelector('h2')?.classList.contains('truncate')).toBeTrue();
      expect(compilado.querySelector('[role="tablist"]')?.classList.contains('overflow-x-auto')).toBeTrue();
      expect(
        compilado.querySelector('[role="tab"]')?.classList.contains('shrink-0'),
      ).toBeTrue();

      const zona = componente.zonaLista().nativeElement;
      expect(zona.classList.contains('min-h-0')).toBeTrue();
      expect(zona.classList.contains('overflow-y-auto')).toBeTrue();
    });
  });
});
