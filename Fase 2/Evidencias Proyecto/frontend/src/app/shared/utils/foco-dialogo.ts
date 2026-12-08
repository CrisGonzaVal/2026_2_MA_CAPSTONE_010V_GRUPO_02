/**
 * Utilidades de foco para diálogos modales (Feature 031, T4/AC-7).
 *
 * El menú móvil es un `<dialog>` abierto con `showModal()`, que ya confina el
 * foco de forma nativa. Este helper refuerza Tab/Shift+Tab para que el ciclo
 * empiece y termine en los controles visibles del panel. La campana de la 016
 * conserva su implementación privada: no se refactoriza.
 */

/** Controles que participan del ciclo de tabulación de un diálogo. */
export const SELECTOR_ENFOCABLES =
  'a[href], button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex="-1"])';

/** Elementos enfocables visibles del contenedor, en el orden del DOM. */
export function obtenerEnfocables(contenedor: HTMLElement): HTMLElement[] {
  return Array.from(
    contenedor.querySelectorAll<HTMLElement>(SELECTOR_ENFOCABLES),
  ).filter(esVisible);
}

/**
 * Trap de Tab/Shift+Tab dentro del diálogo: en el último control, Tab vuelve
 * al primero; en el primero, Shift+Tab salta al último.
 */
export function atraparTabulacion(
  evento: KeyboardEvent,
  dialogo: HTMLElement,
): void {
  if (evento.key !== 'Tab') {
    return;
  }

  const enfocables = obtenerEnfocables(dialogo);
  if (enfocables.length === 0) {
    return;
  }

  const primero = enfocables[0];
  const ultimo = enfocables[enfocables.length - 1];
  const activo = document.activeElement;

  if (evento.shiftKey && activo === primero) {
    evento.preventDefault();
    ultimo.focus();
  } else if (!evento.shiftKey && activo === ultimo) {
    evento.preventDefault();
    primero.focus();
  }
}

/** Un elemento cuenta como visible si el navegador le asigna caja de layout. */
function esVisible(elemento: HTMLElement): boolean {
  return (
    elemento.offsetWidth > 0 ||
    elemento.offsetHeight > 0 ||
    elemento.getClientRects().length > 0
  );
}
