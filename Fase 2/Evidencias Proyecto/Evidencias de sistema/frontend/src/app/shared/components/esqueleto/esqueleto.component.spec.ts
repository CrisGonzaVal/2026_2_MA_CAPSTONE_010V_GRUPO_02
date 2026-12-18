import { ComponentFixture, TestBed } from '@angular/core/testing';

import { EsqueletoComponent } from './esqueleto.component';
import type { VarianteEsqueleto } from './esqueleto';

/**
 * Contrato de `<app-esqueleto>` (Feature 029, enmienda EC, AC-22…AC-26).
 *
 * Las pruebas afirman la variante, los hooks y los conteos de §13.6.2, no la
 * geometría (D-25). La sonda de tipos con `@ts-expect-error` mantiene la unión
 * cerrada: si se relaja, `tsc` falla con TS2578 por la directiva sin usar.
 */
describe('EsqueletoComponent', () => {
  let fixture: ComponentFixture<EsqueletoComponent>;

  const VARIANTES: VarianteEsqueleto[] = [
    'tarjetas',
    'tabla',
    'lista',
    'detalle',
    'formulario',
    'kanban',
  ];

  /** Conteos fijados en spec §13.6.2, no leídos de la implementación. */
  const PIEZAS_POR_DEFECTO: Array<[VarianteEsqueleto, number]> = [
    ['tarjetas', 4],
    ['tabla', 6],
    ['lista', 6],
    ['detalle', 3],
    ['formulario', 4],
    ['kanban', 3],
  ];

  function crear(
    variante: VarianteEsqueleto,
    opciones: { filas?: number; columnas?: number; etiqueta?: string } = {},
  ): void {
    fixture = TestBed.createComponent(EsqueletoComponent);
    fixture.componentRef.setInput('variante', variante);
    fixture.componentRef.setInput('etiqueta', opciones.etiqueta ?? 'Cargando bloque');
    if (opciones.filas !== undefined) {
      fixture.componentRef.setInput('filas', opciones.filas);
    }
    if (opciones.columnas !== undefined) {
      fixture.componentRef.setInput('columnas', opciones.columnas);
    }
    fixture.detectChanges();
  }

  function host(): HTMLElement {
    return fixture.nativeElement as HTMLElement;
  }

  function piezas(): HTMLElement[] {
    return Array.from(host().querySelectorAll<HTMLElement>('[data-esqueleto-pieza]'));
  }

  function tarjetas(): HTMLElement[] {
    return Array.from(host().querySelectorAll<HTMLElement>('[data-esqueleto-tarjeta]'));
  }

  function decorativo(): HTMLElement {
    return host().querySelector<HTMLElement>('[aria-hidden="true"]') as HTMLElement;
  }

  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [EsqueletoComponent] }).compileComponents();
  });

  describe('contrato del host', () => {
    it('publica data-variante en el host para las seis variantes', () => {
      for (const variante of VARIANTES) {
        crear(variante);

        expect(host().getAttribute('data-variante')).withContext(variante).toBe(variante);
      }
    });

    it('es una única región de estado sin aria-busy ni regiones anidadas', () => {
      for (const variante of VARIANTES) {
        crear(variante);

        expect(host().getAttribute('role')).withContext(variante).toBe('status');
        expect(host().getAttribute('aria-live')).withContext(variante).toBe('polite');
        expect(host().hasAttribute('aria-busy')).withContext(variante).toBeFalse();
        expect(host().querySelectorAll('[aria-busy]').length).withContext(variante).toBe(0);
        expect(host().querySelectorAll('[role="status"]').length).withContext(variante).toBe(0);
      }
    });

    it('anuncia la etiqueta como único texto accesible', () => {
      crear('tarjetas', { etiqueta: 'Cargando indicadores' });

      const etiqueta = host().querySelectorAll<HTMLElement>('span.sr-only');
      expect(etiqueta.length).toBe(1);
      expect(etiqueta[0].textContent?.trim()).toBe('Cargando indicadores');
      expect(host().textContent?.trim()).toBe('Cargando indicadores');
      expect(decorativo().textContent?.trim()).toBe('');
    });

    it('marca el host como bloque', () => {
      crear('lista');

      expect(host().classList.contains('block')).toBeTrue();
    });
  });

  describe('accesibilidad por instancia', () => {
    it('oculta todas las piezas dentro de un subárbol aria-hidden', () => {
      for (const variante of VARIANTES) {
        crear(variante);

        const total = piezas().length;
        const ocultas = host().querySelectorAll('[aria-hidden="true"] [data-esqueleto-pieza]').length;

        expect(total).withContext(variante).toBeGreaterThan(0);
        expect(ocultas).withContext(variante).toBe(total);
      }
    });

    it('no contiene descendientes enfocables', () => {
      for (const variante of VARIANTES) {
        crear(variante);

        const enfocables = host().querySelectorAll(
          'a, button, input, select, textarea, [tabindex]',
        );

        expect(enfocables.length).withContext(variante).toBe(0);
      }
    });
  });

  describe('variantes, hooks y conteos', () => {
    it('renderiza las seis variantes con sus piezas por defecto', () => {
      for (const [variante, esperadas] of PIEZAS_POR_DEFECTO) {
        crear(variante);

        expect(piezas().length).withContext(variante).toBe(esperadas);
        expect(decorativo()).withContext(variante).not.toBeNull();
      }
    });

    it('solo el tablero usa data-esqueleto-tarjeta, con filas tarjetas por columna', () => {
      for (const variante of VARIANTES) {
        crear(variante);

        if (variante !== 'kanban') {
          expect(tarjetas().length).withContext(variante).toBe(0);
          continue;
        }

        expect(piezas().length).toBe(3);
        expect(tarjetas().length).toBe(6);
        for (const columna of piezas()) {
          expect(columna.querySelectorAll('[data-esqueleto-tarjeta]').length).toBe(2);
        }
      }
    });

    it('respeta filas explícitas en todas las variantes', () => {
      const casos: Array<[VarianteEsqueleto, number]> = [
        ['tarjetas', 2],
        ['tabla', 3],
        ['lista', 2],
        ['detalle', 5],
        ['formulario', 3],
        ['kanban', 4],
      ];

      for (const [variante, filas] of casos) {
        crear(variante, { filas });

        expect(piezas().length).withContext(variante).toBe(
          variante === 'kanban' ? 3 : filas,
        );
      }
    });

    it('respeta columnas explícitas en la tabla y en el tablero', () => {
      crear('tabla', { filas: 2, columnas: 2 });

      expect(piezas().length).toBe(2);
      for (const fila of piezas()) {
        expect(fila.children.length).toBe(2);
      }

      crear('kanban', { filas: 3, columnas: 4 });

      expect(piezas().length).toBe(4);
      expect(tarjetas().length).toBe(12);
      for (const columna of piezas()) {
        expect(columna.querySelectorAll('[data-esqueleto-tarjeta]').length).toBe(3);
      }
    });

    it('usa cuatro columnas por defecto en las filas de la tabla', () => {
      crear('tabla');

      for (const fila of piezas()) {
        expect(fila.children.length).toBe(4);
      }
    });
  });

  describe('movimiento', () => {
    it('usa animate-pulse y motion-reduce:animate-none en las formas', () => {
      for (const variante of VARIANTES) {
        crear(variante);

        const clases = decorativo().classList;
        expect(clases.contains('animate-pulse')).withContext(variante).toBeTrue();
        expect(clases.contains('motion-reduce:animate-none')).withContext(variante).toBeTrue();
      }
    });
  });

  describe('tipos', () => {
    it('sonda de la unión cerrada: una variante inventada no compila', () => {
      // @ts-expect-error 'desconocida' no pertenece a VarianteEsqueleto
      const varianteInvalida: VarianteEsqueleto = 'desconocida';

      expect(varianteInvalida).toBe('desconocida');
    });
  });
});
