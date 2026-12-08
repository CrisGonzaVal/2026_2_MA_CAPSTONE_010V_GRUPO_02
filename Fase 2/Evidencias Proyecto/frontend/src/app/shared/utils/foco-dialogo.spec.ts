import { atraparTabulacion, obtenerEnfocables } from './foco-dialogo';

/**
 * Feature 031, T4/AC-7: contrato del helper de foco del menú móvil.
 *
 * El `<dialog>` modal ya confina el foco de forma nativa; el helper refuerza
 * Tab/Shift+Tab para que el ciclo empiece y termine en los controles visibles
 * del panel. La campana de la 016 conserva su implementación privada.
 */
describe('foco-dialogo', () => {
  let contenedor: HTMLElement;

  beforeEach(() => {
    contenedor = document.createElement('div');
    document.body.appendChild(contenedor);
  });

  afterEach(() => {
    contenedor.remove();
  });

  function crearBoton(texto: string): HTMLButtonElement {
    const boton = document.createElement('button');
    boton.type = 'button';
    boton.textContent = texto;
    contenedor.appendChild(boton);
    return boton;
  }

  function crearEnlace(href: string, texto: string): HTMLAnchorElement {
    const enlace = document.createElement('a');
    enlace.href = href;
    enlace.textContent = texto;
    contenedor.appendChild(enlace);
    return enlace;
  }

  it('lista los enfocables visibles en el orden del DOM', () => {
    const enlace = crearEnlace('/destino', 'Enlace');
    const boton = crearBoton('Botón');
    const input = document.createElement('input');
    contenedor.appendChild(input);
    const select = document.createElement('select');
    contenedor.appendChild(select);
    const textarea = document.createElement('textarea');
    contenedor.appendChild(textarea);
    const conTabindex = document.createElement('div');
    conTabindex.tabIndex = 0;
    conTabindex.textContent = 'Enfocable';
    contenedor.appendChild(conTabindex);

    const sinHref = document.createElement('a');
    sinHref.textContent = 'Sin destino';
    contenedor.appendChild(sinHref);

    const deshabilitado = crearBoton('Deshabilitado');
    deshabilitado.disabled = true;

    const negativo = document.createElement('div');
    negativo.tabIndex = -1;
    contenedor.appendChild(negativo);

    const oculto = crearBoton('Oculto');
    oculto.hidden = true;

    expect(obtenerEnfocables(contenedor)).toEqual([
      enlace,
      boton,
      input,
      select,
      textarea,
      conTabindex,
    ]);
  });

  it('Tab en el último enfocable vuelve al primero', () => {
    const primero = crearBoton('Primero');
    crearBoton('Medio');
    const ultimo = crearBoton('Último');
    ultimo.focus();
    const evento = new KeyboardEvent('keydown', { key: 'Tab', cancelable: true });

    atraparTabulacion(evento, contenedor);

    expect(evento.defaultPrevented).toBeTrue();
    expect(document.activeElement).toBe(primero);
  });

  it('Shift+Tab en el primero salta al último', () => {
    const primero = crearBoton('Primero');
    crearBoton('Medio');
    const ultimo = crearBoton('Último');
    primero.focus();
    const evento = new KeyboardEvent('keydown', {
      key: 'Tab',
      shiftKey: true,
      cancelable: true,
    });

    atraparTabulacion(evento, contenedor);

    expect(evento.defaultPrevented).toBeTrue();
    expect(document.activeElement).toBe(ultimo);
  });

  it('Tab en un control intermedio no altera el foco', () => {
    crearBoton('Primero');
    const medio = crearBoton('Medio');
    crearBoton('Último');
    medio.focus();
    const evento = new KeyboardEvent('keydown', { key: 'Tab', cancelable: true });

    atraparTabulacion(evento, contenedor);

    expect(evento.defaultPrevented).toBeFalse();
    expect(document.activeElement).toBe(medio);
  });

  it('ignora teclas distintas de Tab', () => {
    const ultimo = crearBoton('Último');
    ultimo.focus();
    const evento = new KeyboardEvent('keydown', { key: 'Escape', cancelable: true });

    atraparTabulacion(evento, contenedor);

    expect(evento.defaultPrevented).toBeFalse();
    expect(document.activeElement).toBe(ultimo);
  });

  it('sin enfocables no previene ni lanza', () => {
    const evento = new KeyboardEvent('keydown', { key: 'Tab', cancelable: true });

    expect(() => atraparTabulacion(evento, contenedor)).not.toThrow();
    expect(evento.defaultPrevented).toBeFalse();
  });
});
