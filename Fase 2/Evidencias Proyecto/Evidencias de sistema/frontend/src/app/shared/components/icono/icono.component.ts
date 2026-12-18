import {
  ChangeDetectionStrategy,
  Component,
  input,
} from '@angular/core';

import { ICONOS, NgIcon, provideIcons } from '../../config/iconos';
import type { NombreIcono } from '../../config/iconos';

/**
 * Wrapper tipado de un icono del catálogo (Feature 029, D-3/AC-7).
 *
 * Las vistas consumen una clave semántica, nunca la librería de iconos ni nombres de
 * glifo. El icono es decorativo: el host y el `<ng-icon>` quedan
 * `aria-hidden="true"` y el significado vive en el texto o en el `aria-label`
 * del control. El color se hereda de `currentColor`; el wrapper no fija
 * `fill` ni `color`.
 *
 * `provideIcons(ICONOS)` es un registro local del wrapper, no un registro
 * global del bootstrap.
 */
@Component({
  selector: 'app-icono',
  standalone: true,
  imports: [NgIcon],
  providers: [provideIcons(ICONOS)],
  template: `<ng-icon
    [name]="nombre()"
    [size]="tamano() + 'px'"
    [strokeWidth]="grosor()"
    aria-hidden="true"
  />`,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    class: 'inline-flex shrink-0',
    '[attr.data-icono]': 'nombre()',
    'aria-hidden': 'true',
  },
})
export class IconoComponent {
  readonly nombre = input.required<NombreIcono>();
  readonly tamano = input(20);
  readonly grosor = input(2);
}
