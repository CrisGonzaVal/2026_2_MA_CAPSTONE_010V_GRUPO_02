/**
 * Doble de `window.matchMedia` para las pruebas del shell responsive.
 *
 * Feature 031 (T1, D-9): la suite fija el tramo con este doble en lugar de
 * depender del viewport de Karma. Sustituye `window.matchMedia` con un espía
 * de Jasmine y devuelve una `MediaQueryList` estructural por consulta; el
 * `matches` se calcula con un getter sobre el tramo mutable y `cambiar()`
 * notifica `change` a los listeners de las dos consultas que usa el shell
 * —`(min-width: 768px)` y `(min-width: 1024px)`—, igual que haría el navegador
 * al cruzar un breakpoint.
 *
 * Uso en un spec:
 *
 * ```ts
 * let control: ControlMatchMediaFalso;
 *
 * beforeEach(() => {
 *   control = instalarMatchMediaFalso('escritorio');
 * });
 *
 * afterEach(() => {
 *   control.restaurar();
 * });
 * ```
 */

/** Tramos que la suite puede simular, alineados con la política de la spec §5.1. */
export type TramoPrueba = 'movil' | 'tablet' | 'escritorio';

export interface ControlMatchMediaFalso {
  /** Cambia el tramo simulado y dispara `change` a los listeners registrados. */
  cambiar(tramo: TramoPrueba): void;
  /** Elimina los listeners del doble y devuelve `window.matchMedia` al original. */
  restaurar(): void;
}

type EscuchaCambio = (evento: MediaQueryListEvent) => void;

const CONSULTA_TABLET = '(min-width: 768px)';
const CONSULTA_ESCRITORIO = '(min-width: 1024px)';

interface ListaFalsa {
  readonly lista: MediaQueryList;
  readonly escuchas: Set<EscuchaCambio>;
}

function coincide(tramo: TramoPrueba, media: string): boolean {
  switch (media) {
    case CONSULTA_TABLET:
      return tramo !== 'movil';
    case CONSULTA_ESCRITORIO:
      return tramo === 'escritorio';
    default:
      return false;
  }
}

export function instalarMatchMediaFalso(inicial: TramoPrueba): ControlMatchMediaFalso {
  let tramoActual = inicial;
  const listas = new Map<string, ListaFalsa>();
  const matchMediaOriginal = window.matchMedia;

  const crearLista = (media: string): MediaQueryList => {
    const escuchas = new Set<EscuchaCambio>();

    const lista = {
      media,
      get matches(): boolean {
        return coincide(tramoActual, media);
      },
      addEventListener: (tipo: string, escucha: EscuchaCambio): void => {
        if (tipo === 'change') {
          escuchas.add(escucha);
        }
      },
      removeEventListener: (tipo: string, escucha: EscuchaCambio): void => {
        if (tipo === 'change') {
          escuchas.delete(escucha);
        }
      },
      addListener: (escucha: EscuchaCambio): void => {
        escuchas.add(escucha);
      },
      removeListener: (escucha: EscuchaCambio): void => {
        escuchas.delete(escucha);
      },
    } as unknown as MediaQueryList;

    listas.set(media, { lista, escuchas });
    return lista;
  };

  spyOn(window, 'matchMedia').and.callFake(
    (media: string): MediaQueryList => listas.get(media)?.lista ?? crearLista(media),
  );

  return {
    cambiar(nuevo: TramoPrueba): void {
      tramoActual = nuevo;

      for (const [media, { lista, escuchas }] of listas) {
        if (media !== CONSULTA_TABLET && media !== CONSULTA_ESCRITORIO) {
          continue;
        }

        const evento = { matches: lista.matches, media } as MediaQueryListEvent;
        for (const escucha of [...escuchas]) {
          escucha(evento);
        }
      }
    },

    restaurar(): void {
      for (const { escuchas } of listas.values()) {
        escuchas.clear();
      }
      listas.clear();
      window.matchMedia = matchMediaOriginal;
    },
  };
}
