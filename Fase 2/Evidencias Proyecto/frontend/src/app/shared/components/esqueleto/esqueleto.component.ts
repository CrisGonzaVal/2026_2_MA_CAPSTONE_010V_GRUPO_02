import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
} from '@angular/core';

import {
  CLASES_COLUMNAS,
  COLUMNAS_POR_VARIANTE,
  FILAS_POR_VARIANTE,
} from './esqueleto';
import type { VarianteEsqueleto } from './esqueleto';

/**
 * Esqueleto de carga accesible (Feature 029, enmienda EC, D-16…D-21).
 *
 * Cada instancia es una única región `role="status"` con `aria-live="polite"`
 * cuyo único contenido accesible es la etiqueta `sr-only`. Todas las formas
 * viven dentro de un subárbol `aria-hidden="true"`, no hay `aria-busy` en la
 * región viva y no existen descendientes enfocables. La silueta se dibuja solo
 * con Tailwind (`animate-pulse` + `motion-reduce:animate-none`), sin `styles`,
 * `styleUrl` ni animaciones propias.
 *
 * `filas`/`columnas` distinguen «sin valor» (`null`) de un `0` explícito; el
 * valor efectivo sale del mapa por variante.
 */
@Component({
  selector: 'app-esqueleto',
  standalone: true,
  templateUrl: './esqueleto.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    class: 'block',
    '[attr.data-variante]': 'variante()',
    role: 'status',
    'aria-live': 'polite',
  },
})
export class EsqueletoComponent {
  readonly variante = input.required<VarianteEsqueleto>();
  readonly filas = input<number | null>(null);
  readonly columnas = input<number | null>(null);
  readonly etiqueta = input.required<string>();

  readonly filasEfectivas = computed(() =>
    Math.max(0, this.filas() ?? FILAS_POR_VARIANTE[this.variante()]),
  );

  readonly columnasEfectivas = computed(() =>
    Math.max(0, this.columnas() ?? COLUMNAS_POR_VARIANTE[this.variante()]),
  );

  readonly piezas = computed(() => Array.from({ length: this.filasEfectivas() }));

  readonly columnasKanban = computed(() =>
    Array.from({ length: this.columnasEfectivas() }),
  );

  readonly celdas = computed(() => Array.from({ length: this.columnasEfectivas() }));

  readonly claseColumnas = computed(
    () => CLASES_COLUMNAS[this.columnasEfectivas()] ?? 'md:grid-cols-4',
  );

  readonly clasesRejilla = computed(() => `grid gap-4 ${this.claseColumnas()}`);
}
