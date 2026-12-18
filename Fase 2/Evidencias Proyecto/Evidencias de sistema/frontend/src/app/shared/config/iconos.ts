import { NgIcon, provideIcons } from '@ng-icons/core';
import {
  lucideArrowLeft,
  lucideBan,
  lucideBell,
  lucideBuilding2,
  lucideChartColumn,
  lucideCircleCheck,
  lucideCircleX,
  lucideClipboardList,
  lucideClock,
  lucideHandshake,
  lucideHourglass,
  lucideInbox,
  lucideLock,
  lucideLogOut,
  lucideMenu,
  lucideNetwork,
  lucidePackage,
  lucidePackageCheck,
  lucidePackageMinus,
  lucidePackagePlus,
  lucidePencil,
  lucideReceiptText,
  lucideRefreshCw,
  lucideSettings,
  lucideSparkles,
  lucideTicket,
  lucideTriangleAlert,
  lucideX,
} from '@ng-icons/lucide';

/**
 * Catálogo semántico cerrado de iconos (Feature 029, D-2/AC-6).
 *
 * Es el **único archivo del proyecto que importa `@ng-icons/core` y
 * `@ng-icons/lucide`**. Las claves describen el dominio, no el dibujo: dos
 * claves pueden compartir definición cuando el significado difiere
 * (`retirar`/`retirado` → `lucidePackage`; `confirmar`/`exito`/`aprobado` →
 * `lucideCircleCheck`).
 *
 * `@ng-icons/core` no exporta un alias `IconDefinition`: la definición real es
 * el valor de `Record<string, string>` que consume `provideIcons`, así que el
 * mapa se valida contra `Parameters<typeof provideIcons>[0]`.
 *
 * Un icono nuevo se agrega primero aquí (y a la tabla de la spec §6.5), nunca
 * importado suelto en una vista.
 */
type DefinicionIcono = Parameters<typeof provideIcons>[0];

export const ICONOS = {
  menu: lucideMenu,
  panel: lucideChartColumn,
  inventario: lucidePackage,
  compras: lucideClipboardList,
  ordenes: lucideReceiptText,
  recepcion: lucideInbox,
  pedidos: lucideTicket,
  administracion: lucideSettings,
  instituciones: lucideNetwork,
  salir: lucideLogOut,
  campana: lucideBell,
  cerrar: lucideX,
  departamentos: lucideBuilding2,
  alerta: lucideTriangleAlert,
  entrada: lucidePackagePlus,
  salida: lucidePackageMinus,
  espera: lucideHourglass,
  retirar: lucidePackage,
  confirmar: lucideCircleCheck,
  reloj: lucideClock,
  exito: lucideCircleCheck,
  entregado: lucidePackageCheck,
  nuevo: lucideSparkles,
  editar: lucidePencil,
  aprobado: lucideCircleCheck,
  retirado: lucidePackage,
  confirmado: lucideHandshake,
  anulado: lucideBan,
  rechazado: lucideCircleX,
  actualizado: lucideRefreshCw,
  desbloqueado: lucideInbox,
  candado: lucideLock,
  volver: lucideArrowLeft,
} as const satisfies DefinicionIcono;

export type NombreIcono = keyof typeof ICONOS;

export { NgIcon, provideIcons };
