# `src/testing/` — soporte y registro de pruebas del frontend

Esta carpeta **no forma parte de la aplicación**: `tsconfig.app.json` compila
solo `src/main.ts`, así que nada de aquí entra en el bundle de producción.

## Contenido

- [`clerk-falso.ts`](clerk-falso.ts) — doble del SDK `@clerk/clerk-js` que usan
  `core/services/auth.service.spec.ts`, `features/auth/login.component.spec.ts`
  y `features/control/control-login.component.spec.ts`.
- [`match-media-falso.ts`](match-media-falso.ts) — doble de `window.matchMedia`
  que fija el tramo responsive (móvil/tablet/escritorio) sin depender del
  viewport de Karma; su contrato vive en
  [`match-media-falso.spec.ts`](match-media-falso.spec.ts). Lo usan los specs de
  la shell de la Feature 031 y se restaura en `afterEach`.
- [`funcional/README.md`](funcional/README.md) — índice de los 55 specs por tipo
  (unitarios, integración y sistema/E2E), con 1051 casos en la última corrida
  (07/Dic/2026).
- [`funcional/evidencias/README.md`](funcional/evidencias/README.md) — índice de
  las 16 evidencias de aceptación.
- [`no_funcional/usabilidad/README.md`](no_funcional/usabilidad/README.md) y
  [`no_funcional/compatibilidad/README.md`](no_funcional/compatibilidad/README.md)
  — alcance y brechas de las pruebas no funcionales pendientes.

## Qué no vive aquí

Los specs **no se mueven**: siguen junto a su sujeto (`x.component.spec.ts` al
lado de `x.component.ts`), por convención de Angular. Este directorio solo
guarda el soporte compartido, el spec de contrato de ese soporte
(`match-media-falso.spec.ts`) y el registro por tipo; los tests ejecutables del
backend viven en `backend/tests/` y su guía es `backend/tests/README.md`.
