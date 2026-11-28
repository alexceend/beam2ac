# Mantener beam2ac cuando Automation cambia de versión

Guía para hacerlo sin ayuda externa. No hace falta saber programar para las partes 1 a 3.

## 1. Qué se compara

- **`ExporterVersion`**: número que Automation escribe en `vehicles/<coche>/info.json` dentro del zip exportado.
  La aplicación lo muestra al analizar un coche. No hay una lista oficial de números.
- **Programas del coche (`lua/…`)**: de ellos depende cómo se calculan motor y otros sistemas. beam2ac no incluye
  esos programas (son de Automation); solo guarda huellas calculadas a partir de ellos.

| El coche nuevo… | Qué hace beam2ac | Qué tienes que hacer |
|---|---|---|
| solo cambia el número de versión | lo convierte | probarlo en el juego |
| solo cambian comentarios o espacios | lo convierte | probarlo en el juego |
| cambia el programa del motor | lo bloquea | usar el asistente (parte 2) |
| cambia otro programa (amortiguadores, aerodinámica…) | puede convertirlo, **marcado como no comprobado** | probarlo bien; si quieres quitar la marca, parte 2 |
| usa un formato de archivos nuevo | falla | cambiar el programa (parte 4) |

## 2. Asistente de versiones

Se abre con **Versiones** (junto a «Realizar conversión guiada») o desde el primer paso de la conversión guiada.

1. **Qué ha cambiado.** Muestra la versión declarada, qué programas no se reconocen, a cuál conocido se parecen y
   cuántas funciones cambian. Si tienes en tu equipo una exportación de la versión parecida, enseña las líneas.
2. **Convertir con la versión parecida.** Solo afecta a ese proyecto. El coche queda marcado como «sin verificar».
3. **Exportar y probar.** Exporta (conversión guiada o «Exportar») e instálalo en Assetto Corsa. Si faltan datos, no
   se exporta: esa versión necesita la parte 4.
4. **Aceptar para todos los coches.** Marca las comprobaciones solo si de verdad las has hecho:
   - carga en el juego;
   - arranca y avanza (si se queda al corte sin moverse, faltan datos de motor);
   - frena;
   - cambia de marcha;
   - los choques y bordillos se sienten normales;
   - el volante y las manos se mueven bien.

Aceptar quita la marca «sin verificar»; el informe sigue diciendo «aceptada manualmente» con la fecha. Solo vale
una exportación hecha con los mismos programas que vas a aceptar: si cambias el zip, hay que exportar y probar otra
vez. Después de aceptar o retirar, cada proyecto recalcula sus etapas la próxima vez (unos minutos por coche).

**Retirar:** en la misma ventana, «Versiones que has aceptado» → «Retirar». Si era el programa del motor, sus coches
vuelven a bloquearse; si era otro, vuelven a salir marcados como no comprobados.

**Qué no puede decirte el asistente:** *qué* cambió, sí; *si importa*, no. Un error pequeño (por ejemplo, un freno
motor distinto) puede no notarse. Compara con un coche parecido que ya funcione.

Las aceptaciones se guardan en `catalog/script_equivalences.jsonl`: una línea cada vez, **nunca editar ni borrar
líneas**. Hace falta ejecutar beam2ac desde el código fuente: en la versión empaquetada el catálogo puede no ser
escribible, y entonces solo está «Convertir de todos modos» por proyecto.

Al abrir el catálogo a mano, `python -m src.attrs check` comprueba que las aceptaciones apuntan a programas conocidos.

## 3. Después de cada actualización de Automation

1. Exporta un coche cualquiera que ya convertías.
2. Analízalo. Si aparece un número nuevo o el aviso de «versión no comprobada», **guarda ese zip**.
3. Sigue la parte 2.

## 4. Cuando cambian los datos de verdad (hace falta programar)

Trabaja en una rama de git y no borres nada de lo anterior.

1. **Dar de alta la versión** en `src/importers/automation.py`:
   - `KNOWN_EXPORTER_VERSIONS`: el número nuevo;
   - `ENGINE_LUA_VERSION`: sha256 del `camsoEngine.lua` nuevo → número;
   - `KNOWN_LUA`: sha256 de los demás programas nuevos;
   - y el mismo número en `catalog/families.json`.
2. **Huellas:** `python tools/make_lua_fingerprints.py <zip del coche nuevo>`.
3. **Motor:** `src/extract/engine_camso.py`, `CAMSO_ENGINE_VERSIONS`. Indica qué fila del mapa es «gas cerrado»
   (`closed_throttle`). Es la única diferencia de código entre 38022 (`max(1, …)`) y las 38597/40340 (`max(0, …)`).
4. **Detalles de la ficha:** `src/attrs/validations_bng.py` (`WEIGHT_UNDERREPORTED`, `TORQUE_DECLARED_BY_EXPORTER`):
   cómo redondea esa versión el peso y el par que declara.
5. **Reglas del catálogo** (`catalog/rules/`). Cada regla es un archivo y **no se modifica**: se crea otra.
   - Busca las reglas condicionadas a la versión o a la huella más parecida
     (`ir.formats.exporter_version`, `ir.formats.code_versions.camsoEngine`).
   - Cópialas con un nombre nuevo, cambia solo la condición, pon `"status": "provisional"`, vacía `supersedes` y
     explica en `history` de dónde sale.
   - Hay ejemplos de scripts que lo hicieron en `tools/catalog/` (`clone_rules_to_38022.py`). Léelos como ejemplo;
     **no los vuelvas a ejecutar**.
   - Copia solo las reglas cuyo cálculo hayas comprobado que no cambia en el código nuevo.
6. **Comprobar:**
   - `python -m src.attrs check`
   - `python tools/run_tests.py habitual`
   - Convierte un coche de la versión nueva y **otro antiguo**: el antiguo debe salir igual que antes.
   - Prueba ambos en Assetto Corsa.

### Dónde mirar si algo falla

| Síntoma en el juego | Archivo exportado a revisar |
|---|---|
| se queda al corte y no avanza | `data/engine.ini`: falta `[ENGINE_DATA]` |
| no cambia de marcha | `data/drivetrain.ini` |
| cae por el suelo o rebota | `data/suspensions.ini`, `data/car.ini` |
| gira otra pieza o faltan manos | `export_report.md` del intento (avisos `piloto_local`) |

Cada intento guarda un `export_report.md` con todo lo que falta o es aproximado.

## 5. Publicar una versión

1. Antes del commit, sigue la lista de comprobación de publicación del proyecto: nada de rutas personales, alias de
   creadores ni archivos de terceros (`git status`, `.gitignore` es una lista blanca).
2. Comprueba lo mismo que la integración continua:
   `python -m black --check src tests *.py` y `python -m flake8 src tests *.py --select=F,E9,W6`.
3. `git commit`, `git push`.
4. Para publicar los programas compilados: `git tag -a vX.Y.Z -m "…"` y `git push origin vX.Y.Z`. La etiqueta lanza
   la compilación y crea la publicación en GitHub.
