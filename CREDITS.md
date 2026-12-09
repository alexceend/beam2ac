# Créditos y licencias

## Licencia del proyecto
Código y `catalog/`: [GNU GPL v3](LICENSE).

## Componentes de terceros incluidos
| Componente | Dónde | Licencia |
|---|---|---|
| [three.js](https://threejs.org/) 0.160.0 | `src/app/static/vendor/three-0.160.0/` (con su `LICENSE` y `MANIFEST.json`) | MIT |
| Paleta [Catppuccin](https://github.com/catppuccin/catppuccin) | colores de la interfaz (Mocha en oscuro, Latte en claro) | MIT, «Copyright (c) 2021 Catppuccin»: solo se usan sus valores de color, con esta atribución |
| Iconos y logotipo «b2ac» / «beam2ac» | `src/app/static/icon.svg`, `src/app/static/logo.svg` | propios, bajo la licencia del proyecto |

La interfaz aplica ajustes propios a la paleta para cumplir contraste 4,5:1: `--na` en Mocha y, en Latte, los acentos
usados como texto (más oscuros) y los grises de texto secundario.

## Referencias consultadas (sin código copiado)
- [Auto-AC-Exporter](https://github.com/djadania/Auto-AC-Exporter) (GPL-3.0, commit `413a88b`): exportador para Automation → AC. De su documentación
  (`docs/STATE.md`, `docs/ISSUES.md`) salen la comprobación de `TYPE=AXLE` solo detrás (`car_validate.axle_problem`), el aviso de presión
  ideal frente a estática (`car_validate.pressure_notes`) y la idea del comparador `tools/analysis/compare_oracle_export.py`. Solo ideas y
  medianas citadas; no se ha copiado su código ni sus binarios, sonidos o bancos.

## Componentes de terceros que no se incluyen
- **Assetto Corsa** y **BeamNG.drive**: los aporta el usuario; solo se leen.

## Marcas y obras de terceros
Automation – The Car Company Tycoon Game, BeamNG.drive y Assetto Corsa (Kunos Simulazioni) son marcas y obras de sus
titulares; este proyecto no está afiliado a ellos y no incluye ningún archivo suyo, salvo el esqueleto de banco silencioso descrito arriba (derivado de la plantilla pública del SDK de audio de AC). Las exportaciones con piloto o manos
(`--local-driver`) contienen material derivado de Kunos y no se deben distribuir.

- `src/audio/data/skeleton_engine.bank`: banco de plantilla del SDK de audio de Assetto Corsa 1.9 (Kunos Simulazioni) construido con FMOD Studio 1.08.12 (Firelight Technologies), con audio sintético en silencio y sin muestras de terceros; solo es el molde de `src/audio/engine_gen.py`. Procedencia y huellas: `src/audio/data/skeleton_provenance.json`; se regenera con `python -m tools.audio.make_skeleton`.
