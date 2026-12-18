import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  TestRequest,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';

import { URL_API } from '../../../shared/config/url-api';
import {
  FacturaCompra,
  OrdenCompra,
  Sede,
} from '../../../shared/interfaces';
import { ListaOrdenesComponent } from './lista-ordenes.component';

const SEDES: Sede[] = [
  { sede_id: 3, nombre: 'Sede Norte', direccion: null, institucion_id: 'INST01', activo: true },
];

const FACTURA: FacturaCompra = {
  factura_compra_id: 5,
  orden_compra_id: 21,
  proveedor_id: 1,
  numero_factura: 'F-2026-001',
  fecha_factura: '2026-11-02',
  monto_total: '150.00',
  observaciones: null,
  fecha_registro: '2026-11-03T10:10:00',
};

function orden(sobrescribir: Partial<OrdenCompra> = {}): OrdenCompra {
  return {
    orden_compra_id: 21,
    numero_oc: null,
    institucion_id: 'INST01',
    sede_id: 3,
    proveedor_id: 1,
    estado: 'Borrador',
    total: '150.00',
    motivo_cancelacion: null,
    cancelado_por_usuario_id: null,
    fecha_creacion: '2026-11-03T10:00:00',
    fecha_emision: null,
    fecha_recepcion: null,
    fecha_cancelacion: null,
    proveedor: {
      proveedor_id: 1,
      rut: '76.543.210-3',
      razon_social: 'Papelera Nacional SpA',
      nombre_fantasia: null,
      giro: null,
      correo: null,
      telefono: null,
      activo: true,
    },
    sede: SEDES[0],
    detalles: [
      {
        detalle_orden_compra_id: 1,
        orden_compra_id: 21,
        producto_id: 7,
        cantidad_solicitada: 10,
        precio_unitario: '15.00',
        producto: null,
      },
    ],
    factura: null,
    ...sobrescribir,
  };
}

/**
 * Feature 020 (T8, AC-3/AC-4/AC-5/AC-12): lista y acciones de OC del Administrador.
 *
 * Seam: el componente con `HttpTestingController`. Se verifica el listado, los
 * filtros como query, las acciones habilitadas por estado, la emisión, la
 * factura (registro y corrección, mismo `PUT`) y la cancelación con motivo.
 */
