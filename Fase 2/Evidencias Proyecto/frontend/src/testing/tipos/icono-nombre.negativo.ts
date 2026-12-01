import type { NombreIcono } from '../../app/shared/config/iconos';

/**
 * Sonda de tipos (Feature 029, AC-9).
 *
 * `NombreIcono` deriva de las claves de `ICONOS` y es una unión cerrada. Esta
 * asignación inválida debe fallar; el `@ts-expect-error` la silencia mientras
 * el tipo siga cerrado. Si alguien relaja `NombreIcono` a `string`, la
 * directiva queda sin usar y la compilación falla con TS2578.
 *
 * El archivo lo importa `icono.tipos.spec.ts` para forzar su compilación; no
 * se ejecuta como suite propia.
 */
// @ts-expect-error «no-existe» no pertenece a NombreIcono.
export const NOMBRE_INVALIDO: NombreIcono = 'no-existe';
