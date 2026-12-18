/**
 * Fecha relativa de la campana de notificaciones (Feature 016, T5, spec §10.2).
 *
 * Función pura y sin dependencias de Angular: recibe la fecha del servidor y un
 * `ahora` opcional (en producción, el reloj del cliente) y devuelve la copia
 * corta del panel. La fecha de la API llega como cadena ISO
 * (`fecha_creacion`), pero también se acepta `Date` para las pruebas y una
 * fecha nula o inválida, que degrada a cadena vacía en vez de romper el panel.
 *
 * Una cadena ISO con offset (`...Z` o `+00:00`) se interpreta en UTC; una sin
 * offset se interpreta en la zona del navegador, igual que el pipe `date` de
 * Angular que usa el resto de las vistas. La fecha nunca se muestra en el
 * futuro: si el reloj del cliente va por detrás, se degrada a «hace unos
 * segundos».
 */
const MS_POR_SEGUNDO = 1_000;
const SEGUNDOS_POR_MINUTO = 60;
const MINUTOS_POR_HORA = 60;
const HORAS_POR_DIA = 24;

export function fechaRelativa(
  fecha: string | Date | null | undefined,
  ahora: Date = new Date(),
): string {
  if (fecha === null || fecha === undefined) {
    return '';
  }

  const instante = fecha instanceof Date ? fecha : new Date(fecha);
  if (Number.isNaN(instante.getTime()) || Number.isNaN(ahora.getTime())) {
    return '';
  }

  const transcurridoMs = Math.max(0, ahora.getTime() - instante.getTime());
  const segundos = Math.floor(transcurridoMs / MS_POR_SEGUNDO);

  if (segundos < SEGUNDOS_POR_MINUTO) {
    return 'hace unos segundos';
  }

  const minutos = Math.floor(segundos / SEGUNDOS_POR_MINUTO);
  if (minutos < MINUTOS_POR_HORA) {
    return `hace ${minutos} min`;
  }

  const horas = Math.floor(minutos / MINUTOS_POR_HORA);
  if (horas < HORAS_POR_DIA) {
    return `hace ${horas} h`;
  }

  const dias = Math.floor(horas / HORAS_POR_DIA);
  return dias === 1 ? 'hace 1 día' : `hace ${dias} días`;
}
