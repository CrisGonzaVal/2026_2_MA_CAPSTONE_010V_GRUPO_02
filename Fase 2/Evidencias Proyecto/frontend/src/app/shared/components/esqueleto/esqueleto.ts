/**
 * Contrato del esqueleto de carga (Feature 029, enmienda EC, D-16/D-17).
 *
 * La unión es cerrada: una variante fuera de ella no compila. `filas` y
 * `columnas` tienen valor por defecto por variante para que la vista solo
 * declare lo que se aparta de la silueta estándar.
 */

export type VarianteEsqueleto =
  | 'tarjetas'
  | 'tabla'
  | 'lista'
  | 'detalle'
  | 'formulario'
  | 'kanban';

export const FILAS_POR_VARIANTE: Record<VarianteEsqueleto, number> = {
  tarjetas: 4,
  tabla: 6,
  lista: 6,
  detalle: 3,
  formulario: 4,
  kanban: 2,
};

export const COLUMNAS_POR_VARIANTE: Record<VarianteEsqueleto, number> = {
  tarjetas: 4,
  tabla: 4,
  lista: 1,
  detalle: 2,
  formulario: 2,
  kanban: 3,
};

/**
 * Clases completas: el JIT de Tailwind no ve clases construidas por
 * interpolación (`md:grid-cols-${n}`) y las purgaría del build.
 */
export const CLASES_COLUMNAS: Record<number, string> = {
  2: 'sm:grid-cols-2',
  3: 'md:grid-cols-3',
  4: 'md:grid-cols-4',
};
