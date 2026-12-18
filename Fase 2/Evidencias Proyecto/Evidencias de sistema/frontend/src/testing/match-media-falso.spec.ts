import {
  instalarMatchMediaFalso,
  type ControlMatchMediaFalso,
  type TramoPrueba,
} from './match-media-falso';

/**
 * Feature 031 (T1, D-9): contrato del doble de `matchMedia`.
 *
 * La suite del shell fija el tramo responsive con este doble en lugar de
 * depender del viewport de Karma. La matriz de anchos es la de la spec §7.1
 * (320/375 móvil, 768/1023 tablet, 1024/1366 escritorio); el doble recibe el
 * tramo, no el ancho, y resuelve las dos consultas que usa el shell.
 */
describe('instalarMatchMediaFalso', () => {
  const CONSULTA_TABLET = '(min-width: 768px)';
  const CONSULTA_ESCRITORIO = '(min-width: 1024px)';

  let control: ControlMatchMediaFalso;

  afterEach(() => {
    control?.restaurar();
  });

  const TRAMOS: ReadonlyArray<{
    tramo: TramoPrueba;
    anchos: string;
    tablet: boolean;
    escritorio: boolean;
  }> = [
    { tramo: 'movil', anchos: '320 y 375 px', tablet: false, escritorio: false },
    { tramo: 'tablet', anchos: '768 y 1023 px', tablet: true, escritorio: false },
    { tramo: 'escritorio', anchos: '1024 y 1366 px', tablet: true, escritorio: true },
  ];

  for (const caso of TRAMOS) {
    it(`resuelve las dos consultas para el tramo ${caso.tramo} (${caso.anchos})`, () => {
      control = instalarMatchMediaFalso(caso.tramo);

      const tablet = window.matchMedia(CONSULTA_TABLET);
      const escritorio = window.matchMedia(CONSULTA_ESCRITORIO);

      expect(tablet.media).toBe(CONSULTA_TABLET);
      expect(escritorio.media).toBe(CONSULTA_ESCRITORIO);
      expect(tablet.matches).toBe(caso.tablet);
      expect(escritorio.matches).toBe(caso.escritorio);
    });
  }

  it('cambiar() actualiza matches y dispara change a las dos consultas', () => {
    control = instalarMatchMediaFalso('movil');
    const tablet = window.matchMedia(CONSULTA_TABLET);
    const escritorio = window.matchMedia(CONSULTA_ESCRITORIO);
    const escuchaTablet = jasmine.createSpy('escuchaTablet');
    const escuchaEscritorio = jasmine.createSpy('escuchaEscritorio');

    tablet.addEventListener('change', escuchaTablet);
    escritorio.addEventListener('change', escuchaEscritorio);

    control.cambiar('escritorio');

    expect(tablet.matches).toBeTrue();
    expect(escritorio.matches).toBeTrue();
    expect(escuchaTablet).toHaveBeenCalledTimes(1);
    expect(escuchaEscritorio).toHaveBeenCalledTimes(1);
    expect(escuchaTablet.calls.mostRecent().args[0].matches).toBeTrue();
    expect(escuchaTablet.calls.mostRecent().args[0].media).toBe(CONSULTA_TABLET);
    expect(escuchaEscritorio.calls.mostRecent().args[0].matches).toBeTrue();
    expect(escuchaEscritorio.calls.mostRecent().args[0].media).toBe(CONSULTA_ESCRITORIO);

    control.cambiar('tablet');

    expect(tablet.matches).toBeTrue();
    expect(escritorio.matches).toBeFalse();
    expect(escuchaTablet).toHaveBeenCalledTimes(2);
    expect(escuchaEscritorio).toHaveBeenCalledTimes(2);
  });

  it('cambiar() cruza los bordes 767/768 y 1023/1024 en ambos sentidos', () => {
    control = instalarMatchMediaFalso('movil');
    const tablet = window.matchMedia(CONSULTA_TABLET);
    const escritorio = window.matchMedia(CONSULTA_ESCRITORIO);

    control.cambiar('tablet');
    expect(tablet.matches).toBeTrue();
    expect(escritorio.matches).toBeFalse();

    control.cambiar('escritorio');
    expect(tablet.matches).toBeTrue();
    expect(escritorio.matches).toBeTrue();

    control.cambiar('tablet');
    expect(tablet.matches).toBeTrue();
    expect(escritorio.matches).toBeFalse();

    control.cambiar('movil');
    expect(tablet.matches).toBeFalse();
    expect(escritorio.matches).toBeFalse();
  });

  it('removeEventListener deja de disparar', () => {
    control = instalarMatchMediaFalso('movil');
    const consulta = window.matchMedia(CONSULTA_TABLET);
    const escucha = jasmine.createSpy('escucha');

    consulta.addEventListener('change', escucha);
    control.cambiar('tablet');
    expect(escucha).toHaveBeenCalledTimes(1);

    consulta.removeEventListener('change', escucha);
    control.cambiar('escritorio');
    expect(escucha).toHaveBeenCalledTimes(1);
  });

  it('addListener y removeListener funcionan como alias', () => {
    control = instalarMatchMediaFalso('movil');
    const consulta = window.matchMedia(CONSULTA_ESCRITORIO);
    const escucha = jasmine.createSpy('escucha');

    consulta.addListener(escucha);
    control.cambiar('escritorio');
    expect(escucha).toHaveBeenCalledTimes(1);

    consulta.removeListener(escucha);
    control.cambiar('tablet');
    expect(escucha).toHaveBeenCalledTimes(1);
  });

  it('restaurar() devuelve el matchMedia original y elimina los listeners', () => {
    const original = window.matchMedia;
    control = instalarMatchMediaFalso('movil');
    const consulta = window.matchMedia(CONSULTA_TABLET);
    const escucha = jasmine.createSpy('escucha');

    consulta.addEventListener('change', escucha);
    expect(window.matchMedia).not.toBe(original);

    control.restaurar();

    expect(window.matchMedia).toBe(original);
    control.cambiar('escritorio');
    expect(escucha).not.toHaveBeenCalled();
  });
});