describe('ListaOrdenesComponent', () => {
  const RUTA_SEDES = `${URL_API}/organizacion/sedes`;
  const RUTA_ORDENES = `${URL_API}/compras/ordenes`;

  let fixture: ComponentFixture<ListaOrdenesComponent>;
  let httpMock: HttpTestingController;
  /** Query de la ruta; el caso de `?exito=` lo sobrescribe antes del primer render. */
  let parametrosConsulta: Record<string, string>;

  beforeEach(async () => {
    parametrosConsulta = {};
    await TestBed.configureTestingModule({
      imports: [ListaOrdenesComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: {
            get snapshot() {
              return { queryParamMap: convertToParamMap(parametrosConsulta) };
            },
          },
        },
      ],
    }).compileComponents();

    httpMock = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(ListaOrdenesComponent);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  function texto(): string {
    return (fixture.nativeElement as HTMLElement).textContent ?? '';
  }

  function peticionOrdenes(): TestRequest {
    return httpMock.expectOne((peticion) => peticion.url === RUTA_ORDENES);
  }

  function montar(ordenes: OrdenCompra[] = [orden()]): void {
    fixture.detectChanges();
    httpMock.expectOne(RUTA_SEDES).flush(SEDES);
    peticionOrdenes().flush(ordenes);
    fixture.detectChanges();
  }

  function botonPorAria(prefijo: string): HTMLButtonElement | undefined {
    return Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((b) => (b.getAttribute('aria-label') ?? '').startsWith(prefijo));
  }

  it('AC-3: carga sedes y órdenes al inicializar, sin filtros', () => {
    fixture.detectChanges();
    httpMock.expectOne(RUTA_SEDES).flush(SEDES);
    const peticion = peticionOrdenes();
    expect(peticion.request.method).toBe('GET');
    expect(peticion.request.params.keys()).toEqual([]);
    peticion.flush([orden()]);
    fixture.detectChanges();

    expect(texto()).toContain('Papelera Nacional SpA');
    expect(texto()).toContain('Borrador');
  });

  it('AC-3: los filtros de estado y sede viajan como query', () => {
    montar();
    fixture.componentInstance.cambiarFiltroEstado('Facturada');
    const porEstado = peticionOrdenes();
    expect(porEstado.request.params.get('estado')).toBe('Facturada');
    porEstado.flush([]);
    fixture.detectChanges();

    fixture.componentInstance.cambiarFiltroSede('3');
    const porSede = peticionOrdenes();
    expect(porSede.request.params.get('estado')).toBe('Facturada');
    expect(porSede.request.params.get('sede_id')).toBe('3');
    porSede.flush([]);
    fixture.detectChanges();
  });

  it('AC-3/AC-12: el borrador ofrece editar, emitir y cancelar', () => {
    montar([orden({ estado: 'Borrador' })]);
    expect(botonPorAria('Emitir orden')).toBeTruthy();
    expect(botonPorAria('Cancelar orden')).toBeTruthy();
    const editar = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('a'),
    ).find((a) => (a.textContent ?? '').includes('Editar'));
    expect(editar?.getAttribute('href')).toBe('/compras/21/editar');
  });

  it('AC-4: emitir pasa la fila a Emitida con su número', () => {
    montar([orden({ estado: 'Borrador' })]);
    botonPorAria('Emitir orden')?.click();
    fixture.detectChanges();

    const peticion = httpMock.expectOne(`${RUTA_ORDENES}/21/emitir`);
    expect(peticion.request.method).toBe('POST');
    peticion.flush(
      orden({ estado: 'Emitida', numero_oc: 'OC-2026-000021', fecha_emision: '2026-11-03T11:00:00' }),
    );
    fixture.detectChanges();

    expect(texto()).toContain('OC-2026-000021');
    expect(texto()).toContain('Emitida');
    expect(texto().toLowerCase()).toContain('emitida');
  });

  it('AC-5: registrar factura abre el modal, hace PUT y pasa a Facturada', () => {
    montar([orden({ estado: 'Emitida', numero_oc: 'OC-2026-000021' })]);
    botonPorAria('Registrar factura')?.click();
    fixture.detectChanges();

    expect(
      (fixture.nativeElement as HTMLElement).querySelector('[role="dialog"]'),
    ).toBeTruthy();

    fixture.componentInstance.formularioFactura.patchValue({
      numero_factura: 'F-2026-001',
      fecha_factura: '2026-11-02',
      monto_total: 150,
      observaciones: 'Conforme',
    });
    fixture.detectChanges();
    const boton = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((b) => (b.textContent ?? '').includes('Registrar factura'));
    boton?.click();
    fixture.detectChanges();

    const peticion = httpMock.expectOne(`${RUTA_ORDENES}/21/factura`);
    expect(peticion.request.method).toBe('PUT');
    expect(peticion.request.body).toEqual({
      numero_factura: 'F-2026-001',
      fecha_factura: '2026-11-02',
      monto_total: 150,
      observaciones: 'Conforme',
    });
    peticion.flush(FACTURA);
    fixture.detectChanges();

    expect(texto()).toContain('Facturada');
    expect(texto()).toContain('F-2026-001');
  });

  it('AC-5: en Facturada el botón corrige la misma factura con PUT', () => {
    montar([
      orden({ estado: 'Facturada', numero_oc: 'OC-2026-000021', factura: FACTURA }),
    ]);
    botonPorAria('Editar factura')?.click();
    fixture.detectChanges();

    fixture.componentInstance.formularioFactura.patchValue({ monto_total: 175 });
    fixture.detectChanges();
    const boton = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((b) => (b.textContent ?? '').includes('Guardar factura'));
    boton?.click();
    fixture.detectChanges();

    const peticion = httpMock.expectOne(`${RUTA_ORDENES}/21/factura`);
    expect(peticion.request.method).toBe('PUT');
    expect(peticion.request.body.monto_total).toBe(175);
    peticion.flush({ ...FACTURA, monto_total: '175.00' });
    fixture.detectChanges();

    expect(texto()).toContain('Facturada');
  });

  it('AC-10: un 422 de factura muestra el campo culpable en la alerta', () => {
    montar([orden({ estado: 'Emitida', numero_oc: 'OC-2026-000021' })]);
    botonPorAria('Registrar factura')?.click();
    fixture.detectChanges();

    fixture.componentInstance.formularioFactura.patchValue({
      numero_factura: 'F-2026-001',
      fecha_factura: '2026-11-02',
      monto_total: 150,
      observaciones: '',
    });
    fixture.detectChanges();
    const boton = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((b) => (b.textContent ?? '').includes('Registrar factura'));
    boton?.click();
    fixture.detectChanges();

    httpMock
      .expectOne(`${RUTA_ORDENES}/21/factura`)
      .flush(
        {
          detail: [
            {
              loc: ['body', 'numero_factura'],
              msg: 'String should have at most 50 characters',
              type: 'string_too_long',
            },
          ],
        },
        { status: 422, statusText: 'Unprocessable Entity' },
      );
    fixture.detectChanges();

    expect(texto()).toContain('Número de factura');
    expect(texto()).toContain('No puede superar los 50 caracteres.');
    expect(texto()).toContain('OC-2026-000021');
  });

  it('AC-12: cancelar exige motivo y envía el POST con el texto', () => {
    montar([orden({ estado: 'Emitida', numero_oc: 'OC-2026-000021' })]);
    botonPorAria('Cancelar orden')?.click();
    fixture.detectChanges();

    // Sin motivo no se llama a la API.
    const confirmar = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((b) => (b.textContent ?? '').includes('Confirmar cancelación'));
    confirmar?.click();
    fixture.detectChanges();
    expect(texto()).toContain('El motivo de cancelación es obligatorio.');

    fixture.componentInstance.formularioCancelacion.patchValue({
      motivo_cancelacion: 'Quiebre de stock del proveedor',
    });
    fixture.detectChanges();
    confirmar?.click();
    fixture.detectChanges();

    const peticion = httpMock.expectOne(`${RUTA_ORDENES}/21/cancelar`);
    expect(peticion.request.method).toBe('POST');
    expect(peticion.request.body).toEqual({
      motivo_cancelacion: 'Quiebre de stock del proveedor',
    });
    peticion.flush(
      orden({ estado: 'Cancelada', numero_oc: 'OC-2026-000021', motivo_cancelacion: 'Quiebre de stock del proveedor' }),
    );
    fixture.detectChanges();

    expect(texto()).toContain('Cancelada');
  });

  it('AC-3: una lista vacía muestra el estado vacío', () => {
    montar([]);
    expect(texto()).toContain('No hay órdenes con los filtros actuales');
  });

  // --- Feature 021 (T11, AC-4): plan congelado de la OC ---------------------

  it('AC-4: «Ver pedidos» expande el plan con pedido, solicitante y producto', () => {
    montar([
      orden({
        estado: 'Emitida',
        numero_oc: 'OC-2026-000021',
        plan: [
          {
            orden_compra_ticket_id: 1,
            orden_compra_id: 21,
            ticket_id: 33,
            producto_id: 7,
            cantidad_asignada: 4,
            cantidad_faltante: 2,
            fecha_asignacion: '2026-11-03T10:05:00',
            asunto: 'Reposición de cuadernos',
            estado_nombre: 'EnCurso',
            prioridad_nombre: 'ALTA',
            solicitante_nombre: 'Isabel',
            solicitante_apellido: 'Contreras',
            fecha_creacion: '2026-11-01T09:00:00',
            producto_nombre: 'Cuaderno linedado',
          },
        ],
      }),
    ]);

    botonPorAria('Ver pedidos de la orden')?.click();
    fixture.detectChanges();

    const visible = texto();
    expect(visible).toContain('Pedidos cubiertos por esta OC');
    expect(visible).toContain('#33');
    expect(visible).toContain('Reposición de cuadernos');
    expect(visible).toContain('Contreras, Isabel');
    expect(visible).toContain('Cuaderno linedado');
    expect(visible).toContain('Asignado');
    expect(visible).toContain('Faltante');
  });

  it('AC-4: una OC sin plan muestra el aviso de compra para stock mínimo', () => {
    montar([
      orden({ estado: 'Emitida', numero_oc: 'OC-2026-000021', plan: [] }),
    ]);

    botonPorAria('Ver pedidos de la orden')?.click();
    fixture.detectChanges();

    expect(texto()).toContain(
      'Sin pedidos cubiertos: compra para stock mínimo',
    );
  });

  // ---------------------------------------------------------------------------
  // Feature 029, enmienda EC: estado de carga de la lista (T19; AC-31)
  //
  // La lista sustituye «Cargando órdenes de compra...» por un esqueleto `tabla`
  // de cinco filas y ocho columnas —las de la tabla real—. El aviso de éxito de
  // `?exito=` conserva su propia región `role="status"` y convive con el
  // esqueleto durante la carga: cada región anuncia lo suyo y no se fusionan.
  // ---------------------------------------------------------------------------

  describe('estados de carga de la lista (Feature 029, enmienda EC)', () => {
    /** Esqueleto de la tabla de órdenes, o `null` si no está renderizado. */
    function esqueletoLista(): HTMLElement | null {
      return (fixture.nativeElement as HTMLElement).querySelector<HTMLElement>(
        'app-esqueleto[data-variante="tabla"]',
      );
    }

    it('AC-31: durante la carga la lista es un esqueleto de tabla de ocho columnas', () => {
      fixture.detectChanges();

      const esqueleto = esqueletoLista();
      expect(esqueleto).withContext('esqueleto de la lista').toBeTruthy();
      if (esqueleto === null) {
        return;
      }

      expect(esqueleto.getAttribute('role')).toBe('status');
      expect(esqueleto.textContent).toContain('Cargando órdenes de compra');

      // Cinco filas (`filas = 5`) de ocho celdas cada una (`columnas = 8`).
      const filasEsqueleto = Array.from(
        esqueleto.querySelectorAll<HTMLElement>('[data-esqueleto-pieza]'),
      );
      expect(filasEsqueleto.length).toBe(5);
      expect(filasEsqueleto[0]!.children.length).toBe(8);

      // El marcador antiguo desaparece; la cabecera y los filtros no se mueven.
      const raiz = fixture.nativeElement as HTMLElement;
      expect(texto()).not.toContain('Cargando órdenes de compra...');
      expect(texto()).toContain('Órdenes de compra');
      expect(raiz.querySelector('#lista-estado')).toBeTruthy();
      expect(raiz.querySelector('#lista-sede')).toBeTruthy();
      expect(raiz.querySelector('a[href="/compras/nueva"]')).toBeTruthy();

      // Al resolverse la lectura, el esqueleto se retira y la tabla aparece.
      httpMock.expectOne(RUTA_SEDES).flush(SEDES);
      peticionOrdenes().flush([orden()]);
      fixture.detectChanges();

      expect(esqueletoLista()).toBeNull();
      expect(texto()).toContain('Papelera Nacional SpA');
    });

    it('AC-31: el aviso de éxito de ?exito=creada conserva su región y convive con el esqueleto', () => {
      parametrosConsulta = { exito: 'creada' };
      fixture.detectChanges();

      // Dos regiones vivas distintas durante la carga: aviso y esqueleto.
      const regiones = Array.from(
        (fixture.nativeElement as HTMLElement).querySelectorAll<HTMLElement>(
          '[role="status"]',
        ),
      );
      expect(regiones.length).toBe(2);

      const esqueleto = esqueletoLista();
      expect(esqueleto).withContext('esqueleto de la lista').toBeTruthy();
      if (esqueleto === null) {
        return;
      }
      expect(regiones).toContain(esqueleto);
      expect(esqueleto.textContent).toContain('Cargando órdenes de compra');

      const aviso = regiones.find(
        (region) =>
          region !== esqueleto &&
          (region.textContent ?? '').includes('Orden de compra creada en borrador.'),
      );
      expect(aviso).withContext('aviso de éxito').toBeTruthy();
      expect(aviso).not.toBe(esqueleto);
      expect(esqueleto.contains(aviso!)).toBe(false);
      expect(aviso!.contains(esqueleto)).toBe(false);
      expect(aviso!.getAttribute('aria-live')).toBe('polite');

      // La carga termina: el esqueleto se retira y el aviso sigue en su región.
      httpMock.expectOne(RUTA_SEDES).flush(SEDES);
      peticionOrdenes().flush([orden()]);
      fixture.detectChanges();

      expect(esqueletoLista()).toBeNull();
      expect((fixture.nativeElement as HTMLElement).querySelector('[role="status"]')).toBe(
        aviso!,
      );
      expect(texto()).toContain('Orden de compra creada en borrador.');
    });
  });

  /**
   * Feature 031, T12/AC-14/AC-15/AC-16: auditoría de F-11. La medición real
   * como Administrador en 4200/8080 se registra en T15; aquí se monta la raíz y
   * los overlays de factura y cancelación en 320 px y 288 px.
   */
  describe('responsive a 320 px (Feature 031, T12)', () => {
    it('F-11: la raíz de Órdenes no desborda a 320/288 px', () => {
      montar();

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

    it('AC-16: el overlay de factura cabe a 320 px con scroll interno', () => {
      montar([orden({ estado: 'Emitida', numero_oc: 'OC-2026-000021' })]);
      botonPorAria('Registrar factura')?.click();
      fixture.detectChanges();

      const dialogo = (fixture.nativeElement as HTMLElement).querySelector<HTMLElement>(
        '[role="dialog"]',
      );
      expect(dialogo).not.toBeNull();
      dialogo!.style.width = '288px';
      fixture.detectChanges();
      void dialogo!.offsetWidth;

      expect(dialogo!.scrollWidth).toBeLessThanOrEqual(dialogo!.clientWidth);
      expect(dialogo!.clientHeight).toBeLessThanOrEqual(window.innerHeight - 32);
      expect(
        dialogo!.classList.contains('max-h-[calc(100dvh-2rem)]'),
      ).toBeTrue();
      expect(dialogo!.classList.contains('overflow-y-auto')).toBeTrue();
      expect(dialogo!.scrollHeight).toBeGreaterThan(dialogo!.clientHeight);
    });

    it('AC-16: el overlay de cancelación cabe a 320 px con scroll interno', () => {
      montar([orden({ estado: 'Emitida', numero_oc: 'OC-2026-000021' })]);
      botonPorAria('Cancelar orden')?.click();
      fixture.detectChanges();

      const dialogo = (fixture.nativeElement as HTMLElement).querySelector<HTMLElement>(
        '[role="dialog"]',
      );
      expect(dialogo).not.toBeNull();
      dialogo!.style.width = '288px';
      fixture.detectChanges();
      void dialogo!.offsetWidth;

      expect(dialogo!.scrollWidth).toBeLessThanOrEqual(dialogo!.clientWidth);
      expect(dialogo!.clientHeight).toBeLessThanOrEqual(window.innerHeight - 32);
      expect(
        dialogo!.classList.contains('max-h-[calc(100dvh-2rem)]'),
      ).toBeTrue();
      expect(dialogo!.classList.contains('overflow-y-auto')).toBeTrue();
      expect(dialogo!.scrollHeight).toBeGreaterThan(dialogo!.clientHeight);
    });

    /**
     * Corrección post-smoke (07/Dic/2026): las etiquetas cortas de la columna de
     * acciones no deben partirse en dos líneas cuando la tabla se comprime.
     */
    it('las acciones de la tabla no parten su etiqueta', () => {
      montar([orden({ estado: 'Borrador' })]);

      const controles = Array.from(
        (fixture.nativeElement as HTMLElement).querySelectorAll<HTMLElement>(
          'button, a',
        ),
      );
      for (const etiqueta of ['Ver pedidos', 'Editar', 'Emitir', 'Cancelar']) {
        const control = controles.find(
          (candidato) => (candidato.textContent ?? '').trim() === etiqueta,
        );
        expect(control).withContext(etiqueta).toBeTruthy();
        expect(control!.classList.contains('whitespace-nowrap'))
          .withContext(etiqueta)
          .toBeTrue();
      }
    });

    it('la acción «Facturar» no parte su etiqueta', () => {
      montar([orden({ estado: 'Emitida', numero_oc: 'OC-2026-000021' })]);

      const control = Array.from(
        (fixture.nativeElement as HTMLElement).querySelectorAll<HTMLElement>(
          'button, a',
        ),
      ).find((candidato) => (candidato.textContent ?? '').trim() === 'Facturar');

      expect(control).not.toBeNull();
      expect(control!.classList.contains('whitespace-nowrap')).toBeTrue();
    });
  });
});
