/**
 * Catálogo de rutas de marca (Feature 029, D-4/AC-5).
 *
 * Las rutas son **relativas a la raíz servida** (`marca/...`), nunca a
 * `public/`. Es la única fuente de rutas de assets de marca: las vistas usan
 * `<app-marca>` y no escriben nombres de archivo.
 */
export const MARCAS = {
  isotipo: 'marca/isotipo.svg',
  'logotipo-negativo': 'marca/logotipo-negativo.svg',
  'logo-completo': 'marca/logo-completo.svg',
  'logo-completo-azul': 'marca/logo-completo-azul.svg',
} as const;

export type VarianteMarca = keyof typeof MARCAS;
