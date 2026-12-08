import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed, fakeAsync, tick } from '@angular/core/testing';
import { Router, UrlTree, provideRouter } from '@angular/router';
import { WritableSignal, signal } from '@angular/core';

import { AutenticacionService } from '../../core/services/auth.service';
import { TiempoRealService } from '../../core/services/tiempo-real.service';
import type {
  CambioTiempoReal,
  DominioTiempoReal,
  MotivoTiempoReal,
} from '../../core/services/tiempo-real.service';
import { URL_API } from '../../shared/config/url-api';
import {
  AccionPendiente,
  CatalogosTicket,
  IdentidadAutenticada,
  Ticket,
} from '../../shared/interfaces';
import {
  inicioDePeriodo,
  TicketsComponent,
  type OrdenTablero,
  type PeriodoTablero,
} from './tickets.component';

const RUTA_CATALOGOS = `${URL_API}/tickets/catalogos`;
const RUTA_TICKETS = `${URL_API}/tickets/`;
const RUTA_ESTADO = (id: number) => `${URL_API}/tickets/${id}/estado`;

/**
 * `estados` en el orden del flujo, no alfabeticamente: "EnRevision" (1),
 * "EnCurso" (2), "Cerrado" (3) y "Anulado" (4). Desde la enmienda 26/Nov/2026
 * (D-35/AC-51) el componente resuelve el estado inicial por **nombre canonico**,
 * asi que este orden ya no decide el alta; se conserva porque es el que sirve el
 * backend y lo consumen los tests de presentacion.
 */
const CATALOGOS: CatalogosTicket = {
  prioridades: [
    { prioridad_id: 1, nombre: 'Alta', descripcion: 'Corto plazo' },
    { prioridad_id: 2, nombre: 'Media', descripcion: 'Reposicion' },
  ],
  estados: [
    { estado_id: 1, nombre: 'EnRevision', descripcion: 'En revision' },
    { estado_id: 2, nombre: 'EnCurso', descripcion: 'En preparacion para el retiro' },
    { estado_id: 3, nombre: 'Cerrado', descripcion: 'Retirado' },
    { estado_id: 4, nombre: 'Anulado', descripcion: 'Anulado o rechazado' },
  ],
  productos: [
    {
      producto_id: 1,
      nombre: 'Cuaderno linedado',
      unidad_medida: 'UNIDAD',
      categoria_nombre: 'Papeleria',
      stock_total: 50,
      es_critico: false,
    },
    {
      producto_id: 2,
      nombre: 'Toner HP 26A',
      unidad_medida: 'UNIDAD',
      categoria_nombre: 'Toner',
      stock_total: 3,
      es_critico: true,
    },
  ],
  solicitantes: [
    {
      usuario_id: 5,
      nombre: 'Isabel',
      apellido: 'Contreras',
      correo: 'isabel.contreras@losalpes.cl',
      departamento_nombre: 'Docencia',
    },
    {
      usuario_id: 1,
      nombre: 'Camila',
      apellido: 'Fernandez',
      correo: 'camila.fernandez@losalpes.cl',
      departamento_nombre: 'Direccion',
    },
  ],
};

/**
 * Catalogo completo de la Feature 013 con la enmienda 26/Nov/2026 (D-35): los
 * cuatro estados vigentes, con `EnRevision` como unico inicial y los dos
 * terminales (`Cerrado` y `Anulado`) agrupados por el tablero en «Terminados».
 * La columna del tablero y la resolucion del alta se prueban contra este
 * catalogo, nunca contra ids fijos.
 */
const CATALOGOS_013: CatalogosTicket = {
  ...CATALOGOS,
};

/**
 * Enmienda 26/Nov/2026 (D-35/AC-62): catálogo de cuatro estados con
 * `EnRevision` como único inicial. El tablero agrupa `Cerrado` y `Anulado` en
 * «Terminados», así que las columnas quedan en tres.
 */
const CATALOGOS_RETIRO: CatalogosTicket = {
  ...CATALOGOS,
  estados: [
    { estado_id: 1, nombre: 'EnRevision', descripcion: 'En revision' },
    { estado_id: 2, nombre: 'EnCurso', descripcion: 'En preparacion para el retiro' },
    { estado_id: 3, nombre: 'Cerrado', descripcion: 'Retirado' },
    { estado_id: 4, nombre: 'Anulado', descripcion: 'Anulado o rechazado' },
  ],
};

// Fecha compartida por los tickets 3 y 4: ejercita el empate que se resuelve
// por `ticket_id` descendente. El ticket 4 ademas trae `fecha_cierre`.
const FECHA_EMPATE = '2026-10-02T10:00:00';
const FECHA_CIERRE = '2026-10-05T10:00:00';

/**
 * Fixture de tickets: cubre dos del mismo estado con fechas distintas (1 y 2),
 * dos del mismo estado con la **misma** fecha (3 y 4, empate), la columna
 * terminal sin tickets y uno con fecha de cierre no nula (el 4).
 */
const TICKETS: Ticket[] = [
  {
    ticket_id: 1,
    usuario_id: 5,
    prioridad_id: 1,
    estado_id: 1,
    asunto: 'Falta de papel',
    descripcion: 'Se solicita papel para el trimestre',
    fecha_creacion: '2026-10-01T10:00:00',
    fecha_cierre: null,
    detalles: [],
  },
  {
    ticket_id: 2,
    usuario_id: 1,
    prioridad_id: 2,
    estado_id: 1,
    asunto: 'Toner agotado',
    descripcion: null,
    fecha_creacion: '2026-10-03T10:00:00',
    fecha_cierre: null,
    detalles: [],
  },
  {
    ticket_id: 3,
    usuario_id: 5,
    prioridad_id: 1,
    estado_id: 2,
    asunto: 'Resma de papel',
    descripcion: null,
    fecha_creacion: FECHA_EMPATE,
    fecha_cierre: null,
    detalles: [],
  },
  {
    ticket_id: 4,
    usuario_id: 1,
    prioridad_id: 2,
    estado_id: 2,
    asunto: 'Grapas',
    descripcion: null,
    fecha_creacion: FECHA_EMPATE,
    fecha_cierre: FECHA_CIERRE,
    detalles: [],
  },
];

/**
 * Fixture de la ampliación 25/Nov/2026 (D-24/AC-41): la de T6 mas los tres
 * **terminales** del catálogo 013 —cerrado retirado (5), anulado/rechazado
 * (6) y cerrado entregado (7)—. Los tres caen en la columna «Terminados» y
 * cada uno lleva la etiqueta de proceso y los responsables que resuelve el
 * backend en el read model.
 */
const TICKETS_013: Ticket[] = [
  ...TICKETS,
  {
    ticket_id: 5,
    usuario_id: 5,
    prioridad_id: 1,
    estado_id: 3,
    asunto: 'Ticket cerrado por retiro',
    descripcion: null,
    fecha_creacion: '2026-10-04T10:00:00',
    fecha_cierre: FECHA_CIERRE,
    detalles: [],
    etiqueta_proceso: 'Retirado',
    explicacion_proceso: 'Retirado: pendiente de confirmación de entrega.',
    entrega_confirmada: false,
    gestionado_por_bodeguero: { usuario_id: 9, nombre: 'Luis', apellido: 'Illanes' },
    gestionado_por_administrador: {
      usuario_id: 8,
      nombre: 'Cristian',
      apellido: 'Gonzalez',
    },
  },
  {
    ticket_id: 6,
    usuario_id: 1,
    prioridad_id: 2,
    estado_id: 4,
    asunto: 'Ticket anulado con motivo',
    descripcion: null,
    fecha_creacion: '2026-10-05T10:00:00',
    fecha_cierre: null,
    detalles: [],
    etiqueta_proceso: 'Rechazado',
    explicacion_proceso: 'Rechazado: el pedido no se retirará.',
    gestionado_por_administrador: {
      usuario_id: 8,
      nombre: 'Cristian',
      apellido: 'Gonzalez',
    },
  },
  {
    ticket_id: 7,
    usuario_id: 1,
    prioridad_id: 1,
    estado_id: 3,
    asunto: 'Ticket entregado al solicitante',
    descripcion: null,
    fecha_creacion: '2026-10-06T10:00:00',
    fecha_cierre: FECHA_CIERRE,
    detalles: [],
    etiqueta_proceso: 'Entregado',
    explicacion_proceso: 'Entregado: confirmado por el solicitante.',
    entrega_confirmada: true,
    gestionado_por_bodeguero: { usuario_id: 9, nombre: 'Luis', apellido: 'Illanes' },
  },
];

/**
 * Fixture de T7 (filtros): no deforma la de T6. Cubre
 * - dos prioridades (1 y 2),
 * - asuntos con acentos (`Reposición de tóner`) y sin ellos (`Reposicion de
 *   sillas`) para probar la busqueda insensible a mayusculas y acentos,
 * - `%` (ticket 3) y `_` (ticket 4) literales para probar que no son comodines,
 * - estados con mas de un ticket (EnRevision: 1, 2 y 6; EnCurso: 3, 4 y 5)
 *   para ver el contador bajar al filtrar.
 */
const TICKETS_FILTROS: Ticket[] = [
  {
    ticket_id: 1,
    usuario_id: 5,
    prioridad_id: 1,
    estado_id: 1,
    asunto: 'Reposición de tóner',
    descripcion: null,
    fecha_creacion: '2026-10-01T10:00:00',
    fecha_cierre: null,
    detalles: [],
  },
  {
    ticket_id: 2,
    usuario_id: 1,
    prioridad_id: 2,
    estado_id: 1,
    asunto: 'Compra de resmas',
    descripcion: null,
    fecha_creacion: '2026-10-02T10:00:00',
    fecha_cierre: null,
    detalles: [],
  },
  {
    ticket_id: 3,
    usuario_id: 5,
    prioridad_id: 1,
    estado_id: 2,
    asunto: 'Descuento del 50% en papel',
    descripcion: null,
    fecha_creacion: '2026-10-03T10:00:00',
    fecha_cierre: null,
    detalles: [],
  },
  {
    ticket_id: 4,
    usuario_id: 1,
    prioridad_id: 2,
    estado_id: 2,
    asunto: 'Guantes_de látex',
    descripcion: null,
    fecha_creacion: '2026-10-04T10:00:00',
    fecha_cierre: null,
    detalles: [],
  },
  {
    ticket_id: 5,
    usuario_id: 5,
    prioridad_id: 1,
    estado_id: 2,
    asunto: 'Reposicion de sillas',
    descripcion: null,
    fecha_creacion: '2026-10-05T10:00:00',
    fecha_cierre: null,
    detalles: [],
  },
  {
    ticket_id: 6,
    usuario_id: 1,
    prioridad_id: 2,
    estado_id: 1,
    asunto: 'Solicitud de papel',
    descripcion: null,
    fecha_creacion: '2026-10-06T10:00:00',
    fecha_cierre: null,
    detalles: [],
  },
];

/**
 * Enmienda 27/Nov/2026 (AC-28…AC-30): reloj fijo y fixtures relativos al
 * calendario local. La semana del 28/Nov/2026 empieza el lunes 23/Nov, el mes
 * el 1/Nov y el año el 1/Ene. Los tickets de 0/3/10/40/400 días producen la
 * matriz Todo 5 / Hoy 1 / Semana 2 / Mes 3 / Año 4.
 */
const AHORA_TABLERO = new Date(2026, 10, 28, 15, 0, 0);

function fechaIsoLocal(fecha: Date): string {
  const dos = (valor: number) => String(valor).padStart(2, '0');
  const tres = (valor: number) => String(valor).padStart(3, '0');
  return `${fecha.getFullYear()}-${dos(fecha.getMonth() + 1)}-${dos(
    fecha.getDate()
  )}T${dos(fecha.getHours())}:${dos(fecha.getMinutes())}:${dos(
    fecha.getSeconds()
  )}.${tres(fecha.getMilliseconds())}`;
}

function fechaHaceDias(dias: number, hora = 12): string {
  const fecha = new Date(AHORA_TABLERO);
  fecha.setDate(fecha.getDate() - dias);
  fecha.setHours(hora, 0, 0, 0);
  return fechaIsoLocal(fecha);
}

function ticketPeriodo(
  ticket_id: number,
  estado_id: number,
  fecha_creacion: string,
  prioridad_id = 1,
  asunto = `Pedido ${ticket_id}`,
  fecha_cierre: string | null = null
): Ticket {
  return {
    ticket_id,
    usuario_id: 5,
    prioridad_id,
    estado_id,
    asunto,
    descripcion: null,
    fecha_creacion,
    fecha_cierre,
    detalles: [],
  };
}

/**
 * Enmienda §9 (AC-31…AC-34): copia del ticket con la instantánea de sede que
 * publica `TicketRespuesta` desde la 011. Sin argumento, la propiedad se
 * **omite** (`undefined`) para cubrir el pedido legado; `null` es el otro caso
 * de «sede desconocida» (D-15). La interfaz `Ticket` declara `sede_id?`.
 */
function ticketConSede(ticket: Ticket, sede_id?: number | null): Ticket {
  const copia: Ticket = { ...ticket };
  if (sede_id === undefined) {
    delete copia.sede_id;
  } else {
    copia.sede_id = sede_id;
  }
  return copia;
}

const TICKETS_PERIODO: Ticket[] = [
  ticketPeriodo(101, 1, fechaHaceDias(0), 1, 'Pedido de hoy'),
  ticketPeriodo(102, 2, fechaHaceDias(3), 2, 'Pedido de la semana'),
  ticketPeriodo(103, 1, fechaHaceDias(10), 2, 'Pedido del mes'),
  ticketPeriodo(104, 3, fechaHaceDias(40), 1, 'Pedido del año', fechaHaceDias(0)),
  ticketPeriodo(105, 4, fechaHaceDias(400), 1, 'Pedido histórico'),
];

/** Dos parejas con la misma fecha para ejercitar el desempate por ticket_id. */
const FECHA_EMPATE_PERIODO = fechaHaceDias(8);
const TICKETS_ORDEN: Ticket[] = [
  ticketPeriodo(201, 1, FECHA_EMPATE_PERIODO, 1, 'Empate revisión A'),
  ticketPeriodo(202, 1, FECHA_EMPATE_PERIODO, 1, 'Empate revisión B'),
  ticketPeriodo(203, 3, FECHA_EMPATE_PERIODO, 1, 'Empate terminado A'),
  ticketPeriodo(204, 4, FECHA_EMPATE_PERIODO, 1, 'Empate terminado B'),
];

/**
 * Respuesta completa de `POST /tickets/` (T9): el componente consume el
 * `Ticket` entero, no un `{ ticket_id }` parcial, asi que los tests del modal
 * tienen que responder con esta forma.
 */
function ticketRespuesta(ticket_id: number, estado_id = 1): Ticket {
  return {
    ticket_id,
    usuario_id: 5,
    prioridad_id: 1,
    estado_id,
    asunto: 'Falta de papel',
    descripcion: null,
    fecha_creacion: '2026-10-07T10:00:00',
    fecha_cierre: null,
    detalles: [],
  };
}

/** Ticket del catalogo de la enmienda con su etiqueta de proceso visible. */
function ticketRetiro(
  ticket_id: number,
  estado_id: number,
  etiquetaProceso: string,
): Ticket {
  return {
    ...ticketRespuesta(ticket_id, estado_id),
    etiqueta_proceso: etiquetaProceso,
    explicacion_proceso: `${etiquetaProceso}: detalle del proceso.`,
  };
}

/**
 * Feature 016, T11 (AC-13): ticket con la acción vigente que calcula el
 * servidor. El cliente solo la presenta; `esperar_stock` viaja como señal
 * neutra de estado y `null` no pinta insignia.
 */
function ticketConAccion(
  ticket_id: number,
  accion: AccionPendiente | null,
  estado_id = 1,
): Ticket {
  return {
    ...ticketRespuesta(ticket_id, estado_id),
    accion_pendiente: accion,
  };
}

/**
 * `201` de `POST /tickets/` desde la corrección post-cierre T31: el backend
 * devuelve el read model de proceso completo, no el ORM desnudo. El tablero
 * inserta esta respuesta sin reconsultar, así que la tarjeta del pedido nuevo
 * debe mostrar «En revisión» y no el nombre canónico del estado.
 */
function ticketRespuestaConReadModel(ticket_id: number, estado_id = 1): Ticket {
  return {
    ...ticketRespuesta(ticket_id, estado_id),
    etiqueta_proceso: 'En revisión',
    explicacion_proceso:
      'En revisión: pendiente de revisión por Bodega o Administración.',
    estado_orden_cobertura: null,
    stock_disponible: false,
    entrega_confirmada: false,
    gestionado_por_bodeguero: null,
    gestionado_por_administrador: {
      usuario_id: 1,
      nombre: 'Ana',
      apellido: 'Perez',
    },
  };
}

/**
 * Doble del hub de tiempo real (Feature 028, T15) para el tablero. Registra
 * las suscripciones —cambio y resincronización— y permite emitir frames a mano
 * sin abrir `fetch` ni tocar la sesión de Clerk.
 */
