import { ICONOS } from '../../config/iconos';
import type { NombreIcono } from '../../config/iconos';
import { NOMBRE_INVALIDO } from '../../../../testing/tipos/icono-nombre.negativo';

/**
 * Claves del mapa cerrado de la spec §6.5. Es una lista literal, no derivada
 * del catálogo: si `ICONOS` pierde o gana una clave, esta prueba lo delata.
 */
const CLAVES_ESPERADAS: readonly NombreIcono[] = [
  'menu',
  'panel',
  'inventario',
  'compras',
  'ordenes',
  'recepcion',
  'pedidos',
  'administracion',
  'instituciones',
  'salir',
  'campana',
  'cerrar',
  'departamentos',
  'alerta',
  'entrada',
  'salida',
  'espera',
  'retirar',
  'confirmar',
  'reloj',
  'exito',
  'entregado',
  'nuevo',
  'editar',
  'aprobado',
  'retirado',
  'confirmado',
  'anulado',
  'rechazado',
  'actualizado',
  'desbloqueado',
  'candado',
  'volver',
];

describe('Catálogo de iconos', () => {
  it('declara exactamente las 33 claves semánticas cerradas', () => {
    expect(Object.keys(ICONOS).sort()).toEqual([...CLAVES_ESPERADAS].sort());
  });

  it('asocia cada clave a una definición SVG del catálogo Lucide', () => {
    for (const definicion of Object.values(ICONOS)) {
      expect(typeof definicion).toBe('string');
      expect(definicion.startsWith('<svg')).toBeTrue();
    }
  });

  it('compila la sonda negativa de NombreIcono (AC-9)', () => {
    // La fixture existe para consumir su `@ts-expect-error` durante la
    // compilación: si `NombreIcono` se relajara a `string`, la directiva
    // quedaría sin usar y `tsc`/`ng test` fallarían con TS2578.
    expect(typeof NOMBRE_INVALIDO).toBe('string');
  });
});
