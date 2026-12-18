import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { MARCAS } from '../../config/marca';
import type { VarianteMarca } from '../../config/marca';

/**
 * Wrapper tipado de la marca oficial (Feature 029, D-4/AC-5).
 *
 * Recibe una variante del catálogo y un `alt` obligatorio (puede ser `''`
 * cuando la marca es decorativa porque un texto cercano ya nombra el
 * producto). El tamaño se controla con clases del host (`h-9`, `h-6`,
 * `h-28`); el wrapper no define fondos, bordes ni sombras, que pertenecen a
 * la vista que lo contiene.
 */
@Component({
  selector: 'app-marca',
  standalone: true,
  template: `<img
    class="h-full w-auto max-w-full object-contain"
    [src]="marcas[variante()]"
    [alt]="alt()"
  />`,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    class: 'inline-flex shrink-0',
    '[attr.data-variante]': 'variante()',
  },
})
export class MarcaComponent {
  readonly variante = input.required<VarianteMarca>();
  readonly alt = input.required<string>();
  readonly marcas = MARCAS;
}
