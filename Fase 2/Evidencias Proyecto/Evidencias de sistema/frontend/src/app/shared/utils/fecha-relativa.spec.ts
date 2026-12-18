import { fechaRelativa } from './fecha-relativa';

/**
 * Fecha relativa de la campana de notificaciones (Feature 016, T5).
 *
 * Es una función pura: recibe el instante y un `ahora` opcional para que las
 * pruebas no dependan del reloj real. No importa nada de Angular ni de la API.
 * La fecha de la API puede llegar como cadena ISO (`fecha_creacion`), como
 * `Date` o como `null`; una cadena inválida no debe romper el panel.
 */
describe('fechaRelativa', () => {
  const AHORA = new Date('2026-11-29T12:00:00.000Z');

  function hace(ms: number): Date {
    return new Date(AHORA.getTime() - ms);
  }

  const SEGUNDO = 1_000;
  const MINUTO = 60 * SEGUNDO;
  const HORA = 60 * MINUTO;
  const DIA = 24 * HORA;

  it('describe los primeros 60 segundos como «hace unos segundos»', () => {
    expect(fechaRelativa(hace(0), AHORA)).toBe('hace unos segundos');
    expect(fechaRelativa(hace(30 * SEGUNDO), AHORA)).toBe('hace unos segundos');
    expect(fechaRelativa(hace(59 * SEGUNDO), AHORA)).toBe('hace unos segundos');
  });

  it('cuenta minutos completos con «min»', () => {
    expect(fechaRelativa(hace(MINUTO), AHORA)).toBe('hace 1 min');
    expect(fechaRelativa(hace(42 * MINUTO), AHORA)).toBe('hace 42 min');
    expect(fechaRelativa(hace(59 * MINUTO), AHORA)).toBe('hace 59 min');
  });

  it('cuenta horas completas con «h»', () => {
    expect(fechaRelativa(hace(HORA), AHORA)).toBe('hace 1 h');
    expect(fechaRelativa(hace(5 * HORA + 30 * MINUTO), AHORA)).toBe('hace 5 h');
    expect(fechaRelativa(hace(23 * HORA + 59 * MINUTO), AHORA)).toBe('hace 23 h');
  });

  it('cuenta días completos y concuerda en singular y plural', () => {
    expect(fechaRelativa(hace(DIA), AHORA)).toBe('hace 1 día');
    expect(fechaRelativa(hace(3 * DIA + 5 * HORA), AHORA)).toBe('hace 3 días');
  });

  it('acepta cadenas ISO además de `Date`', () => {
    expect(fechaRelativa('2026-11-29T11:18:00.000Z', AHORA)).toBe('hace 42 min');
    expect(
      fechaRelativa('2026-11-29T11:18:00', new Date('2026-11-29T12:00:00')),
    ).toBe('hace 42 min');
  });

  it('tolera fechas inválidas, vacías o ausentes sin lanzar', () => {
    expect(fechaRelativa('no-es-una-fecha', AHORA)).toBe('');
    expect(fechaRelativa('', AHORA)).toBe('');
    expect(fechaRelativa(null, AHORA)).toBe('');
    expect(fechaRelativa(undefined, AHORA)).toBe('');
    expect(fechaRelativa(new Date('invalida'), AHORA)).toBe('');
  });

  it('no produce fechas negativas si el reloj del cliente va por detrás', () => {
    const futura = new Date(AHORA.getTime() + 5 * MINUTO);

    expect(fechaRelativa(futura, AHORA)).toBe('hace unos segundos');
  });
});