class TiempoRealServiceFalso {
  readonly dominiosSuscritos: Array<readonly DominioTiempoReal[]> = [];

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

describe('TicketsComponent', () => {
  let fixture: ComponentFixture<TicketsComponent>;
  let componente: TicketsComponent;
  let httpMock: HttpTestingController;
  let tiempoReal: TiempoRealServiceFalso;

  /**
   * Identidad local (`/auth/me`) que el modal presenta como autor informativo.
   * El contrato ya incluye `departamento` (Feature 008, AC-22), pero el modal
   * solo muestra nombre, apellido y correo.
   */
  let identidad: WritableSignal<IdentidadAutenticada | null>;

  function crearIdentidad(usuario_id = 5): IdentidadAutenticada {
    return {
      usuario_id,
      sub: 'user_tickets',
      nombre: 'Isabel',
      apellido: 'Contreras',
      correo: 'isabel.contreras@losalpes.cl',
      rol: 'Solicitante',
      institucion: { institucion_id: '1', nombre: 'Los Alpes' },
      sede: null,
      departamento: null,
    };
  }

  /** Responde las dos peticiones del arranque del tablero. */
  function responderArranque(
    catalogos: CatalogosTicket = CATALOGOS,
    tickets: Ticket[] = TICKETS
  ) {
    httpMock.expectOne(RUTA_CATALOGOS).flush(catalogos);
    httpMock.expectOne(RUTA_TICKETS).flush(tickets);
    fixture.detectChanges();
  }

  /**
   * Abre el modal con los catalogos ya cargados por el arranque del tablero,
   * asi `abrirModal()` no vuelve a pedirlos.
   */
  function abrirConCatalogos(catalogos: CatalogosTicket = CATALOGOS) {
    responderArranque(catalogos);
    componente.abrirModal();
    fixture.detectChanges();
  }

  /** Deja el formulario valido con un solo detalle. */
  function completarFormulario() {
    const formulario = componente.formulario;
    formulario.controls.prioridad_id.setValue(1);
    formulario.controls.asunto.setValue('Falta de papel');
    componente.detalles.at(0).controls.producto_id.setValue(1);
    componente.detalles.at(0).controls.cantidad_solicitada.setValue(3);
  }

  beforeEach(async () => {
    // El tablero no condiciona su lectura al rol (D-14: sin controles de
    // mutación que ocultar), pero el alta de pedidos sí se oculta por rol
    // (enmienda 007, 26/Nov/2026) y el modal lee la identidad para presentar
    // el autor informativo (AC-34). Se inyecta un doble con una señal para
    // poder variarla.
    identidad = signal<IdentidadAutenticada | null>(crearIdentidad());
    tiempoReal = new TiempoRealServiceFalso();

    await TestBed.configureTestingModule({
      imports: [TicketsComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AutenticacionService, useValue: { identidad } },
        { provide: TiempoRealService, useValue: tiempoReal },
        provideRouter([]),
      ],
    }).compileComponents();

    httpMock = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(TicketsComponent);
    componente = fixture.componentInstance;
    fixture.detectChanges();
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  describe('carga de catalogos', () => {
    it('debe cargar catalogos y tickets al construir el componente', () => {
      httpMock.expectOne(RUTA_CATALOGOS).flush(CATALOGOS);
      httpMock.expectOne(RUTA_TICKETS).flush(TICKETS);
      fixture.detectChanges();

      expect(componente.catalogos()).not.toBeNull();
      expect(componente.tickets().length).toBe(TICKETS.length);
      expect(componente.cargandoTablero()).toBe(false);
      expect(componente.errorTablero()).toBeNull();
    });

    it('no debe volver a pedir los catalogos al abrir el modal si ya estan cargados', () => {
      responderArranque();

      componente.abrirModal();
      fixture.detectChanges();

      httpMock.expectNone(RUTA_CATALOGOS);
      expect(componente.catalogos()).not.toBeNull();
    });

    it('debe exponer los cuatro catalogos como senales', () => {
      abrirConCatalogos();

      expect(componente.prioridades().length).toBe(2);
      expect(componente.estados().length).toBe(4);
      expect(componente.productos().length).toBe(2);
      // AC-35: `solicitantes` se conserva como catálogo de **lectura** para
      // resolver el autor de las tarjetas; ya no alimenta ningún selector del alta.
      expect(componente.solicitantes().length).toBe(2);
    });

    it('debe arrancar el estado en EnRevision por nombre canonico, no por orden', () => {
      abrirConCatalogos();

      expect(componente.estadoEnRevision()?.nombre).toBe('EnRevision');
      expect(componente.estadoInicial()).toBe(1);
      expect(componente.formulario.controls.estado_id.value).toBe(1);
    });

    it('debe preseleccionar la prioridad Media y dejarla cambiable', () => {
      abrirConCatalogos();

      expect(componente.prioridadInicial()).toBe(2);
      expect(componente.formulario.controls.prioridad_id.value).toBe(2);
      expect(componente.formulario.controls.prioridad_id.valid).toBe(true);
    });

    it('debe exponer el error del tablero si falla el arranque', () => {
      httpMock
        .expectOne(RUTA_CATALOGOS)
        .flush('Falla', { status: 500, statusText: 'Server Error' });
      fixture.detectChanges();

      expect(componente.errorTablero()).toBeTruthy();
      expect(componente.errorGuardado()).toBeNull();
      expect(componente.cargandoTablero()).toBe(false);
    });

    it('debe exponer errorCatalogos al abrir el modal si el catalogo no se cargo', () => {
      httpMock
        .expectOne(RUTA_CATALOGOS)
        .flush('Falla', { status: 500, statusText: 'Server Error' });
      fixture.detectChanges();

      componente.abrirModal();
      httpMock
        .expectOne(RUTA_CATALOGOS)
        .flush('Falla', { status: 500, statusText: 'Server Error' });
      fixture.detectChanges();

      expect(componente.errorCatalogos()).toBeTruthy();
    });

    it('no debe pedir catalogos al reabrir el modal con catalogos cargados', () => {
      abrirConCatalogos();
      componente.cerrarModal();

      componente.abrirModal();
      fixture.detectChanges();

      httpMock.expectNone(RUTA_CATALOGOS);
      expect(componente.errorCatalogos()).toBeNull();
      expect(componente.cargandoCatalogos()).toBe(false);
    });
  });

  describe('detalles', () => {
    beforeEach(() => abrirConCatalogos());

    it('debe partir con una fila de detalle', () => {
      expect(componente.detalles.length).toBe(1);
    });

    it('pinta Cerrar y Quitar ítem con la clave cerrar, sin glifo (029, T7)', () => {
      const raiz = fixture.nativeElement as HTMLElement;
      const cerrar = raiz.querySelector(
        'button[aria-label="Cerrar"]',
      ) as HTMLButtonElement | null;
      const quitar = raiz.querySelector(
        'button[aria-label="Quitar ítem"]',
      ) as HTMLButtonElement | null;

      expect(cerrar).not.toBeNull();
      expect(quitar).not.toBeNull();
      for (const boton of [cerrar!, quitar!]) {
        expect(boton.textContent?.trim()).toBe('');
        expect(boton.classList.contains('inline-flex')).toBeTrue();
        expect(boton.classList.contains('items-center')).toBeTrue();
        expect(boton.classList.contains('justify-center')).toBeTrue();
        expect(boton.classList.contains('text-xl')).toBeFalse();
        expect(boton.classList.contains('leading-none')).toBeFalse();
        expect(
          boton.querySelector('app-icono[data-icono="cerrar"]'),
        ).not.toBeNull();
        expect(
          (boton.querySelector('ng-icon') as HTMLElement | null)?.style.getPropertyValue(
            '--ng-icon__size',
          ),
        ).toBe('20px');
      }
    });

    it('debe agregar y quitar filas', () => {
      componente.agregarDetalle();
      expect(componente.detalles.length).toBe(2);

      componente.quitarDetalle(1);
      expect(componente.detalles.length).toBe(1);
    });

    it('no debe permitir quitar la ultima fila', () => {
      expect(componente.puedeQuitarDetalle()).toBe(false);
      componente.quitarDetalle(0);
      expect(componente.detalles.length).toBe(1);
    });

    it('debe sumar las cantidades de un producto repetido', () => {
      componente.agregarDetalle();
      componente.detalles.at(0).controls.producto_id.setValue(1);
      componente.detalles.at(0).controls.cantidad_solicitada.setValue(2);
      componente.detalles.at(1).controls.producto_id.setValue(1);
      componente.detalles.at(1).controls.cantidad_solicitada.setValue(5);

      expect(componente.combinarDetalles()).toEqual([
        { producto_id: 1, cantidad_solicitada: 7 },
      ]);
    });

    it('debe conservar productos distintos como lineas separadas', () => {
      componente.agregarDetalle();
      componente.detalles.at(0).controls.producto_id.setValue(1);
      componente.detalles.at(0).controls.cantidad_solicitada.setValue(2);
      componente.detalles.at(1).controls.producto_id.setValue(2);
      componente.detalles.at(1).controls.cantidad_solicitada.setValue(1);

      expect(componente.combinarDetalles()).toEqual([
        { producto_id: 1, cantidad_solicitada: 2 },
        { producto_id: 2, cantidad_solicitada: 1 },
      ]);
    });
  });

  describe('validacion del formulario', () => {
    beforeEach(() => abrirConCatalogos());

    it('no debe enviar si el formulario es invalido', () => {
      componente.enviar();

      const pendientes = httpMock.match(RUTA_TICKETS);
      expect(pendientes.length).toBe(0);
    });

    it('debe marcar los controles como tocados al intentar enviar', () => {
      componente.enviar();

      expect(componente.formulario.controls.asunto.touched).toBe(true);
    });

    it('debe rechazar un asunto de menos de 3 caracteres', () => {
      completarFormulario();
      componente.formulario.controls.asunto.setValue('ab');

      expect(componente.formulario.invalid).toBe(true);
    });

    it('debe rechazar un asunto de mas de 150 caracteres', () => {
      completarFormulario();
      componente.formulario.controls.asunto.setValue('x'.repeat(151));

      expect(componente.formulario.invalid).toBe(true);
    });

    it('debe aceptar un asunto de exactamente 150 caracteres', () => {
      completarFormulario();
      componente.formulario.controls.asunto.setValue('x'.repeat(150));

      expect(componente.formulario.valid).toBe(true);
    });

    it('debe rechazar una cantidad de 0', () => {
      completarFormulario();
      componente.detalles.at(0).controls.cantidad_solicitada.setValue(0);

      expect(componente.formulario.invalid).toBe(true);
    });

    it('debe aceptar una descripción de 500 y rechazar 501', () => {
      completarFormulario();
      componente.formulario.controls.descripcion.setValue('x'.repeat(500));
      expect(componente.formulario.valid).toBe(true);

      componente.formulario.controls.descripcion.setValue('x'.repeat(501));
      expect(componente.formulario.controls.descripcion.hasError('maxlength')).toBe(true);
    });

    it('debe limitar el textarea de descripción a 500 caracteres', () => {
      const textarea = fixture.nativeElement.querySelector(
        'dialog textarea[formcontrolname="descripcion"]',
      ) as HTMLTextAreaElement;

      expect(textarea.getAttribute('maxlength')).toBe('500');
    });
  });

  describe('envio', () => {
    beforeEach(() => abrirConCatalogos());

    it('debe enviar el ticket y avisar el id creado', () => {
      completarFormulario();
      componente.enviar();

      const peticion = httpMock.expectOne(RUTA_TICKETS);
      expect(peticion.request.method).toBe('POST');
      // AC-34: el cuerpo no incluye `usuario_id`; el servidor atribuye la
      // autoría a la identidad de sesión (E22-1).
      expect(peticion.request.body).toEqual({
        prioridad_id: 1,
        estado_id: 1,
        asunto: 'Falta de papel',
        descripcion: null,
        detalles: [{ producto_id: 1, cantidad_solicitada: 3 }],
      });
      expect('usuario_id' in peticion.request.body).toBe(false);

      peticion.flush(ticketRespuesta(42));
      fixture.detectChanges();

      expect(componente.ticketCreado()).toBe(42);
      expect(componente.modalAbierto()).toBe(false);
    });

    it('debe enviar las cantidades ya sumadas', () => {
      completarFormulario();
      componente.agregarDetalle();
      componente.detalles.at(1).controls.producto_id.setValue(1);
      componente.detalles.at(1).controls.cantidad_solicitada.setValue(4);
      componente.enviar();

      const cuerpo = httpMock.expectOne(RUTA_TICKETS).request.body;
      expect(cuerpo.detalles).toEqual([{ producto_id: 1, cantidad_solicitada: 7 }]);
    });

    it('debe limpiar el formulario tras un envio correcto', () => {
      completarFormulario();
      componente.enviar();
      httpMock.expectOne(RUTA_TICKETS).flush(ticketRespuesta(42));

      expect(componente.formulario.controls.asunto.value).toBe('');
      expect(componente.detalles.length).toBe(1);
    });

    it('no debe permitir el doble envio', () => {
      completarFormulario();
      componente.enviar();

      expect(componente.guardando()).toBe(true);

      componente.enviar();

      // `expectOne` lanza si hay **mas de una** peticion pendiente, asi que esta
      // linea es la que verifica que el segundo `enviar()` no salio. (Un `match`
      // no serviria: ademas de permitir duplicados, `expectOne` ya retiro la
      // primera peticion del backend de pruebas.)
      httpMock.expectOne(RUTA_TICKETS).flush(ticketRespuesta(42));
    });

    it('debe deshabilitar el envio mientras guarda', () => {
      completarFormulario();
      componente.enviar();
      const peticion = httpMock.expectOne(RUTA_TICKETS);

      expect(componente.guardando()).toBe(true);

      peticion.flush(ticketRespuesta(42));
      expect(componente.guardando()).toBe(false);
    });

    it('debe dejar el modal abierto y mostrar el error si el backend falla', () => {
      completarFormulario();
      componente.enviar();
      httpMock
        .expectOne(RUTA_TICKETS)
        .flush({ detail: 'No existe producto indicado: 99' }, { status: 404, statusText: 'Not Found' });
      fixture.detectChanges();

      expect(componente.modalAbierto()).toBe(true);
      expect(componente.errorGuardado()).toContain('No existe producto');
      expect(componente.ticketCreado()).toBeNull();
    });

    it('debe mapear un 422 por campo a su mensaje traducido', () => {
      // El formulario se envia **valido** a proposito: si estuviera invalido,
      // `enviar()` lo cortaria antes del POST y no habria nada que mapear. Lo
      // que se prueba aqui es la traduccion de un 422 que llega del servidor,
      // por ejemplo si las reglas del backend cambiasen antes que el espejo del
      // cliente.
      completarFormulario();
      componente.enviar();

      httpMock.expectOne(RUTA_TICKETS).flush(
        {
          detail: [
            {
              loc: ['body', 'asunto'],
              msg: 'String should have at most 150 characters',
              type: 'string_too_long',
            },
          ],
        },
        { status: 422, statusText: 'Unprocessable Entity' }
      );
      fixture.detectChanges();

      expect(componente.mensajeDe('asunto')).toBe('No puede superar los 150 caracteres.');
    });

    it('debe mostrar el campo culpable ante un 422 de descripción sin 500', () => {
      completarFormulario();
      componente.formulario.controls.descripcion.setValue('x'.repeat(501));
      // Se fuerza valido en el cliente para simular que el backend rechaza un
      // valor que el espejo local aun no limitaba.
      componente.formulario.controls.descripcion.clearValidators();
      componente.formulario.controls.descripcion.updateValueAndValidity();
      componente.enviar();

      httpMock.expectOne(RUTA_TICKETS).flush(
        {
          detail: [
            {
              loc: ['body', 'descripcion'],
              msg: 'String should have at most 500 characters',
              type: 'string_too_long',
            },
          ],
        },
        { status: 422, statusText: 'Unprocessable Entity' }
      );
      fixture.detectChanges();

      const texto = (fixture.nativeElement.querySelector('dialog')?.textContent ?? '')
        .replace(/\s+/g, ' ');
      expect(texto).toContain('Descripción');
      expect(texto).toContain('No puede superar los 500 caracteres.');
      expect(componente.errorGuardado()).toBe('Revisa los campos marcados.');
    });

    it('debe ubicar un 422 de detalle en su fila', () => {
      completarFormulario();
      // Ambas filas quedan validas en el cliente; el 422 simula que el servidor
      // rechazo la segunda fila. Se omite `agregarDetalle()` y se usa la fila
      // unica con indice 0 a proposito: al combinar, dos filas del **mismo**
      // producto se funden en una, asi que un `loc` con indice 1 solo es
      // reproducible si hay dos filas de productos distintos.
      componente.agregarDetalle();
      componente.detalles.at(1).controls.producto_id.setValue(2);
      componente.detalles.at(1).controls.cantidad_solicitada.setValue(2);
      componente.enviar();

      httpMock.expectOne(RUTA_TICKETS).flush(
        {
          detail: [
            {
              loc: ['body', 'detalles', 1, 'cantidad_solicitada'],
              msg: 'Input should be greater than 0',
              type: 'greater_than',
            },
          ],
        },
        { status: 422, statusText: 'Unprocessable Entity' }
      );
      fixture.detectChanges();

      expect(componente.mensajeDeDetalle(1)).toBe('Debe ser mayor que 0.');
      expect(componente.mensajeDeDetalle(0)).toBeNull();
    });
  });

  describe('cierre del modal', () => {
    beforeEach(() => abrirConCatalogos());

    it('debe cerrar el modal al cancelar', () => {
      componente.cerrarModal();

      expect(componente.modalAbierto()).toBe(false);
    });

    it('debe abrir el dialogo nativo en el DOM', () => {
      // `showModal()` no existe en el DOM de prueba si el `@if` no renderizo el
      // elemento; verificar `open` confirma que el `effect` llego a ejecutarlo.
      expect(componente.dialogo().nativeElement.open).toBe(true);
    });
  });

  describe('tablero Kanban', () => {
    it('debe mostrar las tres columnas del flujo, en orden (AC-62)', () => {
      responderArranque(CATALOGOS_013, TICKETS_013);

      const columnas = componente.columnas();
      expect(columnas.map((columna) => columna.clave)).toEqual([
        'EnRevision',
        'EnCurso',
        'Terminados',
      ]);
      expect(columnas.map((columna) => columna.estado)).toEqual([
        'EnRevision',
        'EnCurso',
        'Terminados',
      ]);
      expect(columnas.map((columna) => columna.etiqueta)).toEqual([
        'En Revisión',
        'En Curso',
        'Terminados',
      ]);
      // La columna agrupada declara los estados terminales del catálogo.
      expect(columnas[2].estado_ids).toEqual([3, 4]);

      // `EnCurso` agrupa sus dos tickets del fixture.
      const enCurso = columnas.find((columna) => columna.clave === 'EnCurso')!;
      expect(enCurso.estado_ids).toEqual([2]);
      expect(enCurso.tarjetas.length).toBe(2);
    });

    it('el contenedor del tablero usa una rejilla de tres columnas y no de cuatro (regresión visual)', () => {
      responderArranque();

      const tablero: HTMLElement | null = fixture.nativeElement.querySelector(
        '[data-testid="tablero-pedidos"]'
      );
      expect(tablero).not.toBeNull();
      expect(tablero!.classList.contains('grid-cols-1')).toBe(true);
      expect(tablero!.classList.contains('md:grid-cols-3')).toBe(true);
      expect(tablero!.classList.contains('md:grid-cols-4')).toBe(false);
    });

    it('debe agrupar cada ticket en la columna de su estado', () => {
      responderArranque();

      const columnas = componente.columnas();
      const enRevision = columnas.find((columna) => columna.clave === 'EnRevision')!;
      const enCurso = columnas.find((columna) => columna.clave === 'EnCurso')!;

      expect(enRevision.estado_ids).toEqual([1]);
      expect(enCurso.estado_ids).toEqual([2]);
      expect(enRevision.tarjetas.map((tarjeta) => tarjeta.ticket.ticket_id).sort()).toEqual([
        1, 2,
      ]);
      expect(enCurso.tarjetas.map((tarjeta) => tarjeta.ticket.ticket_id).sort()).toEqual([
        3, 4,
      ]);
    });

    it('debe ordenar por fecha de creacion DESC y, en empate, por ticket_id DESC', () => {
      responderArranque();

      const columnas = componente.columnas();

      // Estado 1: fechas distintas -> el 2 (03-10) va antes que el 1 (01-10).
      const enRevision = columnas.find((columna) => columna.clave === 'EnRevision')!;
      expect(enRevision.tarjetas.map((tarjeta) => tarjeta.ticket.ticket_id)).toEqual([2, 1]);

      // Estado 2: misma fecha -> desempata por ticket_id descendente -> 4 antes que 3.
      const enCurso = columnas.find((columna) => columna.clave === 'EnCurso')!;
      expect(enCurso.tarjetas.map((tarjeta) => tarjeta.ticket.ticket_id)).toEqual([4, 3]);
    });

    it('debe resolver asunto, prioridad, solicitante y fechas en la tarjeta', () => {
      responderArranque();

      const tarjetas = componente
        .columnas()
        .flatMap((columna) => columna.tarjetas);

      const conCierre = tarjetas.find((tarjeta) => tarjeta.ticket.ticket_id === 4)!;
      expect(conCierre.asunto).toBe('Grapas');
      expect(conCierre.prioridad).toBe('Media');
      expect(conCierre.clasePrioridad).toContain('bg-');
      expect(conCierre.solicitante).toBe('Fernandez, Camila · Direccion');
      expect(conCierre.fechaCreacion).toBe(FECHA_EMPATE);
      expect(conCierre.fechaCierre).toBe(FECHA_CIERRE);

      const sinCierre = tarjetas.find((tarjeta) => tarjeta.ticket.ticket_id === 1)!;
      expect(sinCierre.asunto).toBe('Falta de papel');
      expect(sinCierre.prioridad).toBe('Alta');
      expect(sinCierre.solicitante).toBe('Contreras, Isabel · Docencia');
      expect(sinCierre.fechaCreacion).toBe('2026-10-01T10:00:00');
      expect(sinCierre.fechaCierre).toBeNull();

      // Sin read model en el fixture, la etiqueta cae al nombre canónico del
      // estado y los responsables a «Sin gestión registrada» (fallbacks de
      // AC-37/AC-40).
      expect(sinCierre.estadoCanonico).toBe('EnRevision');
      expect(sinCierre.etiquetaProceso).toBe('En Revisión');
      expect(sinCierre.explicacionProceso).toBe('');
      expect(sinCierre.gestorBodeguero).toBe('Sin gestión registrada');
      expect(sinCierre.tieneGestorBodeguero).toBe(false);
      expect(sinCierre.gestorAdministrador).toBe('Sin gestión registrada');
      expect(sinCierre.tieneGestorAdministrador).toBe(false);
    });

    it('debe tratar un catalogo de estados vacio como error visible', () => {
      responderArranque({ ...CATALOGOS, estados: [] });

      expect(componente.cargandoTablero()).toBe(false);
      expect(componente.errorTablero()).toBeTruthy();
      expect(componente.columnas().length).toBe(0);
    });
  });

  /**
   * D-14 / AC-24 (013): el tablero es de solo lectura. Deroganse en la capa de
   * UI los AC-9, AC-10, AC-12, AC-19 y AC-20 de la 004 (transiciones por
   * botón en el tablero y su feedback): cada tarjeta completa es un enlace que
   * abre la vista de detalle, donde vive todo el ciclo de vida. Aqui se
   * verifica tanto el comportamiento nuevo como la **ausencia** de la logica
   * de transiciones que la 004 exibia.
   */
  describe('tablero de solo lectura (D-14, AC-24)', () => {
    /** Busca una tarjeta por el id de su ticket, aplanando las columnas. */
    function tarjetaDe(ticketId: number) {
      return componente
        .columnas()
        .flatMap((columna) => columna.tarjetas)
        .find((tarjeta) => tarjeta.ticket.ticket_id === ticketId);
    }

    /** Las tarjetas-enlace que el DOM pinta, una por tarjeta. */
    function tarjetasEnlazadas() {
      return fixture.nativeElement.querySelectorAll(
        'a[href^="/tickets/"]'
      ) as NodeListOf<HTMLAnchorElement>;
    }

    beforeEach(() => responderArranque(CATALOGOS_013, TICKETS_013));

    it('ofrece exactamente una tarjeta-enlace por ticket, sin controles de transición', () => {
      // Una por tarjeta, sin importar su estado.
      expect(tarjetasEnlazadas().length).toBe(TICKETS_013.length);

      // Ni botones de avanzar/retroceder ni su texto en el tablero.
      expect(
        fixture.nativeElement.querySelector('button[aria-label^="Avanzar ticket"]')
      ).toBeNull();
      expect(
        fixture.nativeElement.querySelector('button[aria-label^="Retroceder ticket"]')
      ).toBeNull();
      const texto = fixture.nativeElement.textContent ?? '';
      expect(texto).not.toContain('Avanzar');
      expect(texto).not.toContain('Retroceder');
      // El botón «Gestionar» desapareció: la tarjeta entera es el enlace.
      expect(texto).not.toContain('Gestionar');

      // Ningún `PATCH /estado` sale del tablero: la única red del arranque fue
      // catálogos + lista.
      httpMock.expectNone(RUTA_ESTADO(1));
      httpMock.expectNone(RUTA_ESTADO(6));
    });

    it('ofrece la tarjeta-enlace también en la columna terminal Terminados', () => {
      expect(tarjetaDe(5)).toBeTruthy(); // Cerrado → «Retirado»
      expect(tarjetaDe(6)).toBeTruthy(); // Anulado → «Rechazado»
      expect(tarjetaDe(7)).toBeTruthy(); // Cerrado → «Entregado»

      expect(
        fixture.nativeElement.querySelector('a[href="/tickets/5"]')
      ).not.toBeNull();
      expect(
        fixture.nativeElement.querySelector('a[href="/tickets/6"]')
      ).not.toBeNull();
      expect(
        fixture.nativeElement.querySelector('a[href="/tickets/7"]')
      ).not.toBeNull();
    });

    it('no conserva lógica de transición en el componente ni en la tarjeta (sin código muerto)', () => {
      // Nada de la UI de movimientos de la 004 sobrevive en la clase.
      for (const nombre of [
        'mover',
        'moverSiguiente',
        'moverAnterior',
        'errorMovimiento',
        'enProceso',
        'puedeGestionarKanban',
        'idEstadoEnCurso',
      ]) {
        expect(nombre in componente).withContext(nombre).toBe(false);
      }

      // Ni en la tarjeta, que ya no resuelve controles de mutación.
      const tarjeta = tarjetaDe(1)!;
      for (const nombre of [
        'puedeAvanzar',
        'puedeRetroceder',
        'estadoSiguienteId',
        'estadoAnteriorId',
        'enProceso',
      ]) {
        expect(nombre in tarjeta).withContext(nombre).toBe(false);
      }
    });

    it('la tarjeta navega a la ruta de detalle del ticket', () => {
      const router = TestBed.inject(Router);
      const navegacion = spyOn(router, 'navigateByUrl').and.returnValue(
        Promise.resolve(true)
      );

      const enlace = fixture.nativeElement.querySelector(
        'a[href="/tickets/1"]'
      ) as HTMLAnchorElement;
      expect(enlace).not.toBeNull();
      // La ruta hija `tickets/:ticketId` del T10.
      expect(enlace.getAttribute('href')).toBe('/tickets/1');

      enlace.click();

      // El click entra al Router (no a una navegación del navegador) y su
      // destino es la ruta de detalle del ticket.
      expect(navegacion).toHaveBeenCalledTimes(1);
      const destino = navegacion.calls.mostRecent().args[0] as UrlTree;
      expect(router.serializeUrl(destino)).toBe('/tickets/1');
      // La navegación no consulta nada: el detalle carga en su propio componente.
      expect(httpMock.match(() => true).length).toBe(0);
    });

    it('no pinta el banner de «solo consulta» de la 004 (derogado con D-14)', () => {
      // El tablero ya no muta para nadie: no hay controles de transición que
      // ocultar. La única pieza condicionada al rol es el alta de pedidos
      // (enmienda 007, 26/Nov/2026), no el Kanban.
      expect(fixture.nativeElement.textContent).not.toContain('Vista de solo consulta');
      expect(
        fixture.nativeElement.querySelector('button[aria-label^="Avanzar ticket"]')
      ).toBeNull();
      expect(
        fixture.nativeElement.querySelector('button[aria-label^="Retroceder ticket"]')
      ).toBeNull();
    });

    it('hace exactamente dos peticiones al arranque y ninguna por tarjeta (sin N+1)', () => {
      // `responderArranque` ya descargo catálogos y lista: el render de las
      // cuatro columnas con siete tarjetas no añade peticiones…
      expect(tarjetasEnlazadas().length).toBe(TICKETS_013.length);

      // …ni los filtros, que son de cliente sobre el conjunto cargado…
      componente.cambiarPrioridad('1');
      fixture.detectChanges();
      componente.actualizarBusqueda('papel');
      fixture.detectChanges();

      // …ni la navegación al detalle.
      (fixture.nativeElement.querySelector(
        'a[href="/tickets/3"]'
      ) as HTMLAnchorElement).click();
      fixture.detectChanges();

      expect(httpMock.match(() => true).length).toBe(0);
    });
  });

  /**
   * D-24 / AC-41 (ampliación 25/Nov/2026): el tablero conserva las columnas
   * operativas y agrupa `Cerrado` y `Anulado` en una única columna terminal
   * «Terminados», sin columna `Anulado` separada. La agrupación se resuelve por
   * nombre normalizado del catálogo, nunca por ids fijos.
   */
  describe('columna Terminados (D-24, AC-41)', () => {
    it('agrupa Cerrado y Anulado en una sola columna y suma el contador', () => {
      responderArranque(CATALOGOS_013, TICKETS_013);

      const columnas = componente.columnas();
      expect(columnas.map((columna) => columna.estado)).toEqual([
        'EnRevision',
        'EnCurso',
        'Terminados',
      ]);
      // Ninguna columna lleva el nombre del terminal negativo.
      expect(columnas.some((columna) => columna.estado === 'Anulado')).toBe(false);

      const terminados = columnas.find((columna) => columna.clave === 'Terminados')!;
      expect(terminados.estado_ids).toEqual([3, 4]);
      expect(
        terminados.tarjetas.map((tarjeta) => tarjeta.ticket.ticket_id).sort()
      ).toEqual([5, 6, 7]);
      // El contador de la columna suma ambos estados (Cerrado 5 y 7 + Anulado 6).
      expect(terminados.tarjetas.length).toBe(3);
    });

    it('cada tarjeta terminal muestra su etiqueta de proceso, no solo el color', () => {
      responderArranque(CATALOGOS_013, TICKETS_013);

      const terminados = componente
        .columnas()
        .find((columna) => columna.clave === 'Terminados')!;
      const etiquetas = new Map(
        terminados.tarjetas.map((tarjeta) => [
          tarjeta.ticket.ticket_id,
          tarjeta.etiquetaProceso,
        ])
      );
      expect(etiquetas.get(5)).toBe('Retirado');
      expect(etiquetas.get(7)).toBe('Entregado');
      expect(etiquetas.get(6)).toBe('Rechazado');

      const texto = fixture.nativeElement.textContent ?? '';
      expect(texto).toContain('Retirado');
      expect(texto).toContain('Entregado');
      expect(texto).toContain('Rechazado');
    });

    it('un ticket anulado queda solo en Terminados y conserva fecha_cierre nula', () => {
      responderArranque(CATALOGOS_013, TICKETS_013);

      const conElTicket = componente
        .columnas()
        .filter((columna) =>
          columna.tarjetas.some((tarjeta) => tarjeta.ticket.ticket_id === 6)
        );

      expect(conElTicket.length).toBe(1);
      expect(conElTicket[0].clave).toBe('Terminados');
      const anulado = conElTicket[0].tarjetas.find(
        (tarjeta) => tarjeta.ticket.ticket_id === 6
      )!;
      // `fecha_cierre` nula en el anulado (D-5): la tarjeta no pinta cierre.
      expect(anulado.fechaCierre).toBeNull();
      expect(anulado.estadoCanonico).toBe('Anulado');
    });

    it('no inventa Terminados si el catálogo no trae Cerrado ni Anulado', () => {
      const sinTerminales: CatalogosTicket = {
        ...CATALOGOS_013,
        estados: CATALOGOS_013.estados.filter(
          (estado) => estado.nombre !== 'Cerrado' && estado.nombre !== 'Anulado'
        ),
      };
      responderArranque(sinTerminales, []);

      expect(componente.columnas().map((columna) => columna.clave)).toEqual([
        'EnRevision',
        'EnCurso',
      ]);
    });

    it('agrupa por nombre normalizado aunque venga en otras mayúsculas', () => {
      // Catálogo hostil: `cerrado` y `ANULADO` con ids no canónicos.
      const hostil: CatalogosTicket = {
        ...CATALOGOS_013,
        estados: [
          { estado_id: 10, nombre: 'cerrado', descripcion: 'Minúsculas' },
          ...CATALOGOS_013.estados.filter(
            (estado) => estado.nombre !== 'Cerrado' && estado.nombre !== 'Anulado'
          ),
          { estado_id: 11, nombre: 'ANULADO', descripcion: 'Mayúsculas' },
        ],
      };
      responderArranque(hostil, []);

      const terminados = componente
        .columnas()
        .filter((columna) => columna.clave === 'Terminados');
      expect(terminados.length).toBe(1);
      expect([...terminados[0].estado_ids].sort()).toEqual([10, 11]);
    });
  });

  /**
   * §9.8 (AC-37/AC-40/AC-41): la tarjeta expone la etiqueta de proceso como
   * texto visible, la frase corta de forma accesible y los dos responsables del
   * historial, con «Sin gestión registrada» cuando falta alguno. Sigue siendo
   * un enlace al detalle sin controles de mutación.
   */
  describe('read model de la tarjeta (AC-37, AC-40, AC-41)', () => {
    /** Busca una tarjeta por el id de su ticket, aplanando las columnas. */
    function tarjetaDe(ticketId: number) {
      return componente
        .columnas()
        .flatMap((columna) => columna.tarjetas)
        .find((tarjeta) => tarjeta.ticket.ticket_id === ticketId)!;
    }

    beforeEach(() => responderArranque(CATALOGOS_013, TICKETS_013));

    it('resuelve etiqueta, frase y los dos responsables del read model', () => {
      const tarjeta = tarjetaDe(5);

      expect(tarjeta.estadoCanonico).toBe('Cerrado');
      expect(tarjeta.etiquetaProceso).toBe('Retirado');
      expect(tarjeta.explicacionProceso).toBe(
        'Retirado: pendiente de confirmación de entrega.'
      );
      expect(tarjeta.gestorBodeguero).toBe('Illanes, Luis');
      expect(tarjeta.tieneGestorBodeguero).toBe(true);
      expect(tarjeta.gestorAdministrador).toBe('Gonzalez, Cristian');
      expect(tarjeta.tieneGestorAdministrador).toBe(true);
    });

    it('muestra etiqueta, frase y responsables como texto visible (sin hover)', () => {
      const enlace = fixture.nativeElement.querySelector(
        'a[href="/tickets/5"]'
      ) as HTMLAnchorElement;
      const texto = (enlace.textContent ?? '').replace(/\s+/g, ' ');

      expect(texto).toContain('Retirado');
      expect(texto).toContain('Retirado: pendiente de confirmación de entrega.');
      expect(texto).toContain('Último Bodeguero:');
      expect(texto).toContain('Illanes, Luis');
      expect(texto).toContain('Último Administrador:');
      expect(texto).toContain('Gonzalez, Cristian');
    });

    it('sin responsable cae a «Sin gestión registrada» con — visible', () => {
      const tarjeta = tarjetaDe(7);
      expect(tarjeta.gestorBodeguero).toBe('Illanes, Luis');
      expect(tarjeta.gestorAdministrador).toBe('Sin gestión registrada');
      expect(tarjeta.tieneGestorAdministrador).toBe(false);

      const enlace = fixture.nativeElement.querySelector(
        'a[href="/tickets/7"]'
      ) as HTMLAnchorElement;
      const texto = (enlace.textContent ?? '').replace(/\s+/g, ' ');
      expect(texto).toContain('Último Administrador:');
      expect(texto).toContain('—');
      // El texto accesible acompaña al guion visual.
      expect(texto).toContain('Sin gestión registrada');
    });

    it('el aria-label incluye estado canónico, etiqueta y responsables', () => {
      const enlace = fixture.nativeElement.querySelector(
        'a[href="/tickets/5"]'
      ) as HTMLAnchorElement;
      const etiqueta = enlace.getAttribute('aria-label') ?? '';

      expect(etiqueta).toContain('Cerrado');
      expect(etiqueta).toContain('Retirado');
      expect(etiqueta).toContain('Illanes, Luis');
      expect(etiqueta).toContain('Gonzalez, Cristian');

      // La tarjeta sigue siendo un enlace, sin controles de mutación.
      expect(enlace.tagName).toBe('A');
      expect(enlace.querySelector('button, select, input, textarea')).toBeNull();
    });
  });

  /**
   * Enmienda 26/Nov/2026 (D-35/AC-51): el alta nace siempre en `EnRevision`,
   * resuelto por nombre canónico (no por la primera entrada del catálogo) y
   * mostrado como dato **fijo** (sin selector ni cambio por UI). El backend
   * responde 409 si llegara cualquier otro estado.
   */
  describe('alta con estado inicial fijo en EnRevision (AC-51)', () => {
    it('resuelve EnRevision por nombre y lo fija en el formulario', () => {
      abrirConCatalogos(CATALOGOS_013);

      expect(componente.estadoEnRevision()?.nombre).toBe('EnRevision');
      expect(componente.estadoInicial()).toBe(1);
      expect(componente.formulario.controls.estado_id.value).toBe(1);
    });

    it('muestra el estado como dato fijo y no ofrece selector de estado', () => {
      abrirConCatalogos(CATALOGOS_013);

      expect(
        fixture.nativeElement.querySelector('dialog select[formcontrolname="estado_id"]')
      ).toBeNull();

      const texto = (fixture.nativeElement.querySelector('dialog')?.textContent ?? '')
        .replace(/\s+/g, ' ');
      expect(texto).toContain('En Revisión');
      expect(texto).toContain('Fijo');
      expect(texto).toContain('no se puede cambiar');
      expect(texto).not.toContain('Editable para la demostración');
    });

    it('resuelve EnRevision por nombre aunque no sea el primer estado del catálogo', () => {
      // Catálogo hostil: `EnCurso` primero y `EnRevision` (id 7) en medio.
      const catalogoHostil: CatalogosTicket = {
        ...CATALOGOS_013,
        estados: [
          { estado_id: 8, nombre: 'EnCurso', descripcion: 'Primero' },
          { estado_id: 7, nombre: 'EnRevision', descripcion: 'No primero' },
          { estado_id: 9, nombre: 'anulado', descripcion: 'Terminal' },
        ],
      };
      abrirConCatalogos(catalogoHostil);

      expect(componente.nombreEstadoInicial()).toBe('En Revisión');
      expect(componente.estadoInicial()).toBe(7);
      expect(componente.formulario.controls.estado_id.value).toBe(7);
    });

    it('sin EnRevision en el catálogo bloquea el alta y lo avisa', () => {
      const catalogoSinRevision: CatalogosTicket = {
        ...CATALOGOS_013,
        estados: CATALOGOS_013.estados.filter(
          (estado) => estado.nombre !== 'EnRevision'
        ),
      };
      abrirConCatalogos(catalogoSinRevision);

      expect(componente.estadoInicial()).toBeNull();
      expect(componente.formulario.controls.estado_id.value).toBeNull();

      const texto = (fixture.nativeElement.querySelector('dialog')?.textContent ?? '')
        .replace(/\s+/g, ' ');
      expect(texto).toContain('estado «En revisión»');

      // El envío no sale: el control obligatorio quedó vacío (fail-closed).
      componente.formulario.controls.asunto.setValue('Sin estado inicial');
      componente.detalles.at(0).controls.producto_id.setValue(1);
      componente.enviar();
      expect(httpMock.match(RUTA_TICKETS).length).toBe(0);
    });

    it('resuelve EnRevision por nombre aunque Anulado venga primero', () => {
      // Catálogo degenerado: `anulado` en minúsculas y **primero** del arreglo.
      const catalogoAnuladoPrimero: CatalogosTicket = {
        ...CATALOGOS_013,
        estados: [
          { estado_id: 9, nombre: 'anulado', descripcion: 'Minuscula y primero' },
          ...CATALOGOS_013.estados.filter((estado) => estado.nombre !== 'Anulado'),
        ],
      };
      abrirConCatalogos(catalogoAnuladoPrimero);

      expect(componente.estadoInicial()).toBe(1);
    });
  });

  /**
   * Enmienda post-cierre 05/Nov/2026 (AC-27): la prioridad arranca en `Media`
   * (resuelta por nombre canónico) y sigue siendo cambiable; tras un alta
   * exitosa el formulario vuelve a los valores por defecto.
   */
  describe('prioridad Media predeterminada (AC-27)', () => {
    it('el selector del modal muestra Media seleccionada y habilitada', () => {
      abrirConCatalogos();

      const select = fixture.nativeElement.querySelector(
        'dialog select[formcontrolname="prioridad_id"]'
      ) as HTMLSelectElement;
      expect(select).not.toBeNull();
      expect(select.disabled).toBe(false);
      expect(select.selectedOptions[0]?.textContent?.trim()).toBe('Media');
    });

    it('cambiarla a Alta se refleja en el POST', () => {
      abrirConCatalogos();
      completarFormulario(); // fija prioridad 1 (Alta)
      componente.enviar();

      const peticion = httpMock.expectOne(RUTA_TICKETS);
      expect(peticion.request.body.prioridad_id).toBe(1);
      peticion.flush(ticketRespuesta(42));
    });

    it('vuelve a Media y a EnRevision después de crear', () => {
      abrirConCatalogos();
      completarFormulario();
      componente.enviar();
      httpMock.expectOne(RUTA_TICKETS).flush(ticketRespuesta(42));

      expect(componente.formulario.controls.prioridad_id.value).toBe(2);
      expect(componente.formulario.controls.estado_id.value).toBe(1);
      expect(componente.formulario.controls.prioridad_id.touched).toBe(false);
    });
  });

  /**
   * Feature 014, D-7/AC-4/AC-9: los selectores de alta no ofrecen productos
   * inactivos. `GET /tickets/catalogos` ya los excluye en servidor; el filtro
   * del componente es la salvaguarda de UI y aquí se hace explícita con un
   * catálogo degenerado que sí los incluyera.
   */
  describe('alta sin productos inactivos (AC-4, AC-9)', () => {
    const CATALOGOS_CON_INACTIVO: CatalogosTicket = {
      ...CATALOGOS_013,
      productos: [
        ...CATALOGOS_013.productos,
        {
          producto_id: 3,
          nombre: 'Guillotina retirada',
          unidad_medida: 'UNIDAD',
          categoria_nombre: 'Papelería',
          stock_total: 0,
          es_critico: false,
          activo: false,
        },
      ],
    };

    it('excluye los productos inactivos del catálogo que consume el alta', () => {
      abrirConCatalogos(CATALOGOS_CON_INACTIVO);

      expect(componente.productos().map((producto) => producto.producto_id)).toEqual([1, 2]);
    });

    it('el selector de producto del modal no ofrece el inactivo', () => {
      abrirConCatalogos(CATALOGOS_CON_INACTIVO);

      const opciones = Array.from(
        fixture.nativeElement.querySelectorAll(
          'dialog select[formcontrolname="producto_id"] option',
        ) as NodeListOf<HTMLOptionElement>,
      );
      // Marcador "Selecciona un producto" + los dos activos.
      expect(opciones.length).toBe(3);
      const textos = opciones.map((opcion) => (opcion.textContent ?? '').trim());
      expect(textos.some((texto) => texto.includes('Guillotina retirada'))).toBe(false);
    });

    it('conserva los productos activos cuando el catálogo no declara el estado', () => {
      // El contrato vigente no envía `activo`: ausente equivale a disponible.
      abrirConCatalogos(CATALOGOS_013);

      expect(componente.productos().length).toBe(CATALOGOS_013.productos.length);
    });
  });

  describe('filtros del tablero', () => {
    /** Todos los tickets que el tablero pinta, aplanando las columnas. */
    function tarjetasVisibles() {
      return componente.columnas().flatMap((columna) => columna.tarjetas);
    }

    beforeEach(() => responderArranque(CATALOGOS, TICKETS_FILTROS));

    it('debe arrancar en "todas" y filtrar por prioridad (AC-6)', () => {
      expect(componente.filtroPrioridad()).toBeNull();
      expect(tarjetasVisibles().length).toBe(TICKETS_FILTROS.length);

      componente.cambiarPrioridad('1');
      fixture.detectChanges();

      expect(componente.filtroPrioridad()).toBe(1);
      const visibles = tarjetasVisibles();
      expect(visibles.length).toBe(3);
      expect(visibles.every((tarjeta) => tarjeta.ticket.prioridad_id === 1)).toBe(true);

      componente.cambiarPrioridad('');
      fixture.detectChanges();

      expect(componente.filtroPrioridad()).toBeNull();
      expect(tarjetasVisibles().length).toBe(TICKETS_FILTROS.length);
    });

    it('debe contar las tarjetas despues de filtrar, no el total cargado (AC-3)', () => {
      componente.cambiarPrioridad('2');
      fixture.detectChanges();

      const columnaRevision = componente
        .columnas()
        .find((c) => c.clave === 'EnRevision')!;
      const columnaCurso = componente
        .columnas()
        .find((c) => c.clave === 'EnCurso')!;

      // Cargados: EnRevision 3 y EnCurso 3. Filtrados por prioridad 2: 2 y 1.
      expect(columnaRevision.tarjetas.length).toBe(2);
      expect(columnaCurso.tarjetas.length).toBe(1);

      const suma = componente
        .columnas()
        .reduce((total, columna) => total + columna.tarjetas.length, 0);
      expect(suma).toBe(3);
      expect(suma).toBeLessThan(TICKETS_FILTROS.length);
    });

    it('debe buscar sin distinguir mayusculas ni acentos (AC-7)', () => {
      componente.busqueda.set('reposicion');
      fixture.detectChanges();
      expect(
        tarjetasVisibles()
          .map((tarjeta) => tarjeta.ticket.ticket_id)
          .sort()
      ).toEqual([1, 5]);

      // Con el acento en la consulta tambien encuentra.
      componente.busqueda.set('REPOSICIÓN');
      fixture.detectChanges();
      expect(
        tarjetasVisibles()
          .map((tarjeta) => tarjeta.ticket.ticket_id)
          .sort()
      ).toEqual([1, 5]);

      componente.busqueda.set('TÓNER');
      fixture.detectChanges();
      expect(
        tarjetasVisibles().map((tarjeta) => tarjeta.ticket.ticket_id)
      ).toEqual([1]);
    });

    it('debe tratar "%" y "_" como texto literal, no comodines (AC-7)', () => {
      componente.busqueda.set('%');
      fixture.detectChanges();
      expect(
        tarjetasVisibles().map((tarjeta) => tarjeta.ticket.ticket_id)
      ).toEqual([3]);

      componente.busqueda.set('_');
      fixture.detectChanges();
      expect(
        tarjetasVisibles().map((tarjeta) => tarjeta.ticket.ticket_id)
      ).toEqual([4]);
    });

    it('debe ignorar una busqueda vacia o de solo espacios (AC-7)', () => {
      componente.busqueda.set('papel');
      fixture.detectChanges();
      expect(tarjetasVisibles().length).toBe(2);

      componente.actualizarBusqueda('   ');
      fixture.detectChanges();

      expect(componente.hayFiltros()).toBe(false);
      expect(tarjetasVisibles().length).toBe(TICKETS_FILTROS.length);
    });

    it('debe combinar prioridad y busqueda en interseccion (AC-7, D-6)', () => {
      componente.busqueda.set('papel');
      fixture.detectChanges();
      // Sin prioridad: el ticket 3 (prioridad 1) y el 6 (prioridad 2).
      expect(
        tarjetasVisibles()
          .map((tarjeta) => tarjeta.ticket.ticket_id)
          .sort()
      ).toEqual([3, 6]);

      componente.filtroPrioridad.set(1);
      fixture.detectChanges();
      expect(
        tarjetasVisibles().map((tarjeta) => tarjeta.ticket.ticket_id)
      ).toEqual([3]);
    });

    it('debe diferenciar el vacio por filtros del vacio normal (AC-5)', () => {
      // Sin filtros: la columna terminal Terminados esta vacia.
      expect(componente.hayFiltros()).toBe(false);
      expect(fixture.nativeElement.textContent).toContain('Sin pedidos en esta columna');

      componente.busqueda.set('zzzz');
      fixture.detectChanges();

      expect(componente.errorTablero()).toBeNull();
      expect(componente.hayFiltros()).toBe(true);
      expect(tarjetasVisibles().length).toBe(0);
      expect(fixture.nativeElement.textContent).toContain(
        'Ningún pedido coincide con los filtros'
      );
    });
  });

  describe('alta reflejada en el tablero', () => {
    /** Busca una tarjeta por el id de su ticket, aplanando las columnas. */
    function tarjetaDe(ticketId: number) {
      return componente
        .columnas()
        .flatMap((columna) => columna.tarjetas)
        .find((tarjeta) => tarjeta.ticket.ticket_id === ticketId);
    }

    /** La columna que agrupa un estado del catálogo. */
    function columna(estadoId: number) {
      return componente
        .columnas()
        .find((c) => c.estado_ids.includes(estadoId))!;
    }

    it('el ticket creado aparece en el tablero sin recargar', () => {
      abrirConCatalogos();

      completarFormulario();
      componente.enviar();

      httpMock.expectOne(RUTA_TICKETS).flush(ticketRespuesta(42));
      fixture.detectChanges();

      expect(componente.ticketCreado()).toBe(42);
      expect(componente.tickets().some((t) => t.ticket_id === 42)).toBe(true);
      expect(tarjetaDe(42)).toBeTruthy();
      expect(columna(1).tarjetas.some((t) => t.ticket.ticket_id === 42)).toBe(true);
      // Sin reconsulta: el alta se refleja con la respuesta del POST.
      httpMock.expectNone(RUTA_TICKETS);
    });

    it('la tarjeta del pedido recién creado muestra «En revisión» (T31)', () => {
      // El backend ya publica el read model en el `201` (corrección T31): la
      // tarjeta insertada no puede caer al nombre canónico hasta recargar.
      abrirConCatalogos();

      completarFormulario();
      componente.enviar();

      httpMock.expectOne(RUTA_TICKETS).flush(ticketRespuestaConReadModel(42));
      fixture.detectChanges();

      const tarjeta = tarjetaDe(42)!;
      expect(tarjeta.estadoCanonico).toBe('EnRevision');
      expect(tarjeta.etiquetaProceso).toBe('En revisión');
      expect(tarjeta.etiquetaProceso).not.toBe(tarjeta.estadoCanonico);
      expect(tarjeta.descripcionAccesible).toContain(
        'Etapa del proceso: En revisión'
      );
      expect(fixture.nativeElement.textContent).toContain('En revisión');
      // Sigue sin reconsultar el listado.
      httpMock.expectNone(RUTA_TICKETS);
    });

    it('el ticket creado no aparece si los filtros no lo admiten (D-6)', () => {
      abrirConCatalogos();

      componente.cambiarPrioridad('2');
      fixture.detectChanges();

      completarFormulario();
      componente.enviar();

      httpMock.expectOne(RUTA_TICKETS).flush(ticketRespuesta(42, 1));
      fixture.detectChanges();

      // Esta cargado en el conjunto...
      expect(componente.tickets().some((t) => t.ticket_id === 42)).toBe(true);
      // ...pero el filtro de prioridad 2 lo excluye de todas las columnas.
      expect(tarjetaDe(42)).toBeUndefined();
      expect(
        componente.columnas().some((columna) =>
          columna.tarjetas.some((t) => t.ticket.ticket_id === 42)
        )
      ).toBe(false);
    });
  });

  describe('periodo y orden del tablero (AC-28…AC-30)', () => {
    beforeEach(() => {
      jasmine.clock().install();
      jasmine.clock().mockDate(AHORA_TABLERO);
    });

    afterEach(() => {
      jasmine.clock().uninstall();
    });

    function tarjetasVisibles() {
      return componente.columnas().flatMap((columna) => columna.tarjetas);
    }

    function idsVisibles(): number[] {
      return tarjetasVisibles().map((tarjeta) => tarjeta.ticket.ticket_id);
    }

    function idsDe(clave: string): number[] {
      return (
        componente
          .columnas()
          .find((columna) => columna.clave === clave)
          ?.tarjetas.map((tarjeta) => tarjeta.ticket.ticket_id) ?? []
      );
    }

    function selectorPeriodo(): HTMLSelectElement {
      return fixture.nativeElement.querySelector(
        '[data-testid="filtro-periodo"]'
      ) as HTMLSelectElement;
    }

    function selectorOrden(): HTMLSelectElement {
      return fixture.nativeElement.querySelector(
        '[data-testid="filtro-orden"]'
      ) as HTMLSelectElement;
    }

    function cargarPeriodo() {
      responderArranque(CATALOGOS_RETIRO, TICKETS_PERIODO);
    }

    function cambiarPeriodo(periodo: PeriodoTablero) {
      componente.cambiarPeriodo(periodo);
      fixture.detectChanges();
    }

    function cambiarOrden(orden: OrdenTablero) {
      componente.cambiarOrden(orden);
      fixture.detectChanges();
    }

    it('inicioDePeriodo devuelve la medianoche local y el lunes de la semana', () => {
      cargarPeriodo();

      expect(inicioDePeriodo('todo', AHORA_TABLERO)).toBeNull();
      expect(inicioDePeriodo('hoy', AHORA_TABLERO)).toEqual(new Date(2026, 10, 28));
      expect(inicioDePeriodo('semana', AHORA_TABLERO)).toEqual(new Date(2026, 10, 23));
      expect(inicioDePeriodo('mes', AHORA_TABLERO)).toEqual(new Date(2026, 10, 1));
      expect(inicioDePeriodo('anio', AHORA_TABLERO)).toEqual(new Date(2026, 0, 1));
    });

    it('inicioDePeriodo lleva el domingo y el cruce de mes al lunes anterior', () => {
      cargarPeriodo();

      expect(inicioDePeriodo('semana', new Date(2026, 10, 29, 12, 0, 0))).toEqual(
        new Date(2026, 10, 23)
      );
      expect(inicioDePeriodo('semana', new Date(2026, 11, 1, 12, 0, 0))).toEqual(
        new Date(2026, 10, 30)
      );
    });

    it('debe arrancar en «Todo el tiempo» y no recortar el conjunto (AC-28)', () => {
      cargarPeriodo();

      expect(componente.filtroPeriodo()).toBe('todo');
      expect(idsVisibles().length).toBe(5);
      expect(selectorPeriodo().value).toBe('todo');
    });

    it('debe recortar por el inicio local de hoy, semana, mes y año (AC-28)', () => {
      cargarPeriodo();

      const casos: Array<[PeriodoTablero, number[]]> = [
        ['hoy', [101]],
        ['semana', [101, 102]],
        ['mes', [101, 102, 103]],
        ['anio', [101, 102, 103, 104]],
      ];

      for (const [periodo, esperados] of casos) {
        cambiarPeriodo(periodo);
        expect(idsVisibles().sort((a, b) => a - b))
          .withContext(periodo)
          .toEqual(esperados);
      }
    });

    it('debe incluir el borde exacto y excluir el milisegundo anterior (AC-28)', () => {
      const bordeHoy = new Date(2026, 10, 28);
      const bordeSemana = new Date(2026, 10, 23);
      const bordeMes = new Date(2026, 10, 1);
      const bordeAnio = new Date(2026, 0, 1);
      const tickets = [
        ticketPeriodo(301, 1, fechaIsoLocal(bordeHoy), 1, 'Hoy borde'),
        ticketPeriodo(
          302,
          1,
          fechaIsoLocal(new Date(bordeHoy.getTime() - 1)),
          1,
          'Hoy anterior'
        ),
        ticketPeriodo(303, 1, fechaIsoLocal(bordeSemana), 1, 'Semana borde'),
        ticketPeriodo(
          304,
          1,
          fechaIsoLocal(new Date(bordeSemana.getTime() - 1)),
          1,
          'Semana anterior'
        ),
        ticketPeriodo(305, 1, fechaIsoLocal(bordeMes), 1, 'Mes borde'),
        ticketPeriodo(
          306,
          1,
          fechaIsoLocal(new Date(bordeMes.getTime() - 1)),
          1,
          'Mes anterior'
        ),
        ticketPeriodo(307, 1, fechaIsoLocal(bordeAnio), 1, 'Año borde'),
        ticketPeriodo(
          308,
          1,
          fechaIsoLocal(new Date(bordeAnio.getTime() - 1)),
          1,
          'Año anterior'
        ),
      ];
      responderArranque(CATALOGOS_RETIRO, tickets);

      const pares: Array<[PeriodoTablero, number, number]> = [
        ['hoy', 301, 302],
        ['semana', 303, 304],
        ['mes', 305, 306],
        ['anio', 307, 308],
      ];

      for (const [periodo, exacto, anterior] of pares) {
        cambiarPeriodo(periodo);
        const ids = idsVisibles();
        expect(ids).withContext(`${periodo}: borde exacto`).toContain(exacto);
        expect(ids).withContext(`${periodo}: milisegundo anterior`).not.toContain(
          anterior
        );
      }
    });

    it('no debe aplicar cota superior al periodo (AC-28)', () => {
      const futuro = ticketPeriodo(
        401,
        1,
        fechaIsoLocal(new Date(2026, 11, 15, 12)),
        1,
        'Pedido futuro'
      );
      const hoy = ticketPeriodo(402, 1, fechaHaceDias(0), 1, 'Pedido de hoy');
      responderArranque(CATALOGOS_RETIRO, [futuro, hoy]);

      cambiarPeriodo('hoy');

      expect(idsVisibles().sort((a, b) => a - b)).toEqual([401, 402]);
    });

    it('no debe recortar por fecha_cierre (AC-28)', () => {
      cargarPeriodo();

      cambiarPeriodo('mes');

      expect(idsVisibles()).not.toContain(104);
      expect(
        componente.tickets().find((ticket) => ticket.ticket_id === 104)?.fecha_cierre
      ).not.toBeNull();
    });

    it('el selector de periodo declara label, valores estables y estilos Tailwind (AC-28)', () => {
      cargarPeriodo();
      const select = selectorPeriodo();
      const label = select.closest('label');

      expect(label?.textContent).toContain('Periodo');
      expect(select.value).toBe('todo');
      expect(Array.from(select.options).map((opcion) => opcion.value)).toEqual([
        'todo',
        'hoy',
        'semana',
        'mes',
        'anio',
      ]);
      expect(
        Array.from(select.options).map((opcion) => opcion.textContent?.trim())
      ).toEqual(['Todo el tiempo', 'Hoy', 'Esta semana', 'Este mes', 'Este año']);
      expect(select.className).toContain('border');
      expect(select.className).toContain('rounded-lg');
      expect(select.getAttribute('style')).toBeNull();
      expect(select.id).toBe('filtro-periodo');
      expect(select.name).toBe('periodo');
      expect(label?.getAttribute('for')).toBe('filtro-periodo');
    });

    it('debe ordenar «Más recientes» por defecto con desempate por ticket_id DESC (AC-29)', () => {
      cargarPeriodo();

      expect(componente.orden()).toBe('recientes');
      expect(selectorOrden().value).toBe('recientes');
      expect(idsDe('EnRevision')).toEqual([101, 103]);
      expect(idsDe('Terminados')).toEqual([104, 105]);
    });

    it('debe ordenar «Más antiguos» con desempate por ticket_id ASC dentro de cada columna (AC-29)', () => {
      responderArranque(CATALOGOS_RETIRO, TICKETS_ORDEN);

      expect(idsDe('EnRevision')).toEqual([202, 201]);
      expect(idsDe('Terminados')).toEqual([204, 203]);

      cambiarOrden('antiguos');

      expect(idsDe('EnRevision')).toEqual([201, 202]);
      expect(idsDe('Terminados')).toEqual([203, 204]);
    });

    it('el orden también aplica en Terminados y no altera contadores ni vacío (AC-29)', () => {
      cargarPeriodo();
      cambiarPeriodo('hoy');
      const conteos = componente.columnas().map((columna) => columna.tarjetas.length);

      expect(conteos).toEqual([1, 0, 0]);
      expect(componente.hayFiltros()).toBe(true);
      expect(fixture.nativeElement.textContent).toContain(
        'Ningún pedido coincide con los filtros'
      );

      cambiarOrden('antiguos');

      expect(componente.columnas().map((columna) => columna.tarjetas.length)).toEqual(
        conteos
      );
      expect(componente.hayFiltros()).toBe(true);
      expect(fixture.nativeElement.textContent).toContain(
        'Ningún pedido coincide con los filtros'
      );
      httpMock.expectNone(RUTA_TICKETS);
    });

    it('el selector de orden declara label, valores estables y estilos Tailwind (AC-29)', () => {
      cargarPeriodo();
      const select = selectorOrden();
      const label = select.closest('label');

      expect(label?.textContent).toContain('Orden');
      expect(select.value).toBe('recientes');
      expect(Array.from(select.options).map((opcion) => opcion.value)).toEqual([
        'recientes',
        'antiguos',
      ]);
      expect(
        Array.from(select.options).map((opcion) => opcion.textContent?.trim())
      ).toEqual(['Más recientes', 'Más antiguos']);
      expect(select.className).toContain('border');
      expect(select.getAttribute('style')).toBeNull();
      expect(select.id).toBe('filtro-orden');
      expect(select.name).toBe('orden');
      expect(label?.getAttribute('for')).toBe('filtro-orden');
    });

    it('debe combinar periodo, prioridad y búsqueda en intersección antes de agrupar (AC-30)', () => {
      cargarPeriodo();

      componente.filtroPeriodo.set('mes');
      componente.filtroPrioridad.set(2);
      componente.busqueda.set('semana');
      fixture.detectChanges();

      expect(idsVisibles()).toEqual([102]);
    });

    it('los contadores y el vacío reflejan el conjunto filtrado con periodo activo (AC-30)', () => {
      cargarPeriodo();
      cambiarPeriodo('hoy');

      expect(componente.columnas().map((columna) => columna.tarjetas.length)).toEqual([
        1, 0, 0,
      ]);
      expect(componente.hayFiltros()).toBe(true);
      expect(fixture.nativeElement.textContent).toContain(
        'Ningún pedido coincide con los filtros'
      );
      expect(fixture.nativeElement.textContent).not.toContain(
        'Sin pedidos en esta columna'
      );
    });

    it('el pedido recién creado cae en cualquier periodo vigente y respeta prioridad, búsqueda y orden (AC-30)', () => {
      responderArranque(CATALOGOS_RETIRO, TICKETS_PERIODO);
      componente.abrirModal();
      fixture.detectChanges();
      componente.filtroPeriodo.set('hoy');
      componente.filtroPrioridad.set(1);
      componente.busqueda.set('papel');
      componente.orden.set('antiguos');
      fixture.detectChanges();

      completarFormulario();
      componente.enviar();
      const nuevo: Ticket = {
        ...ticketRespuestaConReadModel(42),
        fecha_creacion: fechaIsoLocal(AHORA_TABLERO),
        asunto: 'Falta de papel',
      };
      httpMock.expectOne(RUTA_TICKETS).flush(nuevo);
      fixture.detectChanges();

      for (const periodo of ['hoy', 'semana', 'mes', 'anio', 'todo'] as PeriodoTablero[]) {
        componente.filtroPeriodo.set(periodo);
        fixture.detectChanges();
        expect(idsVisibles()).withContext(periodo).toContain(42);
      }

      componente.filtroPeriodo.set('hoy');
      componente.busqueda.set('');
      componente.orden.set('antiguos');
      fixture.detectChanges();
      expect(idsDe('EnRevision')).toEqual([101, 42]);

      componente.orden.set('recientes');
      fixture.detectChanges();
      expect(idsDe('EnRevision')).toEqual([42, 101]);

      componente.filtroPrioridad.set(2);
      fixture.detectChanges();
      expect(idsVisibles()).not.toContain(42);

      componente.filtroPrioridad.set(1);
      componente.busqueda.set('zzzz');
      fixture.detectChanges();
      expect(idsVisibles()).not.toContain(42);
      httpMock.expectNone(RUTA_TICKETS);
    });

    it('sin persistencia: al remontar vuelven «Todo el tiempo» y «Más recientes» (AC-30)', () => {
      responderArranque(CATALOGOS_RETIRO, TICKETS_PERIODO);
      componente.filtroPeriodo.set('hoy');
      componente.orden.set('antiguos');

      const otro = TestBed.createComponent(TicketsComponent);
      const otroComponente = otro.componentInstance;
      otro.detectChanges();
      httpMock.expectOne(RUTA_CATALOGOS).flush(CATALOGOS_RETIRO);
      httpMock.expectOne(RUTA_TICKETS).flush(TICKETS_PERIODO);
      otro.detectChanges();

      expect(otroComponente.filtroPeriodo()).toBe('todo');
      expect(otroComponente.orden()).toBe('recientes');
    });
  });

  /**
   * Enmienda post-cierre §9 (02/Dic/2026): alcance del tablero por sede del
   * Bodeguero (D-13…D-20, AC-31…AC-38).
   *
   * El rol exacto `Bodeguero` acota la vista a su sede sobre la respuesta ya
   * acotada por el servidor; Administrador y Solicitante conservan su vista y
   * un pedido con `sede_id` nulo o ausente no pertenece a ninguna sede. El
   * alcance se intersecta con periodo, prioridad y búsqueda antes de agrupar y
   * el orden de §8 se aplica después, solo sobre lo visible. No se agrega
   * selector de sede, parámetro, endpoint ni segunda conexión.
   */
  describe('alcance del tablero por sede del Bodeguero (AC-31…AC-38)', () => {
    /**
     * Identidad de `/auth/me` del Bodeguero demo: rol exacto `Bodeguero` y su
     * sede operativa (`usuario.sede`). `crearIdentidad()` fija el resto de los
     * datos; el Solicitante también recibe `sede`, así que el disparador es el
     * rol y no la mera presencia de sede (D-14).
     */
    function crearIdentidadBodeguero(
      sede_id = 1,
      nombre = 'Sede Maipu'
    ): IdentidadAutenticada {
      return {
        ...crearIdentidad(),
        rol: 'Bodeguero',
        sede: { sede_id, nombre },
      };
    }

    /**
     * Bodeguero sin sede: `sede: null` y, con `omitirSede`, la propiedad
     * ausente (`undefined`). Ambos casos son el estado fail-closed de D-16.
     */
    function crearIdentidadBodegueroSinSede(omitirSede = false): IdentidadAutenticada {
      const identidad = { ...crearIdentidadBodeguero(), sede: null };
      if (omitirSede) {
        delete (identidad as { sede?: unknown }).sede;
      }
      return identidad as IdentidadAutenticada;
    }

    /** Tarjetas de todas las columnas, aplanadas. */
    function tarjetasVisibles() {
      return componente.columnas().flatMap((columna) => columna.tarjetas);
    }

    function idsVisibles(): number[] {
      return tarjetasVisibles().map((tarjeta) => tarjeta.ticket.ticket_id);
    }

    function idsDe(clave: string): number[] {
      return (
        componente
          .columnas()
          .find((columna) => columna.clave === clave)
          ?.tarjetas.map((tarjeta) => tarjeta.ticket.ticket_id) ?? []
      );
    }

    function contadores(): number[] {
      return componente.columnas().map((columna) => columna.tarjetas.length);
    }

    /** Botón «Reintentar» del error del tablero, fuera del modal. */
    function botonReintentar(): HTMLButtonElement | null {
      return (
        Array.from(
          (fixture.nativeElement as HTMLElement).querySelectorAll<HTMLButtonElement>(
            'button'
          )
        ).find(
          (boton) =>
            !boton.closest('dialog') &&
            (boton.textContent ?? '').includes('Reintentar')
        ) ?? null
      );
    }

    function textoNormalizado(nodo: HTMLElement | null): string {
      return (nodo?.textContent ?? '').replace(/\s+/g, ' ').trim();
    }

    /**
     * Lote de dos sedes con `null` y propiedad omitida (AC-31…AC-34). Sin
     * nulos, el Bodeguero 1 vería #1/#4; con el lote completo se comprueba que
     * la sede 2 y los pedidos sin sede quedan fuera de sus columnas y
     * contadores. Las prioridades y fechas alimentan AC-35.
     */
    const TICKETS_SEDE: Ticket[] = [
      ticketConSede(
        {
          ...ticketPeriodo(1, 1, '2026-12-01T10:00:00', 1, 'Papel para Sede Maipu'),
          usuario_id: 5,
        },
        1
      ),
      ticketConSede(
        {
          ...ticketPeriodo(4, 2, '2026-12-01T11:00:00', 2, 'Tóner para Sede Maipu'),
          usuario_id: 1,
        },
        1
      ),
      ticketConSede(
        {
          ...ticketPeriodo(
            2,
            2,
            '2026-12-01T12:00:00',
            1,
            'Resmas para Sede Providencia'
          ),
          usuario_id: 1,
        },
        2
      ),
      ticketConSede(
        {
          ...ticketPeriodo(
            5,
            3,
            '2026-12-01T09:00:00',
            2,
            'Grapas para Sede Providencia',
            '2026-12-05T09:00:00'
          ),
          usuario_id: 5,
        },
        2
      ),
      ticketConSede(
        {
          ...ticketPeriodo(3, 1, '2026-12-01T08:00:00', 2, 'Pedido legado sin sede'),
          usuario_id: 5,
        },
        null
      ),
      ticketConSede({
        ...ticketPeriodo(
          6,
          4,
          '2026-12-01T07:00:00',
          1,
          'Pedido legado sin la propiedad de sede'
        ),
        usuario_id: 1,
      }),
    ];

    /**
     * Pedidos propios del Solicitante (todos `usuario_id` 5) repartidos entre
     * su sede, otra sede y `null`: la vista no recorta por la sede de su
     * identidad (AC-33/D-14).
     */
    const TICKETS_PROPIOS: Ticket[] = [
      ticketConSede(
        {
          ...ticketPeriodo(11, 1, '2026-12-01T10:00:00', 1, 'Pedido propio de Sede Maipu'),
          usuario_id: 5,
        },
        1
      ),
      ticketConSede(
        {
          ...ticketPeriodo(
            12,
            2,
            '2026-12-01T11:00:00',
            2,
            'Pedido propio de Sede Providencia'
          ),
          usuario_id: 5,
        },
        2
      ),
      ticketConSede(
        {
          ...ticketPeriodo(13, 1, '2026-12-01T09:00:00', 1, 'Pedido propio sin sede'),
          usuario_id: 5,
        },
        null
      ),
    ];

    /**
     * Fixture de AC-35 relativa al reloj fijo de la enmienda §8: la sede 1
     * tiene un pedido de hoy (prioridad Alta, «Tóner») y otro del mes
     * (prioridad Media, «Papel»); la sede 2 y los pedidos sin sede replican
     * fechas y asuntos para comprobar que ninguna combinación los recupera.
     */
    const TICKETS_SEDE_FILTROS: Ticket[] = [
      ticketConSede(ticketPeriodo(101, 1, fechaHaceDias(0), 1, 'Tóner de la sede'), 1),
      ticketConSede(ticketPeriodo(102, 1, fechaHaceDias(10), 2, 'Papel de la sede'), 1),
      ticketConSede(ticketPeriodo(103, 1, fechaHaceDias(0), 1, 'Tóner ajeno'), 2),
      ticketConSede(ticketPeriodo(104, 2, fechaHaceDias(40), 1, 'Papel ajeno'), 2),
      ticketConSede(ticketPeriodo(105, 1, fechaHaceDias(0), 1, 'Tóner sin sede'), null),
      ticketConSede(ticketPeriodo(106, 2, fechaHaceDias(10), 2, 'Papel sin sede')),
    ];

    it('el Bodeguero con sede solo ve los pedidos de su sede (AC-31)', () => {
      identidad.set(crearIdentidadBodeguero(1));
      responderArranque(CATALOGOS_RETIRO, TICKETS_SEDE);

      expect(componente.alcance()).toEqual({
        tipo: 'sede',
        sede: { sede_id: 1, nombre: 'Sede Maipu' },
      });
      expect(componente.mostrarTablero()).toBe(true);
      expect(componente.esBodegueroSinSede()).toBe(false);

      // Solo las tarjetas de la sede 1; la sede 2 no aparece ni en columnas ni
      // en contadores (EnRevision / EnCurso / Terminados).
      expect(idsVisibles().sort((a, b) => a - b)).toEqual([1, 4]);
      expect(idsVisibles()).not.toContain(2);
      expect(idsVisibles()).not.toContain(5);
      expect(contadores()).toEqual([1, 1, 0]);

      const host = fixture.nativeElement as HTMLElement;
      expect(host.querySelector('a[href="/tickets/1"]')).not.toBeNull();
      expect(host.querySelector('a[href="/tickets/4"]')).not.toBeNull();
      expect(host.querySelector('a[href="/tickets/2"]')).toBeNull();
      expect(host.querySelector('a[href="/tickets/5"]')).toBeNull();

      // D-13: ningún selector de sede ni opción para ver otras sedes.
      const selects = Array.from(
        host.querySelectorAll<HTMLSelectElement>('select')
      );
      expect(
        selects.some((select) =>
          /sede/i.test(
            [select.id, select.name, select.getAttribute('data-testid') ?? ''].join(' ')
          )
        )
      ).toBe(false);
      expect((host.textContent ?? '').toLowerCase()).not.toContain('todas las sedes');
    });

    it('el Bodeguero sin sede ve el aviso y ningún pedido (AC-32)', () => {
      identidad.set(crearIdentidadBodegueroSinSede());
      responderArranque(CATALOGOS_RETIRO, TICKETS_SEDE);

      expect(componente.alcance()).toEqual({ tipo: 'sin-sede' });
      expect(componente.esBodegueroSinSede()).toBe(true);
      expect(componente.mostrarTablero()).toBe(false);

      const host = fixture.nativeElement as HTMLElement;
      const aviso = host.querySelector(
        '[data-testid="aviso-sin-sede"]'
      ) as HTMLElement | null;
      expect(aviso).not.toBeNull();
      if (aviso !== null) {
        expect(textoNormalizado(aviso)).toBe(
          'Tu usuario no tiene una sede asignada. No se muestran pedidos hasta que un administrador te asigne una sede.'
        );
        expect(aviso.hidden).toBe(false);
        expect(aviso.classList.contains('sr-only')).toBe(false);
        expect(aviso.classList.contains('hidden')).toBe(false);
        expect(getComputedStyle(aviso).display).not.toBe('none');
      }

      // Sin tablero ni barra de filtros; el estado no se presenta como vacío.
      expect(host.querySelector('[data-testid="tablero-pedidos"]')).toBeNull();
      expect(host.querySelector('#filtro-prioridad')).toBeNull();
      expect(host.querySelector('#filtro-periodo')).toBeNull();
      expect(host.querySelector('#filtro-orden')).toBeNull();
      expect(host.querySelectorAll('a[href^="/tickets/"]').length).toBe(0);
      expect(host.textContent).not.toContain('Sin pedidos en esta columna');
      expect(host.textContent).not.toContain('Ningún pedido coincide con los filtros');
    });

    it('el Bodeguero con la sede omitida también queda en el aviso (AC-32)', () => {
      identidad.set(crearIdentidadBodegueroSinSede(true));
      responderArranque(CATALOGOS_RETIRO, TICKETS_SEDE);

      expect(componente.alcance()).toEqual({ tipo: 'sin-sede' });
      expect(componente.esBodegueroSinSede()).toBe(true);
      expect(idsVisibles()).toEqual([]);

      const host = fixture.nativeElement as HTMLElement;
      expect(host.querySelector('[data-testid="aviso-sin-sede"]')).not.toBeNull();
      expect(host.querySelector('[data-testid="tablero-pedidos"]')).toBeNull();
    });

    it('un error de carga conserva mensaje y reintento aunque no haya sede (AC-32)', () => {
      identidad.set(crearIdentidadBodegueroSinSede());
      // Se completa la lista y falla el catálogo: el error de carga gana al
      // aviso y no debe sustituirse por él.
      httpMock.expectOne(RUTA_TICKETS).flush(TICKETS_SEDE);
      httpMock
        .expectOne(RUTA_CATALOGOS)
        .flush('Falla', { status: 500, statusText: 'Server Error' });
      fixture.detectChanges();

      expect(componente.errorTablero()).toBe(
        'No se pudo cargar el tablero. Revisa la conexión e inténtalo de nuevo.'
      );
      expect(componente.cargandoTablero()).toBe(false);

      const host = fixture.nativeElement as HTMLElement;
      const alerta = host.querySelector('[role="alert"]') as HTMLElement | null;
      expect(alerta).not.toBeNull();
      expect(textoNormalizado(alerta)).toContain(
        'No se pudo cargar el tablero'
      );
      expect(botonReintentar()).not.toBeNull();
      expect(host.querySelector('[data-testid="aviso-sin-sede"]')).toBeNull();

      // El reintento vuelve a pedir y, al resolverse, el aviso sustituye al error.
      botonReintentar()!.click();
      fixture.detectChanges();
      httpMock.expectOne(RUTA_CATALOGOS).flush(CATALOGOS_RETIRO);
      httpMock.expectOne(RUTA_TICKETS).flush(TICKETS_SEDE);
      fixture.detectChanges();

      expect(componente.errorTablero()).toBeNull();
      expect(host.querySelector('[data-testid="aviso-sin-sede"]')).not.toBeNull();
    });

    it('el Administrador conserva todos los pedidos de la institución (AC-33)', () => {
      identidad.set({ ...crearIdentidad(), rol: 'Administrador' });
      responderArranque(CATALOGOS_RETIRO, TICKETS_SEDE);

      expect(componente.alcance()).toEqual({ tipo: 'todos' });
      expect(componente.mostrarTablero()).toBe(true);
      expect(componente.esBodegueroSinSede()).toBe(false);

      // Incluye las dos sedes y conserva los pedidos con sede nula o ausente
      // (AC-34: el mismo pedido que el Bodeguero excluye).
      expect(idsVisibles().sort((a, b) => a - b)).toEqual([1, 2, 3, 4, 5, 6]);
      expect(idsVisibles()).toContain(3); // `sede_id: null`
      expect(idsVisibles()).toContain(6); // propiedad omitida
      expect(contadores()).toEqual([2, 2, 2]);

      const host = fixture.nativeElement as HTMLElement;
      expect(host.querySelector('a[href="/tickets/3"]')).not.toBeNull();
      expect(host.querySelector('a[href="/tickets/6"]')).not.toBeNull();
      expect(host.querySelector('[data-testid="nota-alcance-sede"]')).toBeNull();
      expect(host.textContent).not.toContain('Solo se muestran los pedidos de tu sede');
    });

    it('el Solicitante con sede conserva su vista sin recorte por sede (AC-33)', () => {
      identidad.set({
        ...crearIdentidad(5),
        sede: { sede_id: 1, nombre: 'Sede Maipu' },
      });
      responderArranque(CATALOGOS_RETIRO, TICKETS_PROPIOS);

      // El Solicitante también recibe `sede`, pero el alcance solo se activa
      // con el rol exacto `Bodeguero` (D-14): no hay recorte por sede.
      expect(componente.alcance()).toEqual({ tipo: 'todos' });
      expect(idsVisibles().sort((a, b) => a - b)).toEqual([11, 12, 13]);

      const host = fixture.nativeElement as HTMLElement;
      expect(host.querySelector('[data-testid="nota-alcance-sede"]')).toBeNull();
      expect(host.textContent).not.toContain('Solo se muestran los pedidos de tu sede');
    });

    it('un rol desconocido no activa el alcance del Bodeguero (AC-33)', () => {
      // `Admin` no es `Administrador` ni existe un alias de `Bodeguero` (D-14).
      identidad.set({
        ...crearIdentidad(),
        rol: 'Admin',
        sede: { sede_id: 1, nombre: 'Sede Maipu' },
      });
      responderArranque(CATALOGOS_RETIRO, TICKETS_SEDE);

      expect(componente.alcance()).toEqual({ tipo: 'todos' });
      expect(idsVisibles().sort((a, b) => a - b)).toEqual([1, 2, 3, 4, 5, 6]);
      expect(
        (fixture.nativeElement as HTMLElement).querySelector(
          '[data-testid="nota-alcance-sede"]'
        )
      ).toBeNull();
    });

    it('el Bodeguero excluye los pedidos con sede nula o ausente (AC-34)', () => {
      identidad.set(crearIdentidadBodeguero(1));
      responderArranque(CATALOGOS_RETIRO, TICKETS_SEDE);

      const ids = idsVisibles();
      expect(ids).not.toContain(3); // `sede_id: null`
      expect(ids).not.toContain(6); // propiedad omitida
      expect(ids.sort((a, b) => a - b)).toEqual([1, 4]);
      expect(contadores()).toEqual([1, 1, 0]);

      const host = fixture.nativeElement as HTMLElement;
      expect(host.querySelector('a[href="/tickets/3"]')).toBeNull();
      expect(host.querySelector('a[href="/tickets/6"]')).toBeNull();
    });

    it('la nota de alcance muestra el nombre de la sede y solo la ve el Bodeguero (AC-36)', () => {
      identidad.set(crearIdentidadBodeguero(1, 'Sede Maipu'));
      responderArranque(CATALOGOS_RETIRO, TICKETS_SEDE);

      const host = fixture.nativeElement as HTMLElement;
      const nota = host.querySelector(
        '[data-testid="nota-alcance-sede"]'
      ) as HTMLElement | null;
      expect(nota).not.toBeNull();
      if (nota !== null) {
        // Contenido visible en el flujo, no solo `textContent` de un nodo oculto.
        expect(textoNormalizado(nota)).toBe(
          'Solo se muestran los pedidos de tu sede: Sede Maipu.'
        );
        expect(nota.hidden).toBe(false);
        expect(nota.classList.contains('sr-only')).toBe(false);
        expect(nota.classList.contains('hidden')).toBe(false);
        expect(nota.getAttribute('aria-hidden')).toBeNull();
        expect(getComputedStyle(nota).display).not.toBe('none');
        // No es un control desactivable: la nota es texto, no un `input`.
        expect(nota.querySelector('input, select, button, textarea')).toBeNull();
      }

      // Fuente: el componente no declara `styles`/`styleUrls` y el template no
      // incluye `<style>`; solo Tailwind (AC-36).
      const definicion = (
        TicketsComponent as unknown as {
          ɵcmp?: { styles?: string[] | (() => string) };
        }
      ).ɵcmp;
      const estilos = definicion?.styles;
      const cantidadEstilos =
        typeof estilos === 'function' ? estilos().length : (estilos?.length ?? 0);
      expect(cantidadEstilos).toBe(0);
      expect(host.querySelector('style')).toBeNull();

      // La nota no aparece para los roles de AC-33: al dejar de ser Bodeguero…
      identidad.set({ ...crearIdentidad(), rol: 'Administrador' });
      fixture.detectChanges();
      expect(host.querySelector('[data-testid="nota-alcance-sede"]')).toBeNull();

      // …ni el Solicitante con sede la ve, aunque su identidad traiga una (D-14).
      identidad.set({
        ...crearIdentidad(5),
        sede: { sede_id: 1, nombre: 'Sede Maipu' },
      });
      fixture.detectChanges();
      expect(host.querySelector('[data-testid="nota-alcance-sede"]')).toBeNull();
    });

    describe('combinación con periodo, prioridad y búsqueda (AC-35)', () => {
      beforeEach(() => {
        jasmine.clock().install();
        jasmine.clock().mockDate(AHORA_TABLERO);
      });

      afterEach(() => {
        jasmine.clock().uninstall();
      });

      function cargarSedeFiltros() {
        identidad.set(crearIdentidadBodeguero(1));
        responderArranque(CATALOGOS_RETIRO, TICKETS_SEDE_FILTROS);
      }

      it('el alcance se combina con periodo, prioridad y búsqueda y ajusta contadores y vacío (AC-35)', () => {
        cargarSedeFiltros();

        expect(idsVisibles().sort((a, b) => a - b)).toEqual([101, 102]);
        expect(componente.hayFiltros()).toBe(false);

        componente.cambiarPeriodo('hoy');
        fixture.detectChanges();

        expect(componente.hayFiltros()).toBe(true);
        expect(idsVisibles()).toEqual([101]);
        expect(contadores()).toEqual([1, 0, 0]);

        // Columna vacía por filtros de usuario, no por falta de pedidos.
        const host = fixture.nativeElement as HTMLElement;
        expect(host.textContent).toContain('Ningún pedido coincide con los filtros');
        expect(host.textContent).not.toContain('Sin pedidos en esta columna');

        componente.cambiarPeriodo('mes');
        componente.cambiarPrioridad('2');
        componente.actualizarBusqueda('papel');
        fixture.detectChanges();

        expect(idsVisibles()).toEqual([102]);
        expect(contadores()).toEqual([1, 0, 0]);

        // Ninguna combinación recupera pedidos de otra sede ni sin sede.
        for (const ajeno of [103, 104, 105, 106]) {
          expect(idsVisibles()).withContext(`pedido ${ajeno}`).not.toContain(ajeno);
        }
      });

      it('limpiar los filtros de usuario no amplía el alcance (AC-35)', () => {
        cargarSedeFiltros();

        componente.cambiarPeriodo('hoy');
        componente.cambiarPrioridad('1');
        componente.actualizarBusqueda('toner');
        fixture.detectChanges();
        expect(idsVisibles()).toEqual([101]);

        // Volver a los valores por defecto recupera toda la sede, nunca otras.
        componente.cambiarPeriodo('todo');
        componente.cambiarPrioridad('');
        componente.actualizarBusqueda('');
        fixture.detectChanges();

        expect(componente.hayFiltros()).toBe(false);
        expect(idsVisibles().sort((a, b) => a - b)).toEqual([101, 102]);
        expect(idsVisibles()).not.toContain(103);
        expect(idsVisibles()).not.toContain(105);
      });

      it('el orden de §8 sigue aplicándose solo a las tarjetas visibles (AC-35)', () => {
        cargarSedeFiltros();

        // «Más recientes» por defecto: hoy (101) antes que el pedido del mes (102).
        expect(idsDe('EnRevision')).toEqual([101, 102]);

        componente.cambiarOrden('antiguos');
        fixture.detectChanges();
        expect(idsDe('EnRevision')).toEqual([102, 101]);

        componente.cambiarOrden('recientes');
        fixture.detectChanges();
        expect(idsDe('EnRevision')).toEqual([101, 102]);

        // El orden nunca reintroduce pedidos ajenos o sin sede.
        expect(idsVisibles()).not.toContain(103);
        expect(idsVisibles()).not.toContain(105);
      });
    });

    describe('refresco del hub (AC-37)', () => {
      /**
       * Ids de las tarjetas realmente pintadas. El modelo (`columnas()`) puede
       * filtrar y la plantilla volver a pintar; AC-37 habla del frame visible,
       * así que se comprueba el DOM en cada etapa del refresco.
       */
      function idsEnDom(): number[] {
        return Array.from(
          (fixture.nativeElement as HTMLElement).querySelectorAll<HTMLAnchorElement>(
            'a[href^="/tickets/"]'
          )
        ).map((enlace) => Number((enlace.getAttribute('href') ?? '').split('/').pop()));
      }

      function idsEnDomOrdenados(): number[] {
        return idsEnDom().sort((a, b) => a - b);
      }

      function vaciosDeColumna(): number {
        return (
          ((fixture.nativeElement as HTMLElement).textContent ?? '').match(
            /Sin pedidos en esta columna/g
          ) ?? []
        ).length;
      }

      it('el refresco del hub reaplica el alcance sin perder filtros (AC-37)', fakeAsync(() => {
        identidad.set(crearIdentidadBodeguero(1));
        responderArranque(CATALOGOS_RETIRO, TICKETS_SEDE);
        // «sede» aparece en los asuntos de las dos sedes y en los legados: sin
        // el alcance, el filtro dejaría ver pedidos ajenos.
        componente.actualizarBusqueda('sede');
        componente.cambiarOrden('antiguos');
        fixture.detectChanges();

        expect(idsVisibles()).toEqual([1, 4]);
        expect(idsEnDomOrdenados()).toEqual([1, 4]);
        expect(tiempoReal.dominiosSuscritos).toEqual([['pedidos', 'inventario']]);

        const loteMixto: Ticket[] = [
          ...TICKETS_SEDE,
          ticketConSede(
            ticketPeriodo(20, 1, '2026-12-02T10:00:00', 1, 'Pedido nuevo de Sede Maipu'),
            1
          ),
          ticketConSede(
            ticketPeriodo(
              21,
              1,
              '2026-12-02T11:00:00',
              1,
              'Pedido nuevo de Sede Providencia'
            ),
            2
          ),
        ];

        tiempoReal.emitirCambio(['pedidos'], 'alta');
        tick(250);

        const peticion = httpMock.expectOne(RUTA_TICKETS);
        httpMock.expectNone(RUTA_CATALOGOS);

        // En vuelo, el refresco no cuela pedidos ajenos ni enciende la carga.
        // El frame visible conserva exactamente las tarjetas de la sede.
        fixture.detectChanges();
        expect(idsVisibles()).toEqual([1, 4]);
        expect(idsEnDomOrdenados()).toEqual([1, 4]);
        expect(idsEnDom()).withContext('frame en vuelo').not.toContain(2);
        expect(idsEnDom()).withContext('frame en vuelo').not.toContain(5);
        expect(idsEnDom()).withContext('frame en vuelo').not.toContain(21);
        expect(componente.cargandoTablero()).toBe(false);

        peticion.flush(loteMixto);
        tick();
        fixture.detectChanges();

        // Solo la sede del Bodeguero, con sus filtros, orden y búsqueda intactos.
        expect(idsVisibles().sort((a, b) => a - b)).toEqual([1, 4, 20]);
        expect(idsEnDomOrdenados()).toEqual([1, 4, 20]);
        expect(idsVisibles()).not.toContain(2);
        expect(idsVisibles()).not.toContain(21);
        expect(componente.busqueda()).toBe('sede');
        expect(componente.orden()).toBe('antiguos');
        expect(componente.filtroPeriodo()).toBe('todo');
        expect(componente.errorTablero()).toBeNull();

        // Un frame de inventario reutiliza la misma suscripción y el alcance.
        tiempoReal.emitirCambio(['inventario'], 'movimiento');
        tick(250);
        const segundoRefresco = httpMock.expectOne(RUTA_TICKETS);
        fixture.detectChanges();
        expect(idsEnDomOrdenados()).withContext('segundo frame en vuelo').toEqual([1, 4, 20]);
        expect(idsEnDom()).withContext('segundo frame en vuelo').not.toContain(2);
        expect(idsEnDom()).withContext('segundo frame en vuelo').not.toContain(21);
        segundoRefresco.flush(loteMixto);
        tick();
        fixture.detectChanges();

        expect(idsVisibles().sort((a, b) => a - b)).toEqual([1, 4, 20]);
        expect(idsEnDomOrdenados()).toEqual([1, 4, 20]);
        expect(componente.busqueda()).toBe('sede');
        expect(componente.orden()).toBe('antiguos');
        expect(tiempoReal.dominiosSuscritos.length).toBe(1);
        expect(tiempoReal.suscripcionesActivas).toBe(2);
      }));

      it('un fallo del refresco conserva las tarjetas de la sede y no se presenta como «sin pedidos» (AC-37)', fakeAsync(() => {
        identidad.set(crearIdentidadBodeguero(1));
        responderArranque(CATALOGOS_RETIRO, TICKETS_SEDE);
        const antes = componente.tickets();
        const vaciosAntes = vaciosDeColumna();
        expect(idsEnDomOrdenados()).toEqual([1, 4]);

        tiempoReal.emitirCambio(['pedidos'], 'edicion');
        tick(250);
        const peticion = httpMock.expectOne(RUTA_TICKETS);
        fixture.detectChanges();
        expect(componente.cargandoTablero()).toBe(false);
        expect(idsEnDomOrdenados()).toEqual([1, 4]);

        peticion.flush('Falla', { status: 500, statusText: 'Server Error' });
        tick();
        fixture.detectChanges();

        // El fallo silencioso no borra las tarjetas, no publica el error global,
        // no enciende el esqueleto ni se convierte en un tablero vacío.
        expect(componente.tickets()).toBe(antes);
        expect(componente.alcance()).toEqual({
          tipo: 'sede',
          sede: { sede_id: 1, nombre: 'Sede Maipu' },
        });
        expect(componente.errorTablero()).toBeNull();
        expect(componente.cargandoTablero()).toBe(false);
        expect(idsVisibles().sort((a, b) => a - b)).toEqual([1, 4]);
        expect(idsEnDomOrdenados()).toEqual([1, 4]);
        expect(vaciosDeColumna()).toBe(vaciosAntes);

        const host = fixture.nativeElement as HTMLElement;
        expect(host.querySelector('[data-testid="tablero-pedidos"]')).not.toBeNull();
        expect(host.querySelector('[data-testid="aviso-sin-sede"]')).toBeNull();
        expect(host.querySelector('app-esqueleto[data-variante="kanban"]')).toBeNull();
        expect(host.textContent).not.toContain('No se pudo cargar el tablero');
        expect(host.textContent).not.toContain('Ningún pedido coincide con los filtros');

        // El agrupador quedó libre: la siguiente invalidación converge y el
        // alcance se reaplica sobre la nueva respuesta.
        tiempoReal.emitirCambio(['inventario'], 'movimiento');
        tick(250);
        httpMock.expectOne(RUTA_TICKETS).flush(TICKETS_SEDE);
        tick();
        fixture.detectChanges();

        expect(componente.errorTablero()).toBeNull();
        expect(idsEnDomOrdenados()).toEqual([1, 4]);
        expect(tiempoReal.dominiosSuscritos.length).toBe(1);
        expect(tiempoReal.suscripcionesActivas).toBe(2);
      }));
    });

    describe('contrato de red sin ámbito (AC-38)', () => {
      it('el tablero no envía parámetros de sede ni de institución (AC-38)', () => {
        identidad.set(crearIdentidadBodeguero(1));
        fixture.detectChanges();

        expect(componente.alcance()).toEqual({
          tipo: 'sede',
          sede: { sede_id: 1, nombre: 'Sede Maipu' },
        });

        // Las dos lecturas del arranque son las vigentes; ninguna ruta nueva.
        const peticiones = httpMock.match(() => true);
        expect(peticiones.length).toBe(2);
        expect(peticiones.map((peticion) => peticion.request.method)).toEqual([
          'GET',
          'GET',
        ]);
        expect(
          peticiones.map((peticion) => peticion.request.url).sort()
        ).toEqual([RUTA_CATALOGOS, RUTA_TICKETS].sort());

        for (const peticion of peticiones) {
          expect(peticion.request.params.has('sede_id')).toBe(false);
          expect(peticion.request.params.has('institucion_id')).toBe(false);
          expect(peticion.request.urlWithParams).toBe(peticion.request.url);
          expect(peticion.request.headers.get('X-Sede-Id')).toBeNull();
          expect(peticion.request.headers.get('X-Institucion-Id')).toBeNull();
        }

        for (const peticion of peticiones) {
          if (peticion.request.url === RUTA_CATALOGOS) {
            peticion.flush(CATALOGOS_RETIRO);
          } else {
            peticion.flush(TICKETS_SEDE);
          }
        }
        fixture.detectChanges();

        expect(componente.errorTablero()).toBeNull();
        expect(idsVisibles().sort((a, b) => a - b)).toEqual([1, 4]);
      });

      it('el alta de pedidos tampoco envía la sede ni la institución (AC-38)', () => {
        identidad.set({
          ...crearIdentidad(5),
          sede: { sede_id: 1, nombre: 'Sede Maipu' },
        });
        fixture.detectChanges();
        expect(componente.alcance()).toEqual({ tipo: 'todos' });

        responderArranque(CATALOGOS_RETIRO, []);
        completarFormulario();
        componente.enviar();

        const peticion = httpMock.expectOne(RUTA_TICKETS);
        expect(peticion.request.method).toBe('POST');
        const cuerpo = peticion.request.body as Record<string, unknown>;
        expect('sede_id' in cuerpo).toBe(false);
        expect('institucion_id' in cuerpo).toBe(false);
        expect('usuario_id' in cuerpo).toBe(false);

        peticion.flush(ticketRespuesta(900));
      });
    });

    describe('identidad perdida después del montaje (D-20)', () => {
      it('conserva el último alcance de sede y recalcula al volver otra sede (D-20)', () => {
        identidad.set(crearIdentidadBodeguero(1));
        responderArranque(CATALOGOS_RETIRO, TICKETS_SEDE);

        expect(componente.alcance()).toEqual({
          tipo: 'sede',
          sede: { sede_id: 1, nombre: 'Sede Maipu' },
        });
        expect(idsVisibles().sort((a, b) => a - b)).toEqual([1, 4]);

        // Perder la identidad no amplía la vista a la institución (D-20).
        identidad.set(null);
        fixture.detectChanges();

        expect(componente.alcance()).toEqual({
          tipo: 'sede',
          sede: { sede_id: 1, nombre: 'Sede Maipu' },
        });
        expect(componente.mostrarTablero()).toBe(true);
        expect(componente.nombreSede()).toBe('Sede Maipu');
        expect(idsVisibles().sort((a, b) => a - b)).toEqual([1, 4]);
        expect(idsVisibles()).not.toContain(2);

        // Al volver una identidad de otra sede, el alcance se recalcula.
        identidad.set(crearIdentidadBodeguero(2, 'Sede Providencia'));
        fixture.detectChanges();

        expect(componente.alcance()).toEqual({
          tipo: 'sede',
          sede: { sede_id: 2, nombre: 'Sede Providencia' },
        });
        expect(componente.nombreSede()).toBe('Sede Providencia');
        expect(idsVisibles().sort((a, b) => a - b)).toEqual([2, 5]);
        expect(idsVisibles()).not.toContain(1);
      });
    });
  });

  /**
   * AC-34 (enmienda 22/Oct/2026): el autor del ticket es un dato informativo
   * de la identidad de sesión, no una elección. Sin selector, sin control
   * editable y sin llamada adicional: todo sale de `AutenticacionService`.
   */
  describe('autor informativo de la sesión (AC-34)', () => {
    beforeEach(() => abrirConCatalogos());

    function bloqueAutor(): HTMLElement | null {
      return fixture.nativeElement.querySelector('dialog dl');
    }

    it('muestra nombre, apellido y correo de la identidad, sin departamento', () => {
      const bloque = bloqueAutor();
      expect(bloque).not.toBeNull();

      const texto = bloque!.textContent ?? '';
      expect(texto).toContain('Isabel');
      expect(texto).toContain('Contreras');
      expect(texto).toContain('isabel.contreras@losalpes.cl');
      // El bloque autor no presenta el departamento ni lo consulta por separado;
      // el servidor lo deriva al crear el ticket (Feature 008, AC-22).
      expect(texto).not.toContain('Docencia');
      expect(texto).not.toContain('Departamento');
    });

    it('refleja la identidad vigente sin selector ni control editable', () => {
      identidad.set({
        ...crearIdentidad(7),
        nombre: 'Bruno',
        apellido: 'Soto',
        correo: 'bruno.soto@losalpes.cl',
      });
      fixture.detectChanges();

      const texto = bloqueAutor()!.textContent ?? '';
      expect(texto).toContain('Bruno');
      expect(texto).toContain('Soto');

      // Ni `<select>` ni ningún control de formulario llamado `usuario_id`.
      expect(
        fixture.nativeElement.querySelector('dialog select[formcontrolname="usuario_id"]')
      ).toBeNull();
      expect(
        fixture.nativeElement.querySelector('dialog [formcontrolname="usuario_id"]')
      ).toBeNull();
      expect('usuario_id' in componente.formulario.controls).toBe(false);
    });

    it('no hace ninguna llamada adicional para presentar la identidad', () => {
      // `abrirConCatalogos` ya consumió catálogos y lista del arranque: el
      // campo informativo no pide `/usuarios/` ni repite `/auth/me`.
      componente.abrirModal();
      fixture.detectChanges();

      expect(httpMock.match(() => true).length).toBe(0);
      expect(
        httpMock.match((peticion) => peticion.url.includes('/usuarios')).length
      ).toBe(0);
    });

    it('sin identidad disponible no inventa un autor ni un control', () => {
      identidad.set(null);
      fixture.detectChanges();

      const texto = bloqueAutor()!.textContent ?? '';
      expect(texto).toContain('No se pudo cargar tu identidad');
      expect(
        fixture.nativeElement.querySelector('dialog [formcontrolname="usuario_id"]')
      ).toBeNull();
    });
  });

  /**
   * AC-19: la vista de una institución presenta exactamente el catálogo, el
   * stock y los tickets que el servidor devolvió para su ámbito. El servidor ya
   * aísla (T7); el cliente no agrega ni recombina datos de otra institución, y
   * tampoco elige el ámbito: no lo envía.
   */
  describe('aislamiento institucional en la vista (AC-19)', () => {
    /** Catálogo de INST-A: homónimo con id y stock propios, sin nada de INST-B. */
    const CATALOGOS_A: CatalogosTicket = {
      ...CATALOGOS,
      productos: [
        {
          producto_id: 101,
          nombre: 'Resma Carta 75g',
          unidad_medida: 'RESMA',
          categoria_nombre: 'Papeleria',
          stock_total: 120,
          es_critico: false,
        },
      ],
    };

    /** Tickets de INST-A: solo su ámbito, sin tickets de INST-B. */
    const TICKETS_A: Ticket[] = [
      {
        ticket_id: 301,
        usuario_id: 5,
        prioridad_id: 1,
        estado_id: 1,
        asunto: 'Reposición de resma (INST-A)',
        descripcion: null,
        fecha_creacion: '2026-10-01T10:00:00',
        fecha_cierre: null,
        detalles: [],
      },
    ];

    function tarjetasVisibles() {
      return componente.columnas().flatMap((columna) => columna.tarjetas);
    }

    it('presenta solo el catálogo, el stock y los tickets del ámbito recibido', () => {
      responderArranque(CATALOGOS_A, TICKETS_A);

      expect(componente.tickets()).toEqual(TICKETS_A);
      expect(componente.productos()).toEqual(CATALOGOS_A.productos);
      // El stock mostrado es el de INST-A (120), no el de un homónimo de INST-B.
      expect(componente.productos()[0].stock_total).toBe(120);

      const texto = fixture.nativeElement.textContent ?? '';
      expect(texto).toContain('INST-A');
      // Ningún dato de INST-B aparece, ni tickets ni productos homónimos.
      expect(texto).not.toContain('INST-B');
      expect(tarjetasVisibles().map((tarjeta) => tarjeta.ticket.ticket_id)).toEqual([301]);
    });

    it('no pide institución ni parámetros de ámbito: el filtro es del servidor', () => {
      const peticiones = {
        catalogos: httpMock.expectOne(RUTA_CATALOGOS),
        tickets: httpMock.expectOne(RUTA_TICKETS),
      };
      peticiones.catalogos.flush(CATALOGOS_A);
      peticiones.tickets.flush(TICKETS_A);
      fixture.detectChanges();

      for (const peticion of [peticiones.catalogos, peticiones.tickets]) {
        expect(peticion.request.method).toBe('GET');
        expect(peticion.request.params.has('institucion_id')).toBe(false);
        expect(peticion.request.headers.get('X-Institucion-Id')).toBeNull();
      }
    });

    it('el alta de ticket no reenvía la institución como autorización', () => {
      abrirConCatalogos(CATALOGOS_A);

      completarFormulario();
      componente.enviar();

      const peticion = httpMock.expectOne(RUTA_TICKETS);
      expect(peticion.request.method).toBe('POST');
      const cuerpo = peticion.request.body as Record<string, unknown>;
      expect('institucion_id' in cuerpo).toBe(false);
      expect('usuario_id' in cuerpo).toBe(false);

      peticion.flush(ticketRespuesta(500));
    });
  });

  /**
   * Enmienda de la 007 (26/Nov/2026): solo el Solicitante crea tickets, así
   * que el botón de alta se oculta a Administrador, Bodeguero y Superadmin.
   * La API es la frontera y responde 403 a esos roles.
   */
  describe('alta de pedidos por rol (enmienda 007, 26/Nov/2026)', () => {
    function botonCrearPedido(): HTMLButtonElement | null {
      const botones = Array.from(
        fixture.nativeElement.querySelectorAll(
          'button'
        ) as NodeListOf<HTMLButtonElement>
      );
      return (
        botones.find(
          (boton) =>
            !boton.closest('dialog') &&
            (boton.textContent ?? '').includes('Crear pedido')
        ) ?? null
      );
    }

    it('el Solicitante ve el botón de alta y abre el modal', () => {
      responderArranque();

      const boton = botonCrearPedido();
      expect(boton).not.toBeNull();

      boton!.click();
      fixture.detectChanges();
      expect(componente.modalAbierto()).toBe(true);
    });

    it('el Administrador no ve el botón de alta', () => {
      identidad.set({ ...crearIdentidad(), rol: 'Administrador' });
      responderArranque();

      expect(botonCrearPedido()).toBeNull();
      expect(componente.modalAbierto()).toBe(false);
    });

    it('el Bodeguero no ve el botón de alta', () => {
      identidad.set({ ...crearIdentidad(), rol: 'Bodeguero' });
      responderArranque();

      expect(botonCrearPedido()).toBeNull();
      expect(componente.modalAbierto()).toBe(false);
    });
  });

  /**
   * Enmienda 26/Nov/2026 (D-35/AC-51/AC-62): con el catálogo de cuatro estados
   * el tablero queda en tres columnas —`EnRevision`, `EnCurso` y «Terminados»— y
   * el alta nace en `EnRevision` resuelto por nombre. La copia del read model
   * pasa de «Despachado» a «Retirado».
   */
  describe('enmienda 26/Nov/2026: tres columnas y alta en EnRevision', () => {
    const TICKETS_RETIRO: Ticket[] = [
      ticketRetiro(1, 1, 'En revisión'),
      ticketRetiro(2, 2, 'En preparación para el retiro'),
      ticketRetiro(3, 3, 'Retirado'),
      ticketRetiro(4, 4, 'Rechazado'),
    ];

    it('muestra exactamente las tres columnas del catálogo nuevo (AC-62)', () => {
      responderArranque(CATALOGOS_RETIRO, TICKETS_RETIRO);

      const columnas = componente.columnas();
      expect(columnas.map((columna) => columna.clave)).toEqual([
        'EnRevision',
        'EnCurso',
        'Terminados',
      ]);
      expect(columnas.map((columna) => columna.etiqueta)).toEqual([
        'En Revisión',
        'En Curso',
        'Terminados',
      ]);
      expect(
        columnas.some((columna) => columna.estado === 'Pendiente'),
      ).toBe(false);
      expect(
        columnas.some((columna) => columna.estado === 'Anulado'),
      ).toBe(false);

      const terminados = columnas[2];
      expect(terminados.estado_ids).toEqual([3, 4]);
      expect(
        terminados.tarjetas
          .map((tarjeta) => tarjeta.ticket.ticket_id)
          .sort(),
      ).toEqual([3, 4]);
      expect(columnas.map((columna) => columna.tarjetas.length)).toEqual([
        1, 1, 2,
      ]);
    });

    it('el alta nace en EnRevision y ya no depende de Pendiente (AC-51)', () => {
      responderArranque(CATALOGOS_RETIRO, []);
      componente.abrirModal();
      fixture.detectChanges();

      expect(componente.estadoInicial()).toBe(1);
      expect(componente.nombreEstadoInicial()).toBe('En Revisión');
      expect(componente.formulario.controls.estado_id.value).toBe(1);

      const api = componente as unknown as Record<string, unknown>;
      expect(api['estadoEnRevision']).toBeDefined();
      expect(api['estadoPendiente']).toBeUndefined();
    });

    it('envía siempre el EnRevision resuelto por nombre y sin selector (AC-51)', () => {
      responderArranque(CATALOGOS_RETIRO, []);
      componente.abrirModal();
      fixture.detectChanges();

      expect(
        fixture.nativeElement.querySelector(
          'dialog select[formcontrolname="estado_id"]',
        ),
      ).toBeNull();

      completarFormulario();
      componente.enviar();

      const peticion = httpMock.expectOne(RUTA_TICKETS);
      expect(peticion.request.method).toBe('POST');
      expect(peticion.request.body.estado_id).toBe(1);
      peticion.flush(ticketRespuesta(42, 1));
    });

    it('la tarjeta muestra Retirado y Rechazado desde el read model (AC-63)', () => {
      responderArranque(CATALOGOS_RETIRO, TICKETS_RETIRO);

      const texto = (fixture.nativeElement.textContent ?? '').replace(
        /\s+/g,
        ' ',
      );
      expect(texto).toContain('Retirado');
      expect(texto).toContain('Rechazado');
      expect(texto).not.toContain('Despachado');
    });
  });

  /**
   * Feature 028, T17: el tablero se suscribe al hub y relee la lista de forma
   * silenciosa ante `pedidos` e `inventario`. El refresco no enciende
   * `cargandoTablero`, no toca filtros/orden/búsqueda y conserva las tarjetas
   * y el scroll si la relectura falla (spec §5.4, AC-9/AC-10/AC-11/AC-14).
   */
  describe('actualización en tiempo real (Feature 028, T17)', () => {
    /** Busca una tarjeta por el id de su ticket, aplanando las columnas. */
    function tarjetaDe(ticketId: number) {
      return componente
        .columnas()
        .flatMap((columna) => columna.tarjetas)
        .find((tarjeta) => tarjeta.ticket.ticket_id === ticketId);
    }

    function idsVisibles(): number[] {
      return componente
        .columnas()
        .flatMap((columna) => columna.tarjetas)
        .map((tarjeta) => tarjeta.ticket.ticket_id);
    }

    /** Tickets del día para que «Hoy» no dependa de la fecha de ejecución. */
    function ticketsDeHoy(): Ticket[] {
      const ahora = new Date();
      return [
        ticketPeriodo(501, 1, fechaIsoLocal(ahora), 1, 'Reposición de papel'),
        ticketPeriodo(502, 2, fechaIsoLocal(ahora), 2, 'Compra de resmas'),
      ];
    }

    it('se suscribe una sola vez a pedidos e inventario', () => {
      responderArranque();

      expect(tiempoReal.dominiosSuscritos).toEqual([['pedidos', 'inventario']]);
      expect(tiempoReal.suscripcionesActivas).toBe(2);
    });

    it('un frame pedidos produce una única recarga silenciosa de la lista', fakeAsync(() => {
      responderArranque();
      // El constructor ya hizo su carga; no queda ninguna petición viva.
      httpMock.expectNone(RUTA_TICKETS);

      tiempoReal.emitirCambio(['pedidos'], 'alta');

      // La agrupación espera la ventana de silencio de 250 ms.
      tick(249);
      httpMock.expectNone(RUTA_TICKETS);

      tick(1);
      const peticiones = httpMock.match(RUTA_TICKETS);
      expect(peticiones.length).toBe(1);
      // El refresco relee solo la lista: no vuelve a pedir catálogos (§5.4).
      httpMock.expectNone(RUTA_CATALOGOS);

      peticiones[0].flush(TICKETS);
      tick();
      fixture.detectChanges();

      httpMock.expectNone(RUTA_TICKETS);
    }));

    it('no enciende cargandoTablero y pinta la tarjeta nueva sin placeholder', fakeAsync(() => {
      responderArranque(CATALOGOS_RETIRO, TICKETS);
      expect(componente.cargandoTablero()).toBe(false);

      const nuevo = ticketRetiro(9, 1, 'En revisión');
      tiempoReal.emitirCambio(['pedidos'], 'alta');
      tick(250);

      const peticion = httpMock.expectOne(RUTA_TICKETS);
      // En vuelo: ni estado de carga ni tablero vacío.
      expect(componente.cargandoTablero()).toBe(false);
      expect(idsVisibles().length).toBe(TICKETS.length);
      expect(fixture.nativeElement.textContent).not.toContain('Cargando tablero');

      peticion.flush([nuevo, ...TICKETS]);
      tick();
      fixture.detectChanges();

      expect(componente.cargandoTablero()).toBe(false);
      expect(componente.errorTablero()).toBeNull();
      expect(componente.tickets().some((ticket) => ticket.ticket_id === 9)).toBe(true);
      expect(tarjetaDe(9)).toBeTruthy();
      expect(
        fixture.nativeElement.querySelector('a[href="/tickets/9"]'),
      ).not.toBeNull();
    }));

    it('conserva filtroPeriodo, orden, búsqueda, scroll y columnas durante el refresco', fakeAsync(() => {
      const iniciales = ticketsDeHoy();
      responderArranque(CATALOGOS_RETIRO, iniciales);
      componente.filtroPeriodo.set('hoy');
      componente.orden.set('antiguos');
      componente.busqueda.set('papel');
      fixture.detectChanges();

      const host = fixture.nativeElement as HTMLElement;
      host.style.display = 'block';
      host.style.height = '100px';
      host.style.overflowY = 'auto';
      host.scrollTop = 40;
      const scrollAntes = host.scrollTop;
      const visiblesAntes = idsVisibles();
      expect(visiblesAntes).toEqual([501]);

      tiempoReal.emitirCambio(['pedidos'], 'edicion');
      tick(250);
      const peticion = httpMock.expectOne(RUTA_TICKETS);

      // Mientras la relectura está en vuelo, las columnas siguen compuestas.
      fixture.detectChanges();
      expect(componente.cargandoTablero()).toBe(false);
      expect(idsVisibles()).toEqual(visiblesAntes);
      expect(host.scrollTop).toBe(scrollAntes);
      expect(componente.filtroPeriodo()).toBe('hoy');
      expect(componente.orden()).toBe('antiguos');
      expect(componente.busqueda()).toBe('papel');

      peticion.flush([
        ...iniciales,
        ticketPeriodo(503, 1, fechaIsoLocal(new Date()), 1, 'Solicitud de papel'),
      ]);
      tick();
      fixture.detectChanges();

      expect(componente.filtroPeriodo()).toBe('hoy');
      expect(componente.orden()).toBe('antiguos');
      expect(componente.busqueda()).toBe('papel');
      expect(host.scrollTop).toBe(scrollAntes);
      // El nuevo pedido entra con los mismos filtros activos.
      expect(idsVisibles()).toEqual([501, 503]);
    }));

    it('un frame inventario también refresca el tablero y actualiza la etiqueta', fakeAsync(() => {
      responderArranque(CATALOGOS_013, TICKETS_013);
      expect(tarjetaDe(5)?.etiquetaProceso).toBe('Retirado');

      const actualizados = TICKETS_013.map((ticket) =>
        ticket.ticket_id === 5
          ? {
              ...ticket,
              etiqueta_proceso: 'Entregado',
              explicacion_proceso: 'Entregado: confirmado por el solicitante.',
            }
          : ticket,
      );

      tiempoReal.emitirCambio(['inventario'], 'movimiento');
      tick(250);
      const peticion = httpMock.expectOne(RUTA_TICKETS);
      peticion.flush(actualizados);
      tick();
      fixture.detectChanges();

      expect(tarjetaDe(5)?.etiquetaProceso).toBe('Entregado');
      expect(fixture.nativeElement.textContent).toContain('Entregado');
    }));

    it('una resincronización comparte el agrupador con un frame de la misma ráfaga', fakeAsync(() => {
      responderArranque();

      tiempoReal.emitirCambio(['pedidos'], 'aprobacion');
      tiempoReal.emitirResincronizacion();
      tick(250);

      const peticiones = httpMock.match(RUTA_TICKETS);
      expect(peticiones.length).toBe(1);

      peticiones[0].flush(TICKETS);
      tick();
    }));

    it('un fallo de la recarga conserva las tarjetas y no muestra el error global', fakeAsync(() => {
      responderArranque(CATALOGOS_013, TICKETS_013);
      const antes = componente.tickets();

      tiempoReal.emitirCambio(['pedidos'], 'retiro');
      tick(250);
      httpMock
        .expectOne(RUTA_TICKETS)
        .flush('Falla', { status: 500, statusText: 'Server Error' });
      tick();
      fixture.detectChanges();

      expect(componente.tickets()).toBe(antes);
      expect(componente.errorTablero()).toBeNull();
      expect(componente.cargandoTablero()).toBe(false);
      expect(idsVisibles().length).toBe(TICKETS_013.length);
      expect(fixture.nativeElement.textContent).not.toContain(
        'No se pudo cargar el tablero',
      );

      // El agrupador quedó libre: una nueva invalidación vuelve a releer.
      tiempoReal.emitirCambio(['pedidos'], 'edicion');
      tick(250);
      httpMock.expectOne(RUTA_TICKETS).flush(TICKETS_013);
      tick();
    }));

    it('ngOnDestroy cancela las suscripciones y el agrupador', fakeAsync(() => {
      responderArranque();
      expect(tiempoReal.suscripcionesActivas).toBe(2);

      // Deja un refresco programado y destruye antes de que dispare.
      tiempoReal.emitirCambio(['pedidos'], 'alta');
      tick(100);
      fixture.destroy();

      expect(tiempoReal.suscripcionesActivas).toBe(0);

      tiempoReal.emitirCambio(['pedidos'], 'alta');
      tiempoReal.emitirResincronizacion();
      tick(1_000);
      httpMock.expectNone(RUTA_TICKETS);
    }));
  });

  /**
   * Feature 029, enmienda EC (T17, AC-29): el tablero sustituye el marcador
   * «Cargando tablero…» por un esqueleto `kanban` de tres columnas con dos
   * tarjetas cada una. El modal de alta conserva su propio marcador —«Cargando
   * catálogos…»— y no recibe esqueleto; el refresco silencioso de la 028 no lo
   * enciende (AC-33).
   */
  describe('estados de carga del tablero (Feature 029, enmienda EC)', () => {
    /** Esqueleto del tablero, o `undefined` si no está renderizado. */
    function esqueletoTablero(): HTMLElement | undefined {
      return (
        Array.from(
          (fixture.nativeElement as HTMLElement).querySelectorAll(
            'app-esqueleto[data-variante="kanban"]',
          ),
        ) as HTMLElement[]
      )[0];
    }

    it('AC-29: durante la carga pinta el kanban de tres columnas con dos tarjetas cada una', () => {
      const esqueleto = esqueletoTablero();
      expect(esqueleto).withContext('esqueleto del tablero').toBeTruthy();
      expect(esqueleto!.textContent).toContain('Cargando tablero de pedidos');

      const columnas = Array.from(
        esqueleto!.querySelectorAll('[data-esqueleto-pieza]'),
      );
      expect(columnas.length).toBe(3);
      for (const columna of columnas) {
        expect(
          columna.querySelectorAll('[data-esqueleto-tarjeta]').length,
        ).toBe(2);
      }

      // El marcador antiguo deja de existir (AC-32, parcial).
      expect(fixture.nativeElement.textContent).not.toContain('Cargando tablero…');

      responderArranque();

      // Al resolverse la lectura el esqueleto desaparece y se pinta el tablero.
      expect(esqueletoTablero()).toBeUndefined();
      expect(
        fixture.nativeElement.querySelector('[data-testid="tablero-pedidos"]'),
      ).not.toBeNull();
    });

    it('AC-29: el modal conserva «Cargando catálogos…» y no recibe esqueleto', () => {
      componente.abrirModal();
      fixture.detectChanges();

      const dialogo: HTMLElement =
        fixture.nativeElement.querySelector('dialog');
      expect(componente.cargandoCatalogos()).toBe(true);
      expect(dialogo.textContent).toContain('Cargando catálogos…');
      expect(dialogo.querySelector('app-esqueleto')).toBeNull();
      // El esqueleto del tablero convive con el modal, pero fuera del diálogo.
      expect(esqueletoTablero()).toBeTruthy();

      // Resuelve el catálogo que pidió el modal y el arranque del tablero.
      const catalogos = httpMock.match(RUTA_CATALOGOS);
      expect(catalogos.length).toBe(2);
      for (const peticion of catalogos) {
        peticion.flush(CATALOGOS);
      }
      httpMock.expectOne(RUTA_TICKETS).flush(TICKETS);
      fixture.detectChanges();

      expect(componente.cargandoTablero()).toBe(false);
      expect(esqueletoTablero()).toBeUndefined();
    });
  });

  /**
   * Feature 016, T11 (AC-13): la tarjeta presenta `accion_pendiente` con color
   * **más** texto e icono. El color es refuerzo, nunca el único portador del
   * significado; `esperar_stock` es una señal neutra de estado y no una acción
   * pendiente. Ajuste visual 29/Nov/2026: las acciones van en una franja de
   * color a todo el ancho en la parte superior de la tarjeta y `esperar_stock`
   * queda como insignia neutra después de la etapa. La insignia se actualiza
   * con el refresco de la 028 sin recargar y sin alterar la estructura de tres
   * columnas.
   */
  describe('insignia de acción pendiente en la tarjeta (Feature 016, T11, AC-13)', () => {
    /** Busca una tarjeta por el id de su ticket, aplanando las columnas. */
    function tarjetaDe(ticketId: number) {
      return componente
        .columnas()
        .flatMap((columna) => columna.tarjetas)
        .find((tarjeta) => tarjeta.ticket.ticket_id === ticketId)!;
    }

    /** Franja de acción renderizada al principio de la tarjeta, si existe. */
    function insigniaDe(ticketId: number): HTMLElement | null {
      return fixture.nativeElement.querySelector(
        `a[href="/tickets/${ticketId}"] [data-testid="insignia-accion"]`,
      );
    }

    /** Insignia neutra de stock (`esperar_stock`), si existe. */
    function insigniaStockDe(ticketId: number): HTMLElement | null {
      return fixture.nativeElement.querySelector(
        `a[href="/tickets/${ticketId}"] [data-testid="insignia-estado-stock"]`,
      );
    }

    /** Etiqueta de proceso dentro del enlace de la tarjeta. */
    function etapaDe(enlace: HTMLElement): HTMLElement {
      return Array.from(enlace.querySelectorAll('p')).find((parrafo) =>
        (parrafo.textContent ?? '').includes('Etapa del proceso'),
      ) as HTMLElement;
    }

    function enlaceDe(ticketId: number): HTMLAnchorElement {
      return fixture.nativeElement.querySelector(`a[href="/tickets/${ticketId}"]`);
    }

    it('aprobar: insignia ámbar con frase e icono accesible', () => {
      responderArranque(CATALOGOS_RETIRO, [ticketConAccion(601, 'aprobar', 1)]);

      const tarjeta = tarjetaDe(601);
      expect(tarjeta.accionPendiente).toBe('aprobar');
      expect(tarjeta.textoAccion).toBe('Pendiente de tu aprobación');
      expect(tarjeta.claseAccion).toContain('amber');
      expect(tarjeta.iconoAccion).toBe('espera');
      expect(tarjeta.esAccion).toBe(true);

      const insignia = insigniaDe(601);
      expect(insignia).not.toBeNull();
      // Texto visible: el color no es el único indicador.
      expect(insignia!.textContent).toContain('Pendiente de tu aprobación');
      // El icono no compite con el texto para el lector de pantalla.
      expect(insignia!.querySelector('app-icono[data-icono="espera"]')).not.toBeNull();
    });

    it('retirar: insignia verde con «Pendiente de retiro»', () => {
      responderArranque(CATALOGOS_RETIRO, [ticketConAccion(602, 'retirar', 2)]);

      const tarjeta = tarjetaDe(602);
      expect(tarjeta.accionPendiente).toBe('retirar');
      expect(tarjeta.textoAccion).toBe('Pendiente de retiro');
      expect(tarjeta.claseAccion).toContain('emerald');
      expect(tarjeta.iconoAccion).toBe('retirar');

      expect(insigniaDe(602)?.textContent).toContain('Pendiente de retiro');
    });

    it('confirmar_entrega: insignia primaria con «Pendiente de confirmar entrega»', () => {
      responderArranque(CATALOGOS_RETIRO, [
        ticketConAccion(603, 'confirmar_entrega', 3),
      ]);

      const tarjeta = tarjetaDe(603);
      expect(tarjeta.accionPendiente).toBe('confirmar_entrega');
      expect(tarjeta.textoAccion).toBe('Pendiente de confirmar entrega');
      expect(tarjeta.claseAccion).toContain('bg-[#1a5296]/10');
      expect(tarjeta.claseAccion).toContain('text-[#1a5296]');
      expect(tarjeta.iconoAccion).toBe('confirmar');

      expect(insigniaDe(603)?.textContent).toContain(
        'Pendiente de confirmar entrega',
      );
    });

    it('esperar_stock: insignia neutra después de la etapa, no una acción', () => {
      responderArranque(CATALOGOS_RETIRO, [
        ticketConAccion(604, 'esperar_stock', 2),
      ]);

      const tarjeta = tarjetaDe(604);
      expect(tarjeta.accionPendiente).toBe('esperar_stock');
      expect(tarjeta.textoAccion).toBe('Esperando stock');
      expect(tarjeta.claseAccion).toContain('slate');
      expect(tarjeta.esAccion).toBe(false);
      expect(tarjeta.textoAccion).not.toContain('Pendiente');
      // La descripción accesible incluye la frase como estado, no como acción.
      expect(tarjeta.descripcionAccesible).toContain('Esperando stock');
      expect(tarjeta.descripcionAccesible).not.toContain('Acción pendiente');

      // No se pinta franja de acción en la parte superior.
      expect(insigniaDe(604)).toBeNull();

      const enlace = enlaceDe(604);
      const neutra = insigniaStockDe(604)!;
      expect(neutra).not.toBeNull();
      expect(neutra.textContent).toContain('Esperando stock');
      // Sin el tratamiento de franja a todo el ancho.
      expect(neutra.classList).not.toContain('-mx-4');
      expect(neutra.classList).not.toContain('-mt-4');
      expect(neutra.classList).not.toContain('rounded-t-lg');
      // Queda después de la etiqueta de proceso, no al principio.
      const etapa = etapaDe(enlace);
      expect(
        etapa.compareDocumentPosition(neutra) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      expect(enlace.firstElementChild).not.toBe(neutra);
      // El icono sigue siendo decorativo.
      expect(neutra.querySelector('app-icono[data-icono="reloj"]')).not.toBeNull();
    });

    it('sin acción: no pinta insignia ni añade frase a la descripción', () => {
      responderArranque(CATALOGOS_RETIRO, [ticketConAccion(605, null, 2)]);

      const tarjeta = tarjetaDe(605);
      expect(tarjeta.accionPendiente).toBeNull();
      expect(tarjeta.textoAccion).toBe('');
      expect(tarjeta.claseAccion).toBe('');
      expect(tarjeta.iconoAccion).toBeNull();
      expect(tarjeta.esAccion).toBe(false);
      expect(insigniaDe(605)).toBeNull();
      expect(insigniaStockDe(605)).toBeNull();
      expect(tarjeta.descripcionAccesible).not.toContain('Acción pendiente');
      expect(tarjeta.descripcionAccesible).not.toContain('Esperando stock');

      const etiqueta = enlaceDe(605).getAttribute('aria-label') ?? '';
      expect(etiqueta).not.toContain('Acción pendiente');
    });

    it('la descripción accesible de la tarjeta incluye la frase de la insignia', () => {
      responderArranque(CATALOGOS_RETIRO, [
        ticketConAccion(606, 'confirmar_entrega', 3),
      ]);

      const tarjeta = tarjetaDe(606);
      expect(tarjeta.descripcionAccesible).toContain('Pendiente de confirmar entrega');
      expect(tarjeta.descripcionAccesible).toContain('Acción pendiente');

      const etiqueta = enlaceDe(606).getAttribute('aria-label') ?? '';
      expect(etiqueta).toContain('Pendiente de confirmar entrega');
    });

    it('la franja de acción encabeza la tarjeta, antes de prioridad y asunto', () => {
      responderArranque(CATALOGOS_RETIRO, [ticketConAccion(607, 'retirar', 2)]);

      const tablero = fixture.nativeElement.querySelector(
        '[data-testid="tablero-pedidos"]',
      ) as HTMLElement;
      expect(tablero.children.length).toBe(3);

      const enlace = enlaceDe(607);
      const franja = insigniaDe(607)!;
      // Primera hija del enlace: encabeza la tarjeta y se extiende a los bordes.
      expect(enlace.firstElementChild).toBe(franja);
      expect(franja.classList).toContain('-mx-4');
      expect(franja.classList).toContain('-mt-4');
      expect(franja.classList).toContain('rounded-t-lg');
      expect(franja.classList).toContain('border-b');
      expect(franja.textContent).toContain('Pendiente de retiro');
      expect(franja.querySelector('app-icono[data-icono="retirar"]')).not.toBeNull();

      // Antes de la fila de prioridad/#id y del asunto.
      const filaPrioridad = enlace.querySelector(
        'div.flex.justify-between.items-start',
      ) as HTMLElement;
      const asunto = enlace.querySelector('h4') as HTMLElement;
      expect(filaPrioridad).not.toBeNull();
      expect(asunto).not.toBeNull();
      expect(
        franja.compareDocumentPosition(filaPrioridad) &
          Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      expect(
        franja.compareDocumentPosition(asunto) &
          Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();

      // La etapa de proceso queda separada, después de la franja.
      const etapa = etapaDe(enlace);
      expect(etapa).not.toBeNull();
      expect(
        franja.compareDocumentPosition(etapa) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();

      // Sigue siendo un enlace de solo lectura, sin controles de mutación.
      expect(enlace.tagName).toBe('A');
      expect(enlace.querySelector('button, select, input, textarea')).toBeNull();
    });

    it('un refresco de la 028 actualiza la insignia del mismo ticket sin recargar', fakeAsync(() => {
      responderArranque(CATALOGOS_RETIRO, [ticketConAccion(608, null, 2)]);
      expect(insigniaDe(608)).toBeNull();
      const columnasAntes = componente.columnas().length;
      expect(columnasAntes).toBe(3);

      tiempoReal.emitirCambio(['inventario'], 'movimiento');
      tick(250);

      // El refresco relee solo la lista: los catálogos no se vuelven a pedir.
      httpMock.expectNone(RUTA_CATALOGOS);
      const peticion = httpMock.expectOne(RUTA_TICKETS);
      expect(componente.cargandoTablero()).toBe(false);
      peticion.flush([ticketConAccion(608, 'retirar', 2)]);
      tick();
      fixture.detectChanges();

      expect(insigniaDe(608)?.textContent).toContain('Pendiente de retiro');
      // La misma tarjeta se actualiza, sin duplicarse ni recargar la vista.
      expect(
        fixture.nativeElement.querySelectorAll('a[href="/tickets/608"]').length
      ).toBe(1);
      expect(componente.tickets().length).toBe(1);
      expect(componente.columnas().length).toBe(columnasAntes);
    }));
  });

  /**
   * Feature 031, T10/AC-14/AC-15/AC-16: auditoría de F-06. La medición real con
   * A/B/S en 4200/8080 se registra en T15; aquí se monta el tablero y su modal
   * de alta en 320 px y en los 288 px útiles del `main`.
   */
  describe('responsive a 320 px (Feature 031, T10)', () => {
    it('F-06: la raíz del tablero no desborda a 320/288 px', () => {
      responderArranque();

      for (const ancho of [320, 288]) {
        const host = fixture.nativeElement as HTMLElement;
        host.style.display = 'block';
        host.style.width = `${ancho}px`;
        void host.offsetWidth;

        expect(host.clientWidth).withContext(`${ancho} px`).toBe(ancho);
        expect(host.scrollWidth)
          .withContext(`${ancho} px`)
          .toBeLessThanOrEqual(host.clientWidth);
      }
    });

    it('F-06: el modal de alta cabe a 320 px con scroll interno', () => {
      abrirConCatalogos();
      const dialogo = componente.dialogo().nativeElement;
      dialogo.style.width = '320px';
      fixture.detectChanges();
      void dialogo.offsetWidth;

      expect(dialogo.scrollWidth).toBeLessThanOrEqual(dialogo.clientWidth);
      expect(
        dialogo.classList.contains('max-h-[calc(100dvh-2rem)]'),
      ).toBeTrue();
      expect(dialogo.classList.contains('overflow-y-auto')).toBeTrue();
      expect(dialogo.clientHeight).toBeLessThanOrEqual(
        window.innerHeight - 32,
      );
    });

    /**
     * Corrección post-smoke (07/Dic/2026): «+ Crear pedido» cabe en una línea y
     * la cabecera puede envolverlo cuando el título compite por el ancho.
     */
    it('el botón «+ Crear pedido» no parte su etiqueta', () => {
      responderArranque();
      const host = fixture.nativeElement as HTMLElement;
      const boton = Array.from(
        host.querySelectorAll<HTMLButtonElement>('button'),
      ).find((candidato) =>
        (candidato.textContent ?? '').includes('Crear pedido'),
      );

      expect(boton).not.toBeNull();
      expect(boton!.classList.contains('whitespace-nowrap')).toBeTrue();
      expect(boton!.parentElement!.classList.contains('flex-wrap')).toBeTrue();
    });
  });
});
