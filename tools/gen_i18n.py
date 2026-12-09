"""Genera src/app/static/i18n.js (español → inglés) desde la tabla de este archivo.

Las claves son el texto español TAL COMO LO ESCRIBE la interfaz (el español es el idioma de
origen); ``{}`` marca un valor variable. Los mensajes que llegan del servidor (diagnóstico técnico,
razones del catálogo, errores de los extractores) no están aquí: se muestran en español.
Uso: ``python tools/gen_i18n.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

PAIRS: list[tuple[str, str]] = [
    ("Probar el coche en Assetto Corsa", "Test the car in Assetto Corsa"),
    (
        "Lista rápida para comprobar una exportación. Nada de esto se prueba solo: «exportable» no significa «funciona en el juego».",
        'Quick checklist to verify an export. None of this is tested automatically: "exportable" does not mean "works in the game".',
    ),
    ("Llamas del escape y modelo 3D", "Exhaust flames and 3D model"),
    (" Llamas del escape (backfire)", " Exhaust flames (backfire)"),
    (" Mapas normales", " Normal maps"),
    # notas de uso (G2.55)
    ("Notas de uso", "Usage notes"),
    (
        "Qué tener en cuenta al diseñar el coche en Automation.",
        "What to keep in mind when designing the car in Automation.",
    ),
    (
        "Eje rígido delantero: puede fallar, ya que Assetto Corsa no lo implementa.",
        "Front rigid axle: it may fail, since Assetto Corsa does not implement it.",
    ),
    (
        "Diferencial bloqueable: puede fallar, ya que Assetto Corsa no lo implementa.",
        "Lockable differential: it may fail, since Assetto Corsa does not implement it.",
    ),
    (
        "Ruedas de competición: pueden fallar.",
        "Race wheels: they may fail.",
    ),
    ("Bienvenido a beam2ac", "Welcome to beam2ac"),
    (
        "Antes de empezar, abre los Ajustes (el engranaje de arriba) y configura las rutas de Assetto Corsa, Steam y BeamNG.",
        "Before you start, open Settings (the gear icon at the top) and set the Assetto Corsa, Steam and BeamNG paths.",
    ),
    ("Ruta por defecto de las exportaciones:", "Default export location:"),
    (
        "Cada exportación se guarda en <proyectos>/<proyecto>/exports/<NNN>/<car_id>. Puedes cambiar la carpeta de proyectos en Ajustes.",
        "Each export is saved to <projects>/<project>/exports/<NNN>/<car_id>. You can change the projects folder in Settings.",
    ),
    ("No volver a mostrar", "Don't show again"),
    ("Abrir Ajustes", "Open Settings"),
    ("Entendido", "Got it"),
    ("Notas del autor", "Author's notes"),
    (
        "Conversión: resumen, diagnóstico, resultados y el Pipeline (etapas, decisiones pendientes y exportación).",
        "Conversion: summary, diagnostics, results and the Pipeline (stages, pending decisions and export).",
    ),
    (
        "Vista 3D: editor de cámaras, volante y manos.",
        "3D view: camera, steering wheel and hands editor.",
    ),
    (
        "Atributos y decisiones: cada valor físico con su origen; lo que no se pueda deducir se decide aquí, nada se rellena con ceros.",
        "Attributes and decisions: every physical value with its origin; whatever cannot be deduced is decided here, nothing is filled with zeros.",
    ),
    (
        "«Exportable» no significa probado: hay que conducirlo en Assetto Corsa para validarlo.",
        '"Exportable" does not mean tested: you have to drive it in Assetto Corsa to validate it.',
    ),
    (
        "Siento que es importante este comentario antes de explicar el proyecto así que lo pongo arrriba en el readme :)",
        "I feel this comment is important before explaining the project so I am putting it up top in the readme :)",
    ),
    (
        "Hola, soy alex, no sé si debería considerarme AUTOR del proyecto ya que, en gran medida, esto ha sido posible gracias a la ayuda de herramientas de IA. Mi labor en este proyecto ha sido mayoritariamente de diseño y de ingeniería inversa para poder obtener la forma que tiene cada motor (BeamNG y Kunos) de representar las físicas para así relacionarlas y transformarlas con beam2ac. Mis conocimientos en física y mecánica son básicos, por lo que la labor de TRANSFORMACIÓN de físicas y archivos no debería atribuirse a mi autoría.",
        "Hi, I'm alex, I don't know if I should consider myself the AUTHOR of the project since, to a large extent, this has been possible thanks to the help of AI tools. My work on this project has mostly been design and reverse engineering to work out how each engine (BeamNG and Kunos) represents physics, so as to relate and transform them with beam2ac. My knowledge of physics and mechanics is basic, so the TRANSFORMATION of physics and files should not be credited to me.",
    ),
    (
        "Sin embargo en el proyecto no he estado solo. Agradezco enormemente la ayuda de amigos con conocimientos en mecánica y a Salva por haberme ayudado a detectar fallos y elementos a refinar.",
        "However, I was not alone in this project. I am hugely grateful for the help of friends with knowledge of mechanics and to Salva for helping me spot bugs and things to refine.",
    ),
    (
        "Dicho esto, si teneis interés en más proyectos míos podeis visitar mi GitHub y si alguien quiere apoyarlos os dejo el link a mi Ko-Fi. Muchas gracias por leer este tostón!",
        "That said, if you are interested in more of my projects you can visit my GitHub, and if anyone wants to support them, here is the link to my Ko-Fi. Thanks a lot for reading this wall of text!",
    ),
    ("Aviso:", "Notice:"),
    (
        "la aplicación está en sus primeras fases. Algunas conversiones pueden tener bugs o directamente fallar.",
        "the application is in its early stages. Some conversions may have bugs or simply fail.",
    ),
    ("Ver el repositorio en GitHub", "View the repository on GitHub"),
    (
        "Luces",
        "Lights",
    ),
    (
        "Luces del coche:",
        "Car lights:",
    ),
    (
        "Añadir una luz:",
        "Add a light:",
    ),
    (
        "＋ Añadir a la lista",
        "＋ Add to list",
    ),
    (
        "Ver",
        "View",
    ),
    (
        "✕ Quitar",
        "✕ Remove",
    ),
    (
        "Restaurar",
        "Restore",
    ),
    (
        "quitada",
        "removed",
    ),
    (
        " (detectada)",
        " (detected)",
    ),
    (
        "Ver este material",
        "View this material",
    ),
    (
        "Quitar de la lista",
        "Remove from list",
    ),
    (
        "Volver a la detección",
        "Back to detection",
    ),
    (
        "Sin luces: añade al menos los faros y las luces traseras.",
        "No lights: add at least the headlights and tail lights.",
    ),
    (
        "El conversor lee qué materiales son luces del «glowMap» de BeamNG. Si no detecta alguna (o se equivoca), añádela o quítala en la lista. Para elegir un material haz clic sobre él en la vista 3D (clics repetidos en el mismo punto pasan a las piezas de debajo) o búscalo en el desplegable. Los faros y las luces traseras se encienden con las luces de AC; el freno con el pedal; marcha atrás e intermitentes necesitan Custom Shaders Patch. Sin probar en el juego: ajusta el brillo en Assetto Corsa.",
        "The converter reads which materials are lights from BeamNG's glowMap. If it misses one (or gets one wrong), add or remove it in the list. To pick a material click it in the 3D view (repeated clicks on the same spot go to the parts underneath) or find it in the dropdown. Headlights and tail lights come on with AC's lights; the brake with the pedal; reverse and indicators need Custom Shaders Patch. Untested in the game: adjust the brightness in Assetto Corsa.",
    ),
    (
        "Izquierda: el coche con el material elegido en rojo. Derecha: solo ese material. Arrastra para girar, rueda para acercar. Haz clic sobre una pieza para elegir su material (clics repetidos en el mismo punto pasan a las piezas de debajo).",
        "Left: the car with the chosen material in red. Right: only that material. Drag to rotate, wheel to zoom. Click a part to pick its material (repeated clicks on the same spot go to the parts underneath).",
    ),
    (
        "Este coche tiene perfil propio (luces validadas): tu elección se ignora al exportar.",
        "This car has its own profile (validated lights): your choice is ignored on export.",
    ),
    (
        "Asignar luces…",
        "Assign lights…",
    ),
    (
        "El conversor detecta las luces del coche (faros, freno, matrícula, intermitentes) y las hace funcionar en el juego. Si no detecta alguna o se equivoca, asígnala tú.",
        "The converter detects the car's lights (headlights, brake, plate, indicators) and makes them work in the game. If it misses one or gets it wrong, assign it yourself.",
    ),
    (
        "Faros delanteros",
        "Headlights",
    ),
    (
        "Luz trasera / de posición / matrícula",
        "Tail / position / plate light",
    ),
    (
        "Freno",
        "Brake",
    ),
    (
        "Marcha atrás (necesita CSP)",
        "Reverse (needs CSP)",
    ),
    (
        "Intermitente izquierdo (necesita CSP)",
        "Left indicator (needs CSP)",
    ),
    (
        "Intermitente derecho (necesita CSP)",
        "Right indicator (needs CSP)",
    ),
    (
        "El conversor lee qué materiales son luces del «glowMap» de BeamNG. Si no detecta alguna (o se equivoca), elige aquí el material y su función. Los faros y las luces traseras se encienden con las luces de AC; el freno con el pedal; marcha atrás e intermitentes necesitan Custom Shaders Patch. Sin probar en el juego: ajusta el brillo en Assetto Corsa.",
        "The converter reads which materials are lights from BeamNG's glowMap. If it misses one (or gets one wrong), pick the material and its function here. Headlights and tail lights come on with AC's lights; the brake with the pedal; reverse and indicators need Custom Shaders Patch. Untested in the game: adjust the brightness in Assetto Corsa.",
    ),
    (
        "Luces ahora:",
        "Lights now:",
    ),
    (
        "Sin luces: asigna al menos los faros y las luces traseras.",
        "No lights: assign at least the headlights and tail lights.",
    ),
    (
        "— automática (la del glowMap, si la hay) —",
        "— automatic (the glowMap one, if any) —",
    ),
    (
        "No es una luz",
        "Not a light",
    ),
    (
        "Quitar mi elección",
        "Remove my choice",
    ),
    (
        "Guardado: se aplica en la próxima exportación (el modelo se reconstruye).",
        "Saved: applied on the next export (the model is rebuilt).",
    ),
    (
        "Ajustar caderas al alcance",
        "Fit hips to reach",
    ),
    (
        "Caderas ajustadas a la posición alcanzable más cercana.",
        "Hips fitted to the nearest reachable position.",
    ),
    (
        "Vista de órbita: arrastra el gizmo azul (caderas) y las bolas rosa/celeste sobre el aro (donde empieza el agarre de cada mano). En la vista del piloto no hay gizmos.",
        "Orbit view: drag the blue gizmo (hips) and the pink/cyan balls on the rim (where each hand's grip starts). There are no gizmos in the driver view.",
    ),
    (
        "La mano no alcanza el volante con estas caderas (se dibuja con el brazo estirado). Mueve las caderas con el gizmo azul o pulsa «Ajustar caderas al alcance»; si no, al exportar el conversor las moverá solo a la posición alcanzable más cercana (con aviso).",
        "The hand cannot reach the wheel with these hips (drawn with the arm stretched). Move the hips with the blue gizmo or press «Fit hips to reach»; otherwise, on export the converter will move them to the nearest reachable position (with a warning).",
    ),
    ("Apóyame en Ko-fi", "Support me on Ko-fi"),
    (
        "Qué tener en cuenta al diseñar el coche en Automation y qué queda manual. Las mismas notas, con los avisos de tu coche, van en",
        "What to keep in mind when designing the car in Automation and what stays manual. The same notes, with the warnings for your car, go in",
    ),
    ("No uses eje rígido delantero.", "Do not use a front rigid axle."),
    ("No uses diferencial bloqueable.", "Do not use a lockable differential."),
    ("No uses ruedas de competición.", "Do not use race wheels."),
    (
        "Calidad para un agarre óptimo en Automation: de +6 a +8.",
        "Quality for optimal grip in Automation: +6 to +8.",
    ),
    (
        "Las revoluciones de cambio de marcha (caja automática) pueden fallar: tendrás que cambiar de forma manual.",
        "Shift rpm (automatic gearbox) can misbehave: you will have to shift manually.",
    ),
    (
        "Algunas animaciones se generan con scripts de Automation y otras hay que hacerlas en Assetto Corsa.",
        "Some animations can be generated with Automation scripts and others must be made in Assetto Corsa.",
    ),
    (
        "El depósito de combustible (editor de Vista 3D; posición inicial provisional), el collider (el export escribe un",
        "The fuel tank (3D view editor; provisional initial position), the collider (the export writes a",
    ),
    (
        "por defecto) y la caja de inercia (el export ya escribe",
        "by default) and the inertial box (the export already writes",
    ),
    ("medido) se colocan de forma manual.", "measured) are set manually."),
    (
        "Depósito de combustible ([FUELTANK] POSITION; posición provisional, colócalo)",
        "Fuel tank ([FUELTANK] POSITION; provisional position, place it)",
    ),
    ("Conversión", "Conversion"),
    (" Volante", " Steering wheel"),
    (
        "Monta el volante (STEER_HR). Sin marcar, el coche no lleva volante ni piloto. Con volante puedes añadir además el piloto y sus manos.",
        "Fits the steering wheel (STEER_HR). Unchecked, the car has no wheel and no driver. With a wheel you can also add the driver and hands.",
    ),
    (
        "Monta el volante (STEER_HR). Sin marcar, el coche no lleva volante ni piloto; al cambiarlo el modelo 3D se reconstruye en la próxima ejecución. Con volante puedes elegir su material y añadir el piloto.",
        "Fits the steering wheel (STEER_HR). Unchecked, the car has no wheel and no driver; changing it rebuilds the 3D model on the next run. With a wheel you can pick its material and add the driver.",
    ),
    ("Disponible en la ventana principal.", "Available in the main window."),
    ("Abrir en pestaña nueva", "Open in new tab"),
    ("Tareas en ejecución", "Running tasks"),
    ("Minimizar", "Minimize"),
    ("Cerrar", "Close"),
    ("Cancelar", "Cancel"),
    ("iniciada", "started"),
    ("Conversión iniciada", "Conversion started"),
    ("Medida de BeamNG iniciada", "BeamNG measurement started"),
    (
        "Hay una tarea en curso: espera a que termine.",
        "A task is running: wait for it to finish.",
    ),
    ("iniciando…", "starting…"),
    ("ejecutándose…", "running…"),
    ("en caché", "cached"),
    ("fallo", "failed"),
    ("omitida", "skipped"),
    (
        "Cancelando al terminar la etapa en curso…",
        "Cancelling when the current stage ends…",
    ),
    (
        "Pulsa «Generar vista previa» para crear la vista previa automática (tarda unos segundos).",
        "Press “Generate preview” to create the automatic preview (takes a few seconds).",
    ),
    (
        "Ejecuta antes las etapas con el modelo 3D («Ejecutar etapas (incluye el modelo 3D)» en Conversión) para ajustar las cámaras y los ojos; no hace falta exportar.",
        "First run the stages with the 3D model (“Run stages (includes the 3D model)” in Conversion) to adjust the cameras and eyes; no export needed.",
    ),
    (
        "Mueve las cámaras y los ojos del piloto; los cambios se guardan y se aplicarán en la próxima exportación.",
        "Move the cameras and the driver's eyes; changes are saved and will be applied on the next export.",
    ),
    (
        "Cabina guardada (v{}): se aplicará en la próxima exportación.",
        "Cockpit saved (v{}): it will be applied on the next export.",
    ),
    (
        "Antes de exportar: en la Vista 3D puedes configurar las cámaras, la posición del piloto y la animación del volante (manos). Solo hace falta haber ejecutado las etapas con el modelo 3D; no hace falta exportar.",
        "Before exporting: in the 3D view you can set the cameras, the driver position and the steering animation (hands). You only need to have run the stages with the 3D model; no export needed.",
    ),
    ("Animación de manos y piloto", "Hands and driver animation"),
    ("Esqueleto del piloto", "Driver skeleton"),
    ("Esqueleto del piloto no disponible: {}", "Driver skeleton not available: {}"),
    ("Analizar", "Analyze"),
    (
        ", o la raíz del mod).\n          Se analiza primero; revisa las opciones y pulsa «Comenzar la conversión».",
        ", or the mod root). It is analysed first; review the options and press “Start the conversion”.",
    ),
    (
        ", o la raíz del mod). Se analiza primero; revisa las opciones y pulsa «Comenzar la conversión».",
        ", or the mod root). It is analysed first; review the options and press “Start the conversion”.",
    ),
    ("Revisa las opciones y comienza", "Review the options and start"),
    ("Comenzar la conversión", "Start the conversion"),
    (
        "Este coche tiene varias configuraciones: elige cuál convertir.",
        "This car has several configurations: choose which one to convert.",
    ),
    ("Crear el proyecto", "Create the project"),
    ("Creando el proyecto…", "Creating the project…"),
    ("No se pudo crear el proyecto:", "The project could not be created:"),
    ("Ajustes", "Settings"),
    ("Guardar ajustes", "Save settings"),
    ("Ajustes guardados", "Settings saved"),
    ("Elegir…", "Choose…"),
    ("Masa del piloto por defecto (kg)", "Default driver mass (kg)"),
    ("Assetto Corsa (carpeta de instalación)", "Assetto Corsa (install folder)"),
    (
        "Steam (carpeta; sirve para encontrar AC y BeamNG si no se indican arriba)",
        "Steam (folder; used to find AC and BeamNG if not given above)",
    ),
    (
        "Carpeta de entrega por defecto (dentro de output/ o de BEAM2AC_OUTPUT_ROOTS)",
        "Default delivery folder (inside output/ or BEAM2AC_OUTPUT_ROOTS)",
    ),
    ("En uso: {}", "In use: {}"),
    ("no válido o no encontrado", "invalid or not found"),
    ("no encontrado", "not found"),
    ("Borrar proyecto", "Delete project"),
    ("Proyecto {} borrado", "Project {} deleted"),
    ("Guardar masa", "Save mass"),
    ("Piloto (kg)", "Driver (kg)"),
    (
        "Masa del piloto guardada: las etapas se recalcularán en la próxima exportación",
        "Driver mass saved: the stages will be recalculated on the next export",
    ),
    # --- estructura general ---
    ("Inicio", "Home"),
    ("{} errores", "{} errors"),
    ("{} advertencias", "{} warnings"),
    ("bloqueado", "blocked"),
    ("completo", "complete"),
    ("en curso", "in progress"),
    ("cancelada", "cancelled"),
    ("exportación", "export"),
    ("etapas", "stages"),
    ("Proyectos", "Projects"),
    ("+ Nuevo", "+ New"),
    ("Barra lateral", "Sidebar"),
    ("Ocultar o mostrar la barra lateral", "Show or hide the sidebar"),
    ("Idioma", "Language"),
    ("Convertir un coche", "Convert a car"),
    ("Convertir", "Convert"),
    (
        "Carpeta de una exportación de Automation a BeamNG (la que contiene los",
        "Folder of an Automation export to BeamNG (the one that contains the",
    ),
    (
        ", o la raíz del mod).\n          La conversión empieza sola al elegirlo.",
        ", or the mod root). Conversion starts by itself once you pick it.",
    ),
    (
        ", o la raíz del mod). La conversión empieza sola al elegirlo.",
        ", or the mod root). Conversion starts by itself once you pick it.",
    ),
    ("Elegir carpeta…", "Choose folder…"),
    ("Ver el complemento en GitHub", "View the add-on on GitHub"),
    (
        "instalado, distinto de la versión fijada",
        "installed, different from the pinned version",
    ),
    ("no instalado", "not installed"),
    (
        "no instalado: instálalo en Ajustes o el modelo 3D no se exporta",
        "not installed: install it in Settings or the 3D model is not exported",
    ),
    ("Complemento instalado", "Add-on installed"),
    ("Elegir zip…", "Choose zip…"),
    (
        "Ruta de la carpeta del vehículo o del zip del mod",
        "Path to the vehicle folder or the mod zip",
    ),
    ("Carpeta o zip del vehículo", "Vehicle folder or zip"),
    ("Entorno", "Environment"),
    ("Comprobar", "Check"),
    ("Cómo funciona", "How it works"),
    ("Elige el coche", "Pick the car"),
    ("Conversión automática", "Automatic conversion"),
    ("Ajusta cámaras y ojos en 3D", "Adjust cameras and eyes in 3D"),
    ("Resumen", "Summary"),
    ("Diagnóstico", "Diagnostics"),
    ("Pipeline de conversión", "Conversion pipeline"),
    ("Atributos y decisiones", "Attributes and decisions"),
    ("Resultados", "Results"),
    ("Vista 3D", "3D view"),
    ("Sin proyectos todavía.", "No projects yet."),
    ("sin convertir", "not converted"),
    ("convertido", "converted"),
    ("no convertible", "not convertible"),
    ("incompleto", "incomplete"),
    ("{} en curso", "{} in progress"),
    ("⏳ {} en curso", "⏳ {} in progress"),
    ("carpeta", "folder"),
    ("zip", "zip"),
    ("Error: ", "Error: "),
    # --- estados de etapas ---
    ("hecha", "done"),
    ("en caché", "cached"),
    ("fallida", "failed"),
    ("omitida", "skipped"),
    ("no ejecutada", "not run"),
    # --- análisis ---
    ("No se pudo analizar {}: ", "Could not analyze {}: "),
    ("origen desconocido", "unknown origin"),
    ("exportador", "exporter"),
    (
        "Coche compatible: la conversión empieza automáticamente.",
        "Compatible car: conversion starts automatically.",
    ),
    ("Este coche no se puede convertir. ", "This car cannot be converted. "),
    (
        "Solo se convierten coches creados en Automation y exportados a BeamNG; este parece un coche original de BeamNG u otro mod.",
        "Only cars created in Automation and exported to BeamNG can be converted; this looks like an original BeamNG car or another mod.",
    ),
    (
        "Este coche todavía no se puede convertir. ",
        "This car cannot be converted yet. ",
    ),
    (
        "Faltan {} datos físicos que el conversor no sabe obtener de él.",
        "{} physical values are missing that the converter cannot obtain from it.",
    ),
    ("Sin bloqueos de exportación conocidos.", "No known export blockers."),
    (
        "Hoy no se puede exportar completo: {} claves críticas sin valor.",
        "It cannot be fully exported today: {} critical keys without a value.",
    ),
    ("Componentes detectados", "Detected components"),
    ("Componente", "Component"),
    ("Valor", "Value"),
    ("no tiene", "has none"),
    ("no detectado", "not detected"),
    ("Compatibilidad con Assetto Corsa", "Assetto Corsa compatibility"),
    ("directa", "direct"),
    ("aproximación", "approximation"),
    ("pérdida de fidelidad", "fidelity loss"),
    ("sin equivalente en AC", "no AC equivalent"),
    ("sin investigar", "not researched"),
    ("del origen", "from the source"),
    ("valor de referencia", "reference value"),
    ("formato", "format"),
    ("no aplica", "not applicable"),
    ("propuesta sin aprobar", "unapproved proposal"),
    ("sin regla", "no rule"),
    ("Cobertura por subsistema (claves de AC)", "Coverage by subsystem (AC keys)"),
    ("Subsistema", "Subsystem"),
    ("Claves críticas sin valor ({})", "Critical keys without a value ({})"),
    ("Clave", "Key"),
    ("Estado", "State"),
    ("Qué pasaría en AC", "What would happen in AC"),
    ("Qué hace falta", "What is needed"),
    ("Detalles técnicos del análisis", "Technical details of the analysis"),
    ("Opciones de conversión", "Conversion options"),
    (
        "Nombre del proyecto (vacío al convertir: se elige uno libre)",
        "Project name (empty when converting: a free one is chosen)",
    ),
    ("car_id del coche en Assetto Corsa", "car_id of the car in Assetto Corsa"),
    ("Configuración (.pc)", "Configuration (.pc)"),
    ("Piloto (kg)", "Driver (kg)"),
    (
        "Carpeta de destino (opcional; cualquier carpeta que no sea de AC ni de BeamNG). Vacía: el paquete queda en exports/ del proyecto. Nunca se instala en el juego.",
        "Destination folder (optional; any folder except AC or BeamNG). Empty: the package stays in the project's exports/. It is never installed in the game.",
    ),
    (
        "Carpeta de destino (opcional; dentro de output/ o de BEAM2AC_OUTPUT_ROOTS). Vacía: el paquete queda en exports/ del proyecto. Nunca se instala en el juego.",
        "Destination folder (optional; inside output/ or BEAM2AC_OUTPUT_ROOTS). Empty: the package stays in the project's exports/. It is never installed in the game.",
    ),
    ("p. ej. …/beam2ac/output/entregas", "e.g. …/beam2ac/output/deliveries"),
    ("Elegir destino…", "Choose destination…"),
    (
        "Incluir el piloto sentado (usa un archivo de Kunos de tu instalación local de AC: el paquete NO será distribuible).",
        "Include the seated driver (uses a Kunos file from your local AC install: the package will NOT be distributable).",
    ),
    (
        "Incluir el piloto sentado (usa un archivo de Kunos de tu instalación local de AC: el paquete NO será distribuible). Después puede ajustar cámaras y piloto en «Vista 3D».",
        "Include the seated driver (uses a Kunos file from your local AC install: the package will NOT be distributable). You can adjust cameras and driver afterwards in “3D view”.",
    ),
    ("). Sin escuchar en AC no está validado.", "). Not validated until heard in AC."),
    (
        "Conversión desactivada: el análisis encontró errores bloqueantes (ver «Claves críticas sin valor»). Puede crear el proyecto y resolverlos con decisiones.",
        "Conversion disabled: the analysis found blocking errors (see “Critical keys without a value”). You can create the project and resolve them with decisions.",
    ),
    ("Convertir a Assetto Corsa", "Convert to Assetto Corsa"),
    ("Solo crear el proyecto", "Only create the project"),
    ("Siguiente paso", "Next step"),
    # --- audio ---
    ("WAV detectados", "WAV files detected"),
    ("WAV validados", "WAV files validated"),
    ("Plan de audio generado", "Audio plan generated"),
    ("Banco en la exportación", "Bank in the export"),
    ("Sonido escuchado", "Sound listened to"),
    ("Validado en AC", "Validated in AC"),
    ("Validado acústicamente", "Acoustically validated"),
    ("Audio: ", "Audio: "),
    ("sin datos", "no data"),
    ("audio no inspeccionado en zip", "audio not inspected in zip"),
    ("Audio del motor", "Engine audio"),
    (
        "Carga: {} muestras · retención: {} · rpm {} · plan: {}",
        "Load: {} samples · coast: {} · rpm {} · plan: {}",
    ),
    (
        "El origen no trae muestras de motor: se exporta sin sonido propio.",
        "The source has no engine samples: it is exported without its own sound.",
    ),
    ("Muestras descartadas ({})", "Discarded samples ({})"),
    ("Archivo", "File"),
    ("Motivo", "Reason"),
    # --- car_id ---
    ("Identificador libre en {}.", "Identifier is free in {}."),
    (
        "Assetto Corsa no encontrado: no se pudo comprobar si el identificador ya está instalado.",
        "Assetto Corsa not found: could not check whether the identifier is already installed.",
    ),
    ("Conversión desactivada por el car_id: ", "Conversion disabled by the car_id: "),
    ("Usar {}", "Use {}"),
    # --- conversión ---
    ("Conversión en curso… {}", "Conversion in progress… {}"),
    (
        "Cancelando al terminar la etapa en curso…",
        "Cancelling when the current stage ends…",
    ),
    ("Cancelar conversión", "Cancel conversion"),
    ("Cancelar", "Cancel"),
    ("Registro", "Log"),
    ("Conversión cancelada.", "Conversion cancelled."),
    ("Conversión fallida: {}", "Conversion failed: {}"),
    (
        "Coche convertido: {}. Ajusta ahora las cámaras y los ojos del piloto.",
        "Car converted: {}. Now adjust the cameras and the driver's eyes.",
    ),
    ("Coche convertido en {}", "Car converted in {}"),
    ("No se pudo convertir este coche.", "This car could not be converted."),
    (
        "El conversor encontró problemas que impiden generar un coche utilizable.",
        "The converter found problems that prevent producing a usable car.",
    ),
    ("Ver detalles", "View details"),
    ("código", "code"),
    ("atributo", "attribute"),
    ("detalle", "detail"),
    # --- bancos ---
    ("neumáticos", "tyres"),
    ("aerodinámica", "aerodynamics"),
    (
        "medida propia de este origen (reutilizable)",
        "this source's own measurement (reusable)",
    ),
    (
        "medida reutilizada de otro origen: la huella acotada de este tipo coincide (solo cambió algo ajeno a la medida)",
        "measurement reused from another source: the scoped fingerprint of this kind matches (only something unrelated to the measurement changed)",
    ),
    (
        "OBSOLETA: hay una medida de una versión anterior de este vehículo y ya no corresponde; hay que medir de nuevo (se conserva)",
        "OUTDATED: there is a measurement from an earlier version of this vehicle and it no longer applies; it must be measured again (it is kept)",
    ),
    ("falta", "missing"),
    ("Medidas de BeamNG pendientes", "Pending BeamNG measurements"),
    ("Medidas de BeamNG", "BeamNG measurements"),
    (" · {}", " · {}"),
    (
        "Este origen no tiene medida propia (la huella del contenido es nueva). BeamNG se lanza con una carpeta de usuario aislada, ",
        "This source has no measurement of its own (the content fingerprint is new). BeamNG is launched with an isolated user folder, ",
    ),
    (
        "sin tocar tu instalación; cierra BeamNG antes. Una medida terminada se guarda en measurements/ y nunca se sobrescribe.",
        "without touching its installation; close BeamNG first. A finished measurement is saved in measurements/ and never overwritten.",
    ),
    (
        "Este origen no tiene medida propia (la huella del contenido es nueva). BeamNG se lanza con una carpeta de usuario aislada, sin tocar tu instalación; cierra BeamNG antes. Una medida terminada se guarda en measurements/ y nunca se sobrescribe.",
        "This source has no measurement of its own (the content fingerprint is new). BeamNG is launched with an isolated user folder, without touching its installation; close BeamNG first. A finished measurement is saved in measurements/ and never overwritten.",
    ),
    ("Medir {} en BeamNG (≈ {} min)", "Measure {} in BeamNG (≈ {} min)"),
    (
        "Trabajo recuperable: al medir de nuevo se reanuda sin repetir las sesiones hechas; una sesión a medias nunca se registra como válida.",
        "Recoverable work: measuring again resumes without repeating finished sessions; a half-done session is never recorded as valid.",
    ),
    (
        "BeamNG está abierto: ciérrelo antes de medir.",
        "BeamNG is open: close it before measuring.",
    ),
    ("Cerrando BeamNG…", "Closing BeamNG…"),
    ("Cancelar (cierra BeamNG)", "Cancel (closes BeamNG)"),
    ("{}: ejecutándose… ", "{}: running… "),
    ("sesión {} · {} s de ≈ {} s", "session {} · {} s of ≈ {} s"),
    (" · último registro del juego: {}", " · last game record: {}"),
    (
        "Banco cancelado (estado: incompleto, nada se registró como medida). Las sesiones terminadas se conservan: al medir de nuevo se reanuda.",
        "Bench cancelled (state: incomplete, nothing was recorded as a measurement). Finished sessions are kept: measuring again resumes.",
    ),
    ("Banco fallido (estado: fallido): {}", "Bench failed (state: failed): {}"),
    (
        "Medida escrita ({}). Reanalizando el vehículo…",
        "Measurement written ({}). Re-analyzing the vehicle…",
    ),
    (
        "Analizando… (lee la configuración completa; puede tardar)",
        "Analyzing… (reads the whole configuration; may take a while)",
    ),
    ("Analizando…", "Analyzing…"),
    ("Proyecto {} creado", "Project {} created"),
    # --- entorno ---
    ("Elemento", "Item"),
    ("sí", "yes"),
    ("no", "no"),
    ("Assetto Corsa", "Assetto Corsa"),
    (
        "no encontrado (la exportación funciona; no se podrá comprobar si un id ya está instalado)",
        "not found (export still works; it cannot be checked whether an id is already installed)",
    ),
    ("Custom Shaders Patch", "Custom Shaders Patch"),
    ("Coches beam2ac instalados", "Installed beam2ac cars"),
    ("Circuitos y apps beam2ac instalados", "Installed beam2ac tracks and apps"),
    ("ninguno", "none"),
    ("instalado", "installed"),
    ("no detectado", "not detected"),
    (
        "no encontrado: la exportación saldría sin KN5",
        "not found: the export would come out without a KN5",
    ),
    ("Catálogo de reglas", "Rule catalog"),
    ("{} reglas, {} atributos", "{} rules, {} attributes"),
    ("error: {}", "error: {}"),
    (
        "Esta aplicación no instala coches ni abre los juegos. La validación en el juego se hace aparte.",
        "This application does not install cars or open the games. In-game validation is done separately.",
    ),
    (
        "Análisis con el catálogo de reglas (sin las decisiones del proyecto; estas se ven en «Atributos y decisiones»).",
        "Analysis with the rule catalog (project decisions included; see them in “Attributes and decisions”).",
    ),
    # --- nuevo proyecto ---
    ("Nuevo proyecto", "New project"),
    (
        "Solo se escribe en output/projects/<nombre>. El vehículo de origen se lee, nunca se modifica.",
        "Only output/projects/<name> is written. The source vehicle is read, never modified.",
    ),
    ("Nombre (letras, dígitos, _ . -)", "Name (letters, digits, _ . -)"),
    ("Vehículo de BeamNG", "BeamNG vehicle"),
    (
        "La lista sale de dos sitios: los coches (.zip) de tu carpeta de mods de BeamNG (%LOCALAPPDATA%\\BeamNG\\BeamNG.drive\\current\\mods; ahí están las exportaciones de Automation) y las carpetas de muestra del proyecto (sample_beamng/vehicles). Para otro coche, use «Convertir un coche» en Inicio y elige tu carpeta o zip.",
        "The list comes from two places: the cars (.zip) in your BeamNG mods folder (%LOCALAPPDATA%\\BeamNG\\BeamNG.drive\\current\\mods; Automation exports are there) and the project's sample folders (sample_beamng/vehicles). For any other car, use “Convert a car” on Home and pick its folder or zip.",
    ),
    (
        "Un .pc es una configuración del coche en BeamNG: la combinación concreta de piezas y opciones (motor, caja, ruedas, pintura…). Un mismo vehículo puede traer varias; se convierte una cada vez. Ejemplo: 35b84.pc es la configuración «35b84» del Seat Ibiza exportado desde Automation (el nombre es solo un identificador).",
        "A .pc is a car configuration in BeamNG: the specific combination of parts and options (engine, gearbox, wheels, paint…). One vehicle can ship several; one is converted at a time. Example: 35b84.pc is configuration “35b84” of the Seat Ibiza exported from Automation (the name is just an identifier).",
    ),
    (
        "common.zip de BeamNG (solo zips; opcional)",
        "BeamNG common.zip (zips only; optional)",
    ),
    (
        "common.zip es el paquete de recursos compartidos del juego (texturas y materiales comunes). Algunos coches lo necesitan para tener todas sus texturas y piezas; los exportados de Automation suelen ser autosuficientes y no hace falta. Está en la carpeta del juego: …/BeamNG.drive/content/vehicles/common.zip.",
        "common.zip is the game's shared resources package (common textures and materials). Some cars need it to have all their textures and parts; Automation exports are usually self-contained and don't need it. It is in the game folder: …/BeamNG.drive/content/vehicles/common.zip.",
    ),
    (
        "Carpeta data/ de referencia para comparar (opcional, solo lectura)",
        "Reference data/ folder to compare with (optional, read-only)",
    ),
    (
        "Es la carpeta data/ de un coche YA hecho para Assetto Corsa (tus archivos .ini y .lut). Solo sirve para comparar nuestros valores con los de ese coche; no cambia la conversión. Déjela vacía si no tiene una.",
        "This is the data/ folder of a car ALREADY made for Assetto Corsa (its .ini and .lut files). It is only used to compare our values with that car's; it does not change the conversion. Leave it empty if you don't have one.",
    ),
    ("Masa del piloto (kg)", "Driver mass (kg)"),
    ("Crear proyecto", "Create project"),
    (
        "No se encontraron vehículos de BeamNG (sample_beamng/vehicles ni la carpeta de mods).",
        "No BeamNG vehicles found (neither sample_beamng/vehicles nor the mods folder).",
    ),
    (
        "Referencias de AC (emparejamiento, sin confirmar): ",
        "AC references (pairing, unconfirmed): ",
    ),
    (
        "Sin referencia de AC emparejada para este vehículo.",
        "No AC reference paired for this vehicle.",
    ),
    ("cargando…", "loading…"),
    ("comprobando…", "checking…"),
    ("creado desde el análisis previo", "created from the prior analysis"),
    # --- proyecto ---
    (
        "{} · creado {} · {} decisiones del proyecto",
        "{} · created {} · {} project decisions",
    ),
    (
        "Abre esta pestaña para cargar el editor (tarda unos segundos la primera vez).",
        "Open this tab to load the editor (takes a few seconds the first time).",
    ),
    (
        "Editor de atributos del proyecto: solo admite decisiones válidas para el modelo de datos (unidades compatibles, tablas LUT con x creciente, justificación obligatoria). Cada decisión se añade al historial; nada se sobrescribe.",
        "Project attribute editor: it only accepts decisions valid for the data model (compatible units, LUT tables with increasing x, mandatory justification). Each decision is added to the history; nothing is overwritten.",
    ),
    ("Editor de atributos", "Attribute editor"),
    ("etapas con resultado", "stages with a result"),
    ("decisiones del proyecto", "project decisions"),
    ("bloqueos de exportación", "export blockers"),
    ("intentos de exportación", "export attempts"),
    ("Última exportación", "Last export"),
    ("Intento {} ({}): ", "Attempt {} ({}): "),
    (" · {} errores, {} advertencias", " · {} errors, {} warnings"),
    (
        " · NO distribuible (deriva de archivos locales de Kunos)",
        " · NOT distributable (derived from local Kunos files)",
    ),
    (
        "Validación automática: estructura, referencias y hashes. Prueba en el juego: ",
        "Automatic validation: structure, references and hashes. In-game test: ",
    ),
    ("NO realizada", "NOT done"),
    ("Sin exportaciones todavía.", "No exports yet."),
    ("Bloqueos antes de exportar", "Blockers before exporting"),
    ("Notas: {}", "Notes: {}"),
    ("error (bloquea)", "error (blocks)"),
    ("advertencia", "warning"),
    ("gravedad", "severity"),
    ("tipo", "type"),
    ("Sin errores en los INI resueltos.", "No errors in the resolved INI files."),
    (
        "{} claves sin decisión que no bloquean (AC usaría su valor interno). La exportación vuelve a validar el paquete completo.",
        "{} keys without a decision that do not block (AC would use its internal value). The export validates the whole package again.",
    ),
    (
        "Exportar (intento nuevo en exports/NNN; no instala nada)",
        "Export (new attempt in exports/NNN; installs nothing)",
    ),
    ("Exportar", "Export"),
    ("car_id (opcional, [a-z0-9_])", "car_id (optional, [a-z0-9_])"),
    ("beam2ac_<vehículo>", "beam2ac_<vehicle>"),
    (
        " piloto local: pose y manos (lee un archivo de Kunos; el paquete será NO distribuible)",
        " local driver: pose and hands (reads a Kunos file; the package will be NOT distributable)",
    ),
    (
        "Ruta de Assetto Corsa (solo lectura; necesaria para el piloto local)",
        "Assetto Corsa path (read-only; needed for the local driver)",
    ),
    (
        "Banco de sonido precompilado (carpeta con <id>.bank y GUIDs.txt; opcional)",
        "Precompiled sound bank (folder with <id>.bank and GUIDs.txt; optional)",
    ),
    (
        "Id para el que se construyó el banco (si es otro)",
        "Id the bank was built for (if different)",
    ),
    (
        " Confirmo: crear un intento de exportación nuevo",
        " I confirm: create a new export attempt",
    ),
    ("1 · Etapas del pipeline", "1 · Pipeline stages"),
    (
        "Cada etapa reutiliza su resultado si las entradas no cambian; un fallo se conserva y no se sobrescribe nada.",
        "Each stage reuses its result if its inputs do not change; a failure is kept and nothing is overwritten.",
    ),
    ("Ejecutar etapas", "Run stages"),
    ("2 · Decisiones pendientes", "2 · Pending decisions"),
    ("Abrir el editor de atributos", "Open the attribute editor"),
    ("3 · Exportación", "3 · Export"),
    ("resumen", "summary"),
    ("Tarea {}: {} — en curso…", "Task {}: {} — in progress…"),
    ("Tarea {}: {} — {}", "Task {}: {} — {}"),
    (
        " · intento {}: {} ({} errores, {} advertencias)",
        " · attempt {}: {} ({} errors, {} warnings)",
    ),
    ("Intentos de exportación", "Export attempts"),
    ("Sin exportaciones.", "No exports."),
    ("intento", "attempt"),
    ("veredicto", "verdict"),
    ("errores", "errors"),
    ("advertencias", "warnings"),
    ("distribuible", "distributable"),
    ("fecha", "date"),
    ("ver", "view"),
    ("no distribuible", "not distributable"),
    ("Intento {}: ", "Attempt {}: "),
    (
        "Hashes verificados: el paquete coincide con su manifiesto.",
        "Hashes verified: the package matches its manifest.",
    ),
    (
        "Cambios respecto al manifiesto: {} {}",
        "Changes compared with the manifest: {} {}",
    ),
    (" · NO distribuible: {}", " · NOT distributable: {}"),
    ("Ver informe", "View report"),
    ("Ver manifiesto", "View manifest"),
    ("Abrir carpeta en el explorador", "Open folder in the file explorer"),
    ("Errores ({})", "Errors ({})"),
    ("Advertencias ({})", "Warnings ({})"),
    ("Archivos ({})", "Files ({})"),
    ("ninguno", "none"),
    ("ninguna", "none"),
    ("mostrar", "show"),
    ("ruta", "path"),
    ("origen", "source"),
    ("decisiones", "decisions"),
    ("¿Abrir {} en el explorador de archivos?", "Open {} in the file explorer?"),
    ("Abierto: {}", "Opened: {}"),
    (
        "{}: mueve las cámaras y los ojos del piloto; los cambios se guardan y se aplican al coche.",
        "{}: move the cameras and the driver's eyes; changes are saved and applied to the car.",
    ),
    ("Abrir carpeta del coche", "Open car folder"),
    (
        "Convierte primero un coche para ajustar sus cámaras y ojos.",
        "Convert a car first to adjust its cameras and eyes.",
    ),
    (
        "Cabina guardada (v{}): aplicando al coche…",
        "Cockpit saved (v{}): applying to the car…",
    ),
    (
        "Coche actualizado con las nuevas posiciones.",
        "Car updated with the new positions.",
    ),
    ("No se pudo actualizar el coche: {}", "Could not update the car: {}"),
    ("errores de validación", "validation errors"),
    ("Cámaras y piloto", "Cameras and driver"),
    # --- editor de cabina ---
    ("Ojos / cámara interior (DRIVEREYES)", "Eyes / interior camera (DRIVEREYES)"),
    ("Cámara capó (BONNET_CAMERA_POS)", "Bonnet camera (BONNET_CAMERA_POS)"),
    ("Cámara parachoques (BUMPER_CAMERA_POS)", "Bumper camera (BUMPER_CAMERA_POS)"),
    ("Caderas del piloto (driver_base_pos.knh)", "Driver hips (driver_base_pos.knh)"),
    ("techo no encontrado sobre las caderas", "roof not found above the hips"),
    (
        "holgura de cabeza: {} m sobre la referencia validada (techo {} m)",
        "head clearance: {} m above the validated reference (roof {} m)",
    ),
    (
        "¡cabeza {} m por encima de la holgura validada (techo {} m)!",
        "head {} m above the validated clearance (roof {} m)!",
    ),
    ("cambios sin guardar", "unsaved changes"),
    ("guardado: versión {}", "saved: version {}"),
    (
        "Restaurado a los valores originales (versión {}).",
        "Restored to the original values (version {}).",
    ),
    (
        "Guardado (versión {}). Se aplica al coche automáticamente.",
        "Saved (version {}). It is applied to the car automatically.",
    ),
    ("sin ajustes guardados", "no saved adjustments"),
    (
        "Arrastra el gizmo o escribe el valor. Esfera sólida = actual; malla = original.",
        "Drag the gizmo or type the value. Solid sphere = current; mesh = original.",
    ),
    ("Restaurar este", "Restore this one"),
    ("¿Restaurar todos los valores originales?", "Restore all original values?"),
    ("Restaurar todo", "Restore all"),
    (
        "Las caderas son independientes de los ojos. Esfera del casco: estimación (r 0,15 m).",
        "The hips are independent of the eyes. Helmet sphere: estimate (r 0.15 m).",
    ),
    ("Caderas originales: ", "Original hips: "),
    ("Guardar", "Save"),
    ("Piloto", "Driver"),
    ("Versiones", "Versions"),
    ("Orientación", "Orientation"),
    ("cargando…", "loading…"),
    ("beam2ac · cámaras y piloto", "beam2ac · cameras and driver"),
    ("beam2ac · vista 3D", "beam2ac · 3D view"),
    ("{} nulos WHEEL_xx", "{} WHEEL_xx nulls"),
    ("ojos del piloto", "driver's eyes"),
    ("cámara capó", "bonnet camera"),
    ("cámara parachoques", "bumper camera"),
    ("pose del piloto: {}", "driver pose: {}"),
    ("driver_base_pos.knh presente", "driver_base_pos.knh present"),
    ("pose por defecto", "default pose"),
    # --- editor de atributos (app.js / index.html) ---
    ("beam2ac · atributos", "beam2ac · attributes"),
    ("· revisión de atributos", "· attribute review"),
    ("Elige un atributo de la lista.", "Pick an attribute from the list."),
    ("Filtrar por estado", "Filter by state"),
    (
        "Buscar atributo (p. ej. TOTALMASS, tyres.ini)…",
        "Search attribute (e.g. TOTALMASS, tyres.ini)…",
    ),
    ("conocido", "known"),
    ("inferido", "inferred"),
    ("ambiguo", "ambiguous"),
    ("no aplicable", "not applicable"),
    ("requisito de formato", "format requirement"),
    ("intervención manual", "manual intervention"),
    (
        "Aceptar la propuesta o el valor mostrado",
        "Accept the proposal or the shown value",
    ),
    ("Introducir un valor manual", "Enter a manual value"),
    ("Definir una transformación", "Define a transformation"),
    (
        "Declarar sin correspondencia conocida",
        "Declare as having no known correspondence",
    ),
    ("Dejar pendiente", "Leave pending"),
    ("Rechazar la propuesta", "Reject the proposal"),
    ("Revertir la decisión vigente", "Revert the current decision"),
    ("solo esta variante", "this variant only"),
    ("este vehículo (todas sus variantes)", "this vehicle (all its variants)"),
    (
        "familia (se guarda; no se aplica sin regla aprobada)",
        "family (saved; not applied without an approved rule)",
    ),
    (
        "arquitectura (se guarda; no se aplica sin regla aprobada)",
        "architecture (saved; not applied without an approved rule)",
    ),
    ("requiere aprobación", "requires approval"),
    ("Valor: ", "Value: "),
    ("Problemas abiertos", "Open issues"),
    ("Confianza (criterios)", "Confidence (criteria)"),
    (
        "Entradas de origen (valor, unidad, evidencia)",
        "Source inputs (value, unit, evidence)",
    ),
    ("Reglas descartadas", "Discarded rules"),
    (
        "Candidatos medidos (fase 5, no aplicados)",
        "Measured candidates (phase 5, not applied)",
    ),
    (
        "Referencias de Assetto Corsa ({} contenidos independientes)",
        "Assetto Corsa references ({} independent contents)",
    ),
    ("sin referencias para esta clave", "no references for this key"),
    (
        "índice de referencias no cargado (--refs)",
        "reference index not loaded (--refs)",
    ),
    ("Reglas del catálogo", "Catalog rules"),
    ("Historial de decisiones de este vehículo", "Decision history of this vehicle"),
    ("sustituye a", "replaces"),
    ("Qué se acepta", "What is accepted"),
    ("la propuesta o el valor resuelto", "the proposal or the resolved value"),
    ("un candidato medido", "a measured candidate"),
    ("Índice del candidato", "Candidate index"),
    ("Valor (número, texto o lista JSON)", "Value (number, text or JSON list)"),
    ("Unidad (solo compatibles)", "Unit (compatible ones only)"),
    ("Entrada x (hecho del vehículo)", "Input x (vehicle fact)"),
    ("Fórmula (texto)", "Formula (text)"),
    ("Justificación (obligatoria)", "Justification (mandatory)"),
    ("Guardar decisión", "Save decision"),
    (
        "Se añade al historial del proyecto; nunca se sobrescribe una decisión anterior.",
        "It is added to the project history; an earlier decision is never overwritten.",
    ),
    ("Parámetros: JSON inválido", "Parameters: invalid JSON"),
    ("Acción", "Action"),
    ("Alternativas", "Alternatives"),
    ("Autor", "Author"),
    ("Decisión", "Decision"),
    ("Supuestos", "Assumptions"),
    ("Transformación", "Transformation"),
    ("Ámbito", "Scope"),
    ("válida", "valid"),
    ("pendiente", "pending"),
    ("provisional", "provisional"),
    ("validado", "validated"),
    ("verificado", "verified"),
    ("cumpliría", "would comply"),
    ("no cumple", "does not comply"),
    (
        "Validación automática: estructura, referencias y hashes. Probado en Assetto Corsa: ",
        "Automatic validation: structure, references and hashes. Tested in Assetto Corsa: ",
    ),
    (". Probado en Assetto Corsa: ", ". Tested in Assetto Corsa: "),
    ("todavía no", "not yet"),
    ("sí", "yes"),
    ("Ejecutar etapas", "Run stages"),
    (
        "BeamNG.drive (carpeta de instalación; sale de Steam si se deja vacío)",
        "BeamNG.drive (install folder; taken from Steam if left empty)",
    ),
    (
        "Mods de BeamNG (carpeta con los .zip; por defecto la de usuario de BeamNG)",
        "BeamNG mods (folder with the .zip files; defaults to the BeamNG user folder)",
    ),
    (
        "Carpeta de proyectos (se aplica al reiniciar la aplicación)",
        "Projects folder (applies after restarting the app)",
    ),
    (
        "Para qué: encontrar tu Assetto Corsa. Se usa solo en LECTURA: comprobar que el id del coche no esté ya instalado, leer coches de referencia de Kunos y detectar Custom Shaders Patch. Importancia: media. Sin ella la conversión funciona, pero no se avisa de ids repetidos. Nunca se instala nada ahí sin tu permiso.",
        "Purpose: locate your Assetto Corsa. Used READ-ONLY: check the car id is not already installed, read Kunos reference cars and detect Custom Shaders Patch. Importance: medium. Without it conversion still works, but repeated ids are not flagged. Nothing is ever installed there without your permission.",
    ),
    (
        "Para qué: autodetectar AC y BeamNG a partir de tu biblioteca de Steam. Importancia: baja; si ya indicas las rutas de AC y BeamNG, no hace falta.",
        "Purpose: auto-detect AC and BeamNG from your Steam library. Importance: low; if you already set the AC and BeamNG paths it is not needed.",
    ),
    (
        "Para qué: solo para los bancos de medida (neumáticos y aerodinámica), que lanzan BeamNG con una carpeta de usuario aislada para medir el coche. Importancia: baja para convertir (la conversión NO lee la instalación de BeamNG: parte del zip/carpeta exportado desde Automation). Déjala vacía si no vas a usar esas medidas.",
        "Purpose: only for the measurement benches (tyres and aerodynamics), which launch BeamNG with an isolated user folder to measure the car. Importance: low for converting (conversion does NOT read the BeamNG install: it starts from the zip/folder exported from Automation). Leave empty if you will not use those measurements.",
    ),
    (
        "Para qué: de aquí sale la lista de coches; ahí están los .zip que Automation exporta a BeamNG. Importancia: alta para elegir coches desde la lista. Si está vacía puedes usar «Convertir un coche» y elegir cualquier carpeta o zip.",
        "Purpose: the car list comes from here; this is where the .zip files Automation exports to BeamNG live. Importance: high for picking cars from the list. If empty you can use «Convert a car» and pick any folder or zip.",
    ),
    (
        "Para qué: dónde se guardan tus proyectos (etapas, decisiones y resultados). Importancia: media; cámbiala para usar otro disco. Se aplica al reiniciar la aplicación.",
        "Purpose: where your projects are stored (stages, decisions and results). Importance: medium; change it to use another disk. Applied when the app restarts.",
    ),
    (
        "Para qué: dónde se deja el paquete del coche exportado. Importancia: baja; vacía, el paquete queda en la carpeta exports/ del proyecto. No puede ser una carpeta de AC ni de BeamNG.",
        "Purpose: where the exported car package is placed. Importance: low; if empty, the package stays in the project's exports/ folder. It cannot be an AC or BeamNG folder.",
    ),
    (
        "Carpeta de entrega por defecto (cualquier carpeta que no sea de AC ni de BeamNG)",
        "Default delivery folder (any folder except AC or BeamNG)",
    ),
    (" Añadir el piloto sentado y sus manos", " Add the seated driver and hands"),
    (
        "Copia la pose del piloto y las manos de un coche de Kunos instalado en tu Assetto Corsa (solo se lee, nunca se modifica). Sin esto el coche se juega sin piloto visible. Como usa material del juego original, el paquete es solo para tu equipo: no se puede compartir ni publicar. Después puede ajustar cámaras y piloto en «Vista 3D».",
        "Copies the driver pose and hands from a Kunos car installed in your Assetto Corsa (read-only, never modified). Without it the car is driven with no visible driver. Because it uses material from the original game, the package is for your own PC only: it cannot be shared or published. You can adjust cameras and driver later in “3D view”.",
    ),
    (
        "Copia la pose del piloto y las manos de un coche de Kunos de tu Assetto Corsa (indica tu carpeta aquí abajo; solo se lee). Sin esto el coche se juega sin piloto visible. Como usa material del juego original, el paquete es solo para tu equipo: no se puede compartir ni publicar.",
        "Copies the driver pose and hands from a Kunos car in your Assetto Corsa (give its folder below; read-only). Without it the car is driven with no visible driver. Because it uses material from the original game, the package is for your own PC only: it cannot be shared or published.",
    ),
    (
        "Ruta de Assetto Corsa (solo lectura; necesaria para el piloto)",
        "Assetto Corsa folder (read-only; needed for the driver)",
    ),
    (
        "Banco de sonido ya hecho (carpeta con <id>.bank y GUIDs.txt; opcional)",
        "Ready-made sound bank (folder with <id>.bank and GUIDs.txt; optional)",
    ),
    (
        "Id para el que se hizo ese banco (solo si es otro)",
        "Id the bank was made for (only if different)",
    ),
    (" Confirmo crear un intento nuevo", " I confirm: create a new attempt"),
    (
        "Se crea una carpeta nueva exports/NNN dentro del proyecto. No se borra ni se sobrescribe ningún intento anterior y no se instala nada en Assetto Corsa: copiar el coche a content/cars lo haces tú.",
        "A new exports/NNN folder is created inside the project. No earlier attempt is deleted or overwritten and nothing is installed in Assetto Corsa: copying the car to content/cars is up to you.",
    ),
    ("Ejecutar etapas (incluye el modelo 3D)", "Run stages (includes the 3D model)"),
    ("Elegir carpeta…", "Choose folder…"),
    # --- conflicto de masa con la ficha de Automation (src/app/mass_choice.py) ---
    (
        "La masa calculada está por debajo de la declarada. ",
        "The calculated mass is below the declared one. ",
    ),
    (
        "La masa calculada está por encima de la declarada. ",
        "The calculated mass is above the declared one. ",
    ),
    (
        "La masa calculada está por debajo de la declarada",
        "The calculated mass is below the declared one",
    ),
    (
        "La masa calculada está por encima de la declarada",
        "The calculated mass is above the declared one",
    ),
    ("Hay que decidir qué masa usar.", "You need to decide which mass to use."),
    ("Elección:", "Choice:"),
    ("continuar con la masa calculada", "continue with the calculated mass"),
    ("usar la masa que declara Automation", "use the mass declared by Automation"),
    ("masa introducida a mano", "mass entered by hand"),
    ("Cambiar la elección", "Change the choice"),
    ("Decidir la masa", "Decide the mass"),
    ("Masa calculada en el coche:", "Mass calculated on the car:"),
    ("Masa declarada por Automation:", "Mass declared by Automation:"),
    (
        "Elige qué masa (coche sin piloto) debe usar la conversión. La elección se guarda como decisión del proyecto. El centro de gravedad y la inercia no cambian: la diferencia se trata como masa situada en el centro de gravedad.",
        "Choose which mass (car without driver) the conversion must use. The choice is saved as a project decision. The centre of gravity and the inertia do not change: the difference is treated as mass located at the centre of gravity.",
    ),
    ("Continuar con la masa calculada", "Continue with the calculated mass"),
    ("Usar la masa de Automation", "Use Automation's mass"),
    ("Introducir una masa (kg)", "Enter a mass (kg)"),
    ("Usar esta masa", "Use this mass"),
    ("Decidir más tarde", "Decide later"),
    ("Masa del coche sin piloto (kg)", "Car mass without driver (kg)"),
    # --- ventana del volante (steer_detect.py) ---
    ("Volante (STEER_HR)…", "Steering wheel (STEER_HR)…"),
    ("Seleccionar volante", "Select steering wheel"),
    ("Cargando vista 3D, puede tardar", "Loading 3D view, this may take a while"),
    ("Vista avanzada", "Advanced view"),
    ("Vista simple", "Simple view"),
    ("Nombre del coche", "Car name"),
    ("Palanca de cambios", "Gear shifter"),
    ("Volante (STEER_HR)", "Steering wheel (STEER_HR)"),
    (
        "Detección automática del volante del modelo y, si falla, elección manual de su material.",
        "Automatic detection of the model's steering wheel and, if it fails, manual choice of its material.",
    ),
    ("Cargando los materiales del modelo…", "Loading the model's materials…"),
    (
        "El conversor busca un aro delante de los ojos del piloto. Si no acierta, elige el material del aro; las radios y el resto se calculan alrededor.",
        "The converter looks for a ring in front of the driver's eyes. If it gets it wrong, choose the ring's material; the spokes and the rest are worked out around it.",
    ),
    ("Detección automática ahora:", "Automatic detection now:"),
    ("no encuentra volante", "no steering wheel found"),
    ("Detectar automáticamente", "Detect automatically"),
    ("Material del aro del volante", "Steering wheel ring material"),
    ("— automático (sin elección) —", "— automatic (no choice) —"),
    ("Pequeños y cerca de los ojos", "Small and close to the eyes"),
    ("Resto de materiales", "Other materials"),
    ("Guardar", "Save"),
    ("Cerrar", "Close"),
    # --- instalar en AC, detalles del coche y portada ---
    (
        "Instalar en Assetto Corsa y sobrescribir si ya existe un coche con el mismo car_id",
        "Install into Assetto Corsa and overwrite if a car with the same car_id exists",
    ),
    (
        "Copia el coche exportado a content/cars de la ruta de Assetto Corsa configurada en Ajustes (o la del formulario). Si ya había un coche con ese car_id, su carpeta se mueve a la papelera de beam2ac (recuperable) antes de copiar. Solo coches «beam2ac_…»; con veredicto «bloqueado» no se instala.",
        "Copies the exported car to content/cars of the Assetto Corsa path set in Settings (or the form's). If a car with that car_id already existed, its folder is moved to beam2ac's trash (recoverable) before copying. Only “beam2ac_…” cars; with a “blocked” verdict nothing is installed.",
    ),
    ("Detalles del coche…", "Car details…"),
    ("Detalles del coche", "Car details"),
    (
        "Descripción, clase, marca, país, año, autor, etiquetas e imagen de portada que verás en la lista de coches de AC.",
        "Description, class, brand, country, year, author, tags and the cover image you will see in AC's car list.",
    ),
    (
        "Lo que dejes vacío se queda como lo calcula el conversor (en gris, el valor de la última exportación).",
        "Whatever you leave empty stays as the converter computes it (in grey, the value from the last export).",
    ),
    ("Descripción", "Description"),
    ("Clase", "Class"),
    ("— sin clase —", "— no class —"),
    ("Marca", "Brand"),
    ("País", "Country"),
    ("Año", "Year"),
    ("Autor", "Author"),
    ("Etiquetas (separadas por comas)", "Tags (comma-separated)"),
    ("Imagen de portada", "Cover image"),
    (
        "Si no subes ninguna, se genera una vista desde arriba en diagonal del coche con sus texturas. Se recorta a 16:9.",
        "If you upload none, a diagonal top view of the car with its textures is generated. It is cropped to 16:9.",
    ),
    ("Quitar la imagen subida", "Remove the uploaded image"),
    ("Cargando…", "Loading…"),
    ("Sin vista previa", "No preview"),
    # --- masa del piloto en Exportar, vista previa de la portada, piloto genérico ---
    ("Masa del piloto (kg)", "Driver mass (kg)"),
    (
        "Entra en el cálculo de la masa total, el centro de gravedad y la inercia; al exportar se guarda en el proyecto (las etapas se recalculan solas).",
        "It enters the total mass, centre of gravity and inertia calculation; on export it is saved in the project (the stages recalculate by themselves).",
    ),
    (
        "Generando la vista previa automática (unos segundos)…",
        "Generating the automatic preview (a few seconds)…",
    ),
    (
        "Vista previa automática: es la que llevará el coche si no subes una imagen.",
        "Automatic preview: it is the one the car will carry if you do not upload an image.",
    ),
    ("Imagen subida por ti.", "Image uploaded by you."),
    ("Imagen elegida (se aplica al guardar).", "Chosen image (applied on save)."),
    ("Generar vista previa", "Generate preview"),
    # --- ajustes en modal, avisos de Inicio, extras del coche, pistas del pipeline (2026-11-23) ---
    ("beam2ac convierte un coche creado en", "beam2ac converts a car created in"),
    ("y exportado a", "and exported to"),
    ("en un coche de", "into a car for"),
    (
        ". Al elegir una carpeta o un zip (o escribir su ruta y pulsar Intro) se crea un",
        ". When you choose a folder or a zip (or type its path and press Enter), a",
    ),
    ("proyecto", "project"),
    (
        "y se abre solo. Antes de empezar, guarda en",
        "is created and opens by itself. Before starting, save in",
    ),
    (
        ") comprueba qué tienes instalado. Un proyecto tiene tres pestañas (el botón «Vista avanzada / simple», junto al título, muestra u oculta los detalles técnicos):",
        ") checks what you have installed. A project has three tabs (the “Advanced / Simple view” button, next to the title, shows or hides the technical details):",
    ),
    (
        ": Resumen, Diagnóstico, Resultados y, a la derecha, el",
        ": Summary, Diagnostics, Results and, on the right, the",
    ),
    ("(donde se convierte de verdad).", "(where the conversion really happens)."),
    (
        ": editor de cámaras (ojos del piloto, capó, parachoques) y, desde ahí, de la animación del volante y las manos. Los cambios se guardan en el proyecto y se aplican al coche.",
        ": editor for the cameras (driver's eyes, bonnet, bumper) and, from there, for the steering wheel and hands animation. Changes are saved in the project and applied to the car.",
    ),
    (
        ": cada valor físico que el conversor necesita (con su origen y confianza). Lo que no se pueda deducir se decide aquí; nada se rellena con ceros.",
        ": every physical value the converter needs (with its origin and confidence). Whatever cannot be deduced is decided here; nothing is filled with zeros.",
    ),
    (
        "El Pipeline (panel «Conversión», a la derecha)",
        "The Pipeline (“Conversion” panel, on the right)",
    ),
    ("Etapas", "Stages"),
    (", más", ", plus"),
    ("Decisiones pendientes", "Pending decisions"),
    (
        ": lo que el conversor no sabe resolver solo (por ejemplo un reparto de tracción o una curva) queda como bloqueo hasta que lo decides en «Atributos y decisiones».",
        ": whatever the converter cannot resolve by itself (for example a drive split or a curve) stays as a blocker until you decide it in “Attributes and decisions”.",
    ),
    ("Exportación", "Export"),
    (
        ": crea una exportación nueva del coche para Assetto Corsa (siempre con volante y piloto). Aquí eliges el",
        ": creates a new export of the car for Assetto Corsa (always with steering wheel and driver). Here you choose the",
    ),
    (", los", ", the"),
    ("detalles del coche", "car details"),
    ("(nombre, descripción, portada…) y los", "(name, description, cover…) and the"),
    ("extras", "extras"),
    (
        "(volante, neumáticos de AC, ABS, control de tracción, reparto de frenada, cambio, turbo). Nunca sobrescribe una exportación anterior ni instala en el juego sin que lo marques. El veredicto es «bloqueado» o «completo, sin probar en el juego».",
        "(steering wheel, AC tyres, ABS, traction control, brake bias, gearbox, turbo). It never overwrites a previous export nor installs into the game unless you tick it. The verdict is “blocked” or “complete, untested in the game”.",
    ),
    (
        "Orden recomendado: guardar rutas en Ajustes → elegir el coche → ejecutar etapas (con el modelo 3D) → resolver decisiones → ajustar cámaras en Vista 3D → exportar. «Exportable» no significa probado: hay que conducirlo en Assetto Corsa para validarlo.",
        "Recommended order: save paths in Settings → choose the car → run stages (with the 3D model) → resolve decisions → adjust cameras in 3D view → export. “Exportable” does not mean tested: you have to drive it in Assetto Corsa to validate it.",
    ),
    (
        ", o la raíz del mod). Se analiza y se crea el proyecto directamente; las opciones se ajustan dentro de él.",
        ", or the mod root). It is analysed and the project is created directly; the options are adjusted inside it.",
    ),
    ("Coche: el material elegido en rojo", "Car: the chosen material in red"),
    ("Solo el material elegido", "Only the chosen material"),
    (
        "Elección guardada: se aplica en la próxima exportación (el modelo se reconstruye).",
        "Choice saved: applied on the next export (the model is rebuilt).",
    ),
    (
        "Sin elección: se usará la detección automática en la próxima exportación.",
        "No choice: automatic detection will be used on the next export.",
    ),
    (
        "Izquierda: el coche con el material elegido en rojo. Derecha: solo ese material. Arrastra para girar, rueda para acercar.",
        "Left: the car with the chosen material in red. Right: only that material. Drag to rotate, wheel to zoom.",
    ),
    (
        "Guardado: se aplica en la próxima exportación.",
        "Saved: applied on the next export.",
    ),
    (
        "El nombre que verás en el menú de selección de coches de Assetto Corsa.",
        "The name you will see in Assetto Corsa's car selection menu.",
    ),
    (
        "Texto que aparece en la ficha del coche dentro del juego.",
        "Text shown on the car's sheet inside the game.",
    ),
    (
        "Categoría para filtrar el coche en el menú (por ejemplo, «street» o «race»).",
        "Category used to filter the car in the menu (for example “street” or “race”).",
    ),
    ("Fabricante que se muestra en la ficha.", "Manufacturer shown on the sheet."),
    (
        "País de origen que se muestra en la ficha.",
        "Country of origin shown on the sheet.",
    ),
    ("Año del modelo.", "Model year."),
    ("Quién figura como creador del coche.", "Who is listed as the car's creator."),
    (
        "Palabras clave para buscar el coche (por ejemplo: turbo, deportivo).",
        "Keywords to find the car (for example: turbo, sports).",
    ),
    (
        "Es la imagen del coche en el menú del juego. Si no subes ninguna, se genera sola una vista del coche desde arriba en diagonal, recortada a 16:9.",
        "It is the car's image in the game menu. If you upload none, a diagonal top-down view of the car is generated automatically, cropped to 16:9.",
    ),
    (
        "Guarda estos datos en el proyecto; se aplican en la próxima exportación",
        "Saves this data in the project; it is applied on the next export",
    ),
    (
        "Descarta la imagen que subiste y vuelve a usar la automática",
        "Discards the image you uploaded and goes back to the automatic one",
    ),
    (
        "Se quitará la imagen subida al guardar.",
        "The uploaded image will be removed on save.",
    ),
    (
        "Vuelve a crear la imagen automática del coche (unos segundos)",
        "Creates the automatic car image again (a few seconds)",
    ),
    ("car_id del coche en Assetto Corsa *", "car_id of the car in Assetto Corsa *"),
    (
        "La ruta de Assetto Corsa se toma de Ajustes: de ahí sale el piloto sentado y sus manos (solo se lee). El coche siempre lleva volante y piloto; como usa material del juego original, el paquete es solo para tu equipo: no se puede compartir ni publicar. Después puedes ajustar cámaras y piloto en «Vista 3D».",
        "The Assetto Corsa path is taken from Settings: the seated driver and hands come from there (read only). The car always has a steering wheel and a driver; since it uses material from the original game, the package is for your own machine only: it cannot be shared or published. Afterwards you can adjust cameras and driver in “3D view”.",
    ),
    (
        "Falta la ruta de Assetto Corsa (de ella se toma el piloto): indícala en Ajustes (rueda de la barra superior).",
        "The Assetto Corsa path is missing (the driver is taken from it): set it in Settings (gear in the top bar).",
    ),
    (
        "Sin esta ruta no se puede tomar el piloto sentado ni sus manos, ni comprobar si el car_id ya está instalado: el botón «Exportar» queda desactivado.",
        "Without this path the seated driver and hands cannot be taken, nor can it be checked whether the car_id is already installed: the “Export” button stays disabled.",
    ),
    (
        "Solo se usa para medir neumáticos y aerodinámica con BeamNG; sin ella esas medidas no están disponibles. Convertir no la necesita.",
        "It is only used to measure tyres and aerodynamics with BeamNG; without it those measurements are unavailable. Converting does not need it.",
    ),
    ("Faltan rutas por guardar en Ajustes", "Paths are missing in Settings"),
    ("Abrir Ajustes", "Open Settings"),
    (
        "Muestra también el resumen, el diagnóstico, los resultados y el editor de atributos",
        "Also shows the summary, diagnostics, results and the attributes editor",
    ),
    (
        "Vuelve a mostrar solo el pipeline, sin los detalles técnicos",
        "Shows only the pipeline again, without the technical details",
    ),
    ("Masa del piloto (kg) *", "Driver mass (kg) *"),
    (
        "Peso del conductor, que se suma al del coche. Cambiarlo modifica el reparto de pesos y, con ello, cómo acelera, frena y gira. Se guarda en el proyecto al exportar.",
        "Weight of the driver, added to the car's. Changing it alters the weight distribution and therefore how the car accelerates, brakes and turns. It is saved in the project on export.",
    ),
    (
        "<vehículo> (se antepone beam2ac_ si falta)",
        "<vehicle> (beam2ac_ is prepended if missing)",
    ),
    (
        "Nombre interno del coche en Assetto Corsa: solo minúsculas, números y «_». Si lo dejas vacío se crea uno a partir del nombre del vehículo. Debe ser distinto del de cualquier coche ya instalado.",
        "Internal name of the car in Assetto Corsa: lowercase letters, numbers and “_” only. If left empty, one is created from the vehicle name. It must differ from any car already installed.",
    ),
    (
        "El coche siempre lleva volante y piloto (sentado, con manos). Como el piloto sale del juego original, el paquete es solo para tu equipo: no se puede compartir ni publicar.",
        "The car always has a steering wheel and a driver (seated, with hands). Since the driver comes from the original game, the package is for your own machine only: it cannot be shared or published.",
    ),
    ("Confirmo crear un intento nuevo *", "I confirm creating a new attempt *"),
    (
        "Obligatoria. Marcada: se crea una carpeta nueva con el coche dentro del proyecto. Nunca se borra ni se sobrescribe una exportación anterior. Sin marcar, el botón Exportar no funciona.",
        "Required. Ticked: a new folder with the car is created inside the project. A previous export is never deleted or overwritten. Unticked, the Export button does not work.",
    ),
    (
        "Marcado: además de exportar, el coche se copia a la carpeta de coches de tu Assetto Corsa y ya podrás conducirlo. Si ya había uno con el mismo car_id, el anterior se guarda en la papelera de beam2ac (recuperable). Desmarcado (lo normal): no se toca el juego y copiar el coche a mano lo haces tú. Un coche «bloqueado» nunca se instala.",
        "Ticked: besides exporting, the car is copied to your Assetto Corsa cars folder and you can drive it right away. If one with the same car_id already existed, the old one goes to the beam2ac recycle folder (recoverable). Unticked (usual): the game is not touched and you copy the car by hand. A “blocked” car is never installed.",
    ),
    (
        "Crea una exportación nueva con todo lo elegido arriba. Hace falta marcar la confirmación.",
        "Creates a new export with everything chosen above. The confirmation must be ticked.",
    ),
    (
        "Una etapa es un paso del análisis del coche (leer los archivos, calcular la física, construir el modelo 3D…). Cada una reutiliza su resultado si nada ha cambiado; si una falla, se conserva el error y no se borra nada.",
        "A stage is one step of the car analysis (reading the files, computing the physics, building the 3D model…). Each one reuses its result if nothing has changed; if one fails, the error is kept and nothing is deleted.",
    ),
    (
        "Son los datos que el conversor no puede deducir solo del coche (por ejemplo, cómo se reparte la tracción). Hasta que los decidas, la exportación queda «bloqueada»: nunca se rellenan con ceros.",
        "This is the data the converter cannot deduce from the car by itself (for example, how the drive is split). Until you decide it, the export stays “blocked”: it is never filled with zeros.",
    ),
    (
        "Muestra cada valor físico del coche y de dónde sale; aquí tomas las decisiones pendientes.",
        "Shows every physical value of the car and where it comes from; this is where you make the pending decisions.",
    ),
    ("Abrir Vista 3D", "Open 3D view"),
    (
        "Para colocar a mano las cámaras, los ojos del piloto y la animación del volante.",
        "To place the cameras, the driver's eyes and the steering animation by hand.",
    ),
    (
        "Exportar crea el coche listo para Assetto Corsa. «Exportado» no significa «probado»: hay que conducirlo en el juego para comprobarlo.",
        "Export creates the car ready for Assetto Corsa. “Exported” does not mean “tested”: you have to drive it in the game to check it.",
    ),
    ("Buscando los neumáticos de Assetto Corsa…", "Looking for Assetto Corsa tyres…"),
    ("Tipos de compuesto", "Compound types"),
    ("Extras del coche (opcionales)", "Car extras (optional)"),
    (
        "Todo lo de este bloque es opcional. Lo que marques se añade al coche y a la pantalla de ajustes («setup») de boxes de Assetto Corsa; lo que no marques no se incluye.",
        "Everything in this block is optional. What you tick is added to the car and to Assetto Corsa's pit setup screen; what you do not tick is not included.",
    ),
    ("El coche no tiene volante", "The car has no steering wheel"),
    (
        "El conversor busca solo el volante en el modelo 3D. Si se equivoca (por ejemplo, coge otra pieza redonda), pulsa aquí y elige tú cuál es el aro. El coche siempre lleva volante y piloto.",
        "The converter finds the steering wheel in the 3D model by itself. If it gets it wrong (for example, it picks another round part), press here and choose the rim yourself. The car always has a steering wheel and a driver.",
    ),
    ("Neumáticos de Assetto Corsa", "Assetto Corsa tyres"),
    (
        "Marca los tipos de neumático del juego original que quieres tener además del convertido (que se llamará «Exported»). Se leen de tu instalación de AC y hacen que el coche solo sirva para tu equipo.",
        "Tick the tyre types from the original game you want in addition to the converted one (which will be called “Exported”). They are read from your AC installation and make the car usable only on your machine.",
    ),
    (
        "ABS, Control de tracción, Frenada y Tipo de cambio",
        "ABS, Traction control, Braking and Gearbox type",
    ),
    ("ABS en el setup", "ABS in the setup"),
    (
        "Marcado: el ABS (el sistema que evita que las ruedas se bloqueen al frenar) se regula en boxes por niveles (tantos como indiques) o como interruptor on/off, según elijas. Desmarcado: el coche no lleva ABS regulable. Es una plantilla de diseño, no una copia medida del coche original.",
        "Ticked: the ABS (the system that stops the wheels locking when braking) is adjusted in the pits by levels (as many as you set) or as an on/off switch, as you choose. Unticked: the car has no adjustable ABS. It is a design template, not a measured copy of the original car.",
    ),
    ("Niveles de ABS", "ABS levels"),
    ("Por niveles", "By levels"),
    ("Desempaquetar un coche de AC", "Unpack an AC car"),
    (
        "Solo si Assetto Corsa es una copia tuya, adquirida legítimamente. Los archivos del juego no son nuestros ni se distribuyen: es solo una automatización 100 % local.",
        "Only if Assetto Corsa is your own, legitimately acquired copy. The game files are not ours and are not distributed: this is only a 100% local automation.",
    ),
    (
        "Falta un coche de Kunos con el data/ desempaquetado: de él se toma el neumático street.",
        "No Kunos car with an unpacked data/ folder was found: the street tyre is taken from one.",
    ),
    ("Tipo:", "Type:"),
    ("Tipo de regulación", "Adjustment type"),
    ("Obligatorio, pero no disponible: {}", "Required but unavailable: {}"),
    ("Interruptor (on/off)", "Switch (on/off)"),
    ("Obligatorio: siempre se incluye", "Required: always included"),
    ("Control de tracción en el setup", "Traction control in the setup"),
    (
        "Marcado: el control de tracción (evita que las ruedas motrices patinen al acelerar) se regula en boxes por niveles o como interruptor on/off, según elijas. Desmarcado: sin control de tracción regulable. También es una plantilla de diseño.",
        "Ticked: the traction control (it stops the driven wheels spinning when accelerating) is adjusted in the pits by levels or as an on/off switch, as you choose. Unticked: no adjustable traction control. It is also a design template.",
    ),
    ("Niveles de control de tracción", "Traction control levels"),
    ("Reparto de frenada en el setup", "Brake bias in the setup"),
    (
        "Marcado: en boxes podrás repartir la fuerza de frenado entre eje delantero y trasero (de −15 a +10 puntos sobre el valor del coche). Desmarcado: el reparto queda fijo.",
        "Ticked: in the pits you will be able to split the braking force between front and rear axle (from −15 to +10 points around the car's value). Unticked: the split stays fixed.",
    ),
    (
        "Marcado: el juego permite usar una palanca de cambios física (volante con palanca). Desmarcado: solo se puede cambiar con las levas o los botones. Solo para cajas manuales o secuenciales.",
        "Ticked: the game allows using a physical gear lever (wheel with shifter). Unticked: gears can only be changed with paddles or buttons. Only for manual or sequential gearboxes.",
    ),
    ("Turbo ajustable del 0 al 100 %", "Adjustable turbo from 0 to 100 %"),
    (
        "Marcado: el turbo se puede regular desde la cabina y arranca al 100 %. Desmarcado: el turbo funciona siempre igual que en el coche original. Es una aproximación sin medir en el juego.",
        "Ticked: the turbo can be adjusted from the cockpit and starts at 100 %. Unticked: the turbo always works like in the original car. It is an approximation not measured in the game.",
    ),
    ("Ver desde", "View from"),
    (
        "Mira desde la posición actual hacia +Z (delante) para ver cómo quedaría la cámara en el juego; «Órbita» vuelve a la vista libre.",
        "Looks from the current position towards +Z (forward) to see how the camera would look in the game; “Orbit” goes back to the free view.",
    ),
    (
        "El modelo 3D se generó sin volante, así que no hay manos ni esqueleto que mostrar.",
        "The 3D model was generated without a steering wheel, so there are no hands or skeleton to show.",
    ),
    ("Regenerar modelo 3D con volante", "Regenerate 3D model with steering wheel"),
    ("Subir 0,1 m", "Raise 0.1 m"),
    ("Bajar 0,1 m", "Lower 0.1 m"),
    ("Entorno", "Environment"),
    ("Cerrar", "Close"),
    # sin Blender ni FMOD (rama technical-spike-self-transformations)
    (
        "Convierte un coche de Automation, exportado a BeamNG, en uno de Assetto Corsa. Guarda antes en Ajustes la ruta de Assetto Corsa; al elegir una carpeta o un zip se crea un proyecto con tres pestañas:",
        "Converts an Automation car, exported to BeamNG, into an Assetto Corsa car. First save the Assetto Corsa path in Settings; choosing a folder or a zip creates a project with three tabs:",
    ),
    (
        "Estado de la instalación de Assetto Corsa, Steam y el catálogo (solo lectura).",
        "State of the Assetto Corsa and Steam installations and the catalog (read-only).",
    ),
    (
        "Sonido: el motor sonará con el audio del coche; el banco de sonido se genera solo.",
        "Sound: the engine will use the car's audio; the sound bank is generated automatically.",
    ),
    (
        "Sonido: el banco de sonido del motor se genera solo a partir de los WAV del coche.",
        "Sound: the engine sound bank is generated automatically from the car's WAV files.",
    ),
    (
        "Analiza el coche y construye su modelo 3D. Puede tardar un par de minutos; lo que ya está calculado se reutiliza.",
        "Analyses the car and builds its 3D model. It can take a couple of minutes; what is already calculated is reused.",
    ),
    (
        "Conversión en curso… (el modelo 3D puede tardar un par de minutos)",
        "Conversion in progress… (the 3D model can take a couple of minutes)",
    ),
    (
        "El banco de sonido del motor se genera al exportar; aquí solo se comprueban los WAV.",
        "The engine sound bank is built when exporting; here only the WAV files are checked.",
    ),
    # conversión guiada (guided.js)
    ("Realizar conversión guiada", "Start guided conversion"),
    ("Conversión guiada", "Guided conversion"),
    ("Salir", "Exit"),
    ("Panel de reglas por versión del exportador (avanzado)", "Rules panel per exporter version (advanced)"),
    ("Panel de reglas", "Rules panel"),
    ("Panel de reglas abierto en otra ventana", "Rules panel opened in another window"),
    ("El panel de reglas ya está abierto", "The rules panel is already open"),
    ("El panel de reglas sirve para mantener las conversiones entre versiones del exportador de Automation.\n\nNo cambies nada si no sabes lo que haces: las reglas afectan a TODOS los coches.\n\n¿Abrirlo?", "The rules panel maintains conversions between Automation exporter versions.\n\nChange nothing unless you know what you are doing: rules affect ALL cars.\n\nOpen it?"),
    ("Abrir en vista avanzada", "Open in advanced view"),
    ("Pasos", "Steps"),
    ("Atrás", "Back"),
    ("Siguiente", "Next"),
    ("Leer los archivos del coche", "Read the car files"),
    ("Calcular la física", "Compute the physics"),
    ("Revisar los datos", "Review the data"),
    ("Medir la forma del coche", "Measure the car shape"),
    ("Preparar los borradores", "Prepare the drafts"),
    (
        "Escribir la configuración de Assetto Corsa",
        "Write the Assetto Corsa configuration",
    ),
    ("Redactar el informe", "Write the report"),
    ("Construir el modelo 3D", "Build the 3D model"),
    ("En marcha", "Running"),
    ("Terminado", "Done"),
    ("Ha fallado", "Failed"),
    ("Omitido", "Skipped"),
    ("Sin empezar", "Not started"),
    ("Ayuda", "Help"),
    (
        "El trabajo sigue en segundo plano. ¿Salir de la conversión guiada?",
        "The task keeps running in the background. Exit the guided conversion?",
    ),
    (
        "¿Salir de la conversión guiada? Lo que ya se ha guardado se conserva en el proyecto; las opciones de los extras se perderán.",
        "Exit the guided conversion? What is already saved stays in the project; the extra options will be lost.",
    ),
    ("Detalle técnico", "Technical detail"),
    ("Se ha cancelado.", "It was cancelled."),
    ("No se ha podido preparar el coche.", "The car could not be prepared."),
    ("Preparar el coche", "Prepare the car"),
    ("Preparando tu coche", "Preparing your car"),
    (
        "Se leen los archivos, se calcula la física y se construye el modelo 3D. Puede tardar unos minutos; no tienes que hacer nada.",
        "The files are read, the physics is computed and the 3D model is built. It can take a few minutes; you don't need to do anything.",
    ),
    ("Ya está, continuar", "Done, continue"),
    (
        "Faltan datos para poder convertir este coche.",
        "Some data is missing to convert this car.",
    ),
    (
        "El conversor no ha podido deducirlos solo. Complétalos en el editor de atributos y vuelve a empezar la conversión guiada.",
        "The converter could not work them out on its own. Fill them in the attribute editor and start the guided conversion again.",
    ),
    ("Volver a comprobar", "Check again"),
    ("Volver a intentarlo", "Try again"),
    ("El coche está preparado. Pulsa «Siguiente».", "The car is ready. Press “Next”."),
    ("¿El coche tiene volante?", "Does the car have a steering wheel?"),
    (
        "Si lo tiene, podrás comprobar que se ha elegido la pieza correcta y colocar las manos del piloto.",
        "If it does, you can check that the right part was picked and place the driver's hands.",
    ),
    (
        "Se saltarán los ajustes del volante y de las manos. El conversor sigue como siempre: si detecta un volante en el modelo, lo incluirá.",
        "The wheel and hand settings will be skipped. The converter behaves as usual: if it detects a wheel in the model, it will include it.",
    ),
    ("Buscando el volante…", "Looking for the steering wheel…"),
    ("Volante elegido por ti:", "Steering wheel chosen by you:"),
    ("Volante detectado:", "Detected steering wheel:"),
    (
        "No se ha encontrado el volante automáticamente. Elígelo tú.",
        "The steering wheel was not found automatically. Choose it yourself.",
    ),
    (
        "¿No estás seguro? Ábrelo: verás la pieza elegida pintada de rojo. Si es correcta, cierra la ventana y pulsa «Siguiente».",
        "Not sure? Open it: the chosen part is painted red. If it is right, close the window and press “Next”.",
    ),
    ("Ver o cambiar el volante", "View or change the steering wheel"),
    ("Sí, tiene volante", "Yes, it has one"),
    ("No tiene volante", "No steering wheel"),
    ("Elige una de las dos respuestas.", "Choose one of the two answers."),
    ("Aplicando el volante", "Applying the steering wheel"),
    (
        "No hay ningún volante en el modelo 3D. Pulsa «Ver o cambiar el volante» para elegirlo, o responde «No tiene volante».",
        "There is no steering wheel in the 3D model. Press “View or change the steering wheel” to choose it, or answer “No steering wheel”.",
    ),
    (
        "No se han podido guardar los cambios: mira el aviso en la columna derecha.",
        "The changes could not be saved: see the message in the right column.",
    ),
    ("Coloca las cámaras", "Place the cameras"),
    (
        "1. Elige un punto en la lista de la derecha. 2. Arrástralo o usa las flechas. 3. Compruébalo con «Ver desde». Si te parece bien como está, pulsa «Siguiente»: los cambios se guardan solos.",
        "1. Pick a point in the list on the right. 2. Drag it or use the arrows. 3. Check it with “View from”. If it looks fine as it is, press “Next”: changes are saved automatically.",
    ),
    ("Manos y volante", "Hands and wheel"),
    ("Ajusta las manos y el volante", "Adjust hands and wheel"),
    (
        "Mueve la barra «Ángulo» o pulsa «Reproducir» para ver girar el volante. Si las manos no encajan, arrastra las bolas de colores. Si te parece bien, pulsa «Siguiente»: los cambios se guardan solos.",
        "Move the “Angle” slider or press “Play” to see the wheel turn. If the hands don't fit, drag the coloured balls. If it looks fine, press “Next”: changes are saved automatically.",
    ),
    ("Datos del coche", "Car details"),
    (
        "Todo es opcional salvo el peso del piloto. Lo que dejes vacío lo rellena el conversor. Pasa el ratón por la «i» para saber qué es cada cosa.",
        "Everything is optional except the driver weight. The converter fills in what you leave empty. Hover the “i” to learn what each item is.",
    ),
    ("Solo minúsculas, números y «_».", "Only lowercase letters, numbers and “_”."),
    (
        "Ya hay un coche instalado con este identificador: al instalar se sustituirá (el anterior se guarda en la papelera de beam2ac).",
        "A car with this ID is already installed: installing will replace it (the old one is kept in the beam2ac trash).",
    ),
    ("Portada", "Cover"),
    ("Usar la automática", "Use the automatic one"),
    (
        "La foto del coche en el menú del juego. Si no subes ninguna, se genera sola una vista del coche.",
        "The car picture in the game menu. If you don't upload one, a view of the car is generated automatically.",
    ),
    ("Logo de la marca", "Brand logo"),
    (
        "Icono cuadrado junto al nombre del coche. Si no subes ninguno se usa el de beam2ac.",
        "Square icon next to the car name. If you don't upload one, the beam2ac logo is used.",
    ),
    ("Identificador (Car ID)", "Identifier (Car ID)"),
    (
        "Nombre interno de la carpeta del coche en Assetto Corsa: minúsculas, números y «_». Se le antepone «beam2ac_» si falta.",
        "Internal name of the car folder in Assetto Corsa: lowercase letters, numbers and “_”. “beam2ac_” is added in front if missing.",
    ),
    ("Peso del piloto (kg)", "Driver weight (kg)"),
    (
        "Peso del conductor, que se suma al del coche. Cambia cómo acelera, frena y gira.",
        "Driver weight, added to the car's. It changes how the car accelerates, brakes and turns.",
    ),
    (
        "El nombre que verás al elegir coche en Assetto Corsa.",
        "The name you will see when choosing a car in Assetto Corsa.",
    ),
    (
        "Texto de la ficha del coche dentro del juego.",
        "Text on the car's info sheet in the game.",
    ),
    (
        "Categoría para filtrar el coche en el menú (por ejemplo «street» = calle, «race» = carreras).",
        "Category to filter the car in the menu (for example “street” or “race”).",
    ),
    ("Fabricante que aparece en la ficha.", "Manufacturer shown on the info sheet."),
    (
        "País de origen que aparece en la ficha.",
        "Country of origin shown on the info sheet.",
    ),
    (
        "Palabras para buscar el coche, separadas por comas (por ejemplo: turbo, deportivo).",
        "Words to search for the car, separated by commas (for example: turbo, sports).",
    ),
    ("Neumáticos extra", "Extra tyres"),
    ("Llamas y detalles 3D", "Flames and 3D details"),
    ("Llamas del escape y detalles 3D", "Exhaust flames and 3D details"),
    ("Ayudas de conducción", "Driving aids"),
    (
        "Se detectan solas. Solo tienes que entrar si quieres revisarlas. Si no, pulsa «Siguiente».",
        "They are detected automatically. Open them only if you want to review them. Otherwise press “Next”.",
    ),
    (
        "Opcional: añade neumáticos del Assetto Corsa original además del convertido.",
        "Optional: add tyres from the original Assetto Corsa besides the converted one.",
    ),
    (
        "Opcional. Las opciones ya marcadas son las recomendadas.",
        "Optional. The options already ticked are the recommended ones.",
    ),
    (
        "Opcional: lo que marques se podrá ajustar en los boxes del juego.",
        "Optional: what you tick can be adjusted in the in-game pit menu.",
    ),
    ("Crear e instalar", "Create and install"),
    ("Todo listo", "All set"),
    (
        "Revisa el resumen. Al pulsar el botón se crea un intento nuevo y se copia el coche a tu Assetto Corsa.",
        "Check the summary. The button creates a new attempt and copies the car into your Assetto Corsa.",
    ),
    ("Control de tracción", "Traction control"),
    ("Reparto de frenada", "Brake bias"),
    ("Turbo ajustable", "Adjustable turbo"),
    ("Llamas del escape", "Exhaust flames"),
    ("automático", "automatic"),
    (
        "El coche usa el piloto del juego original: es solo para tu equipo, no se puede compartir ni publicar.",
        "The car uses the original game's driver: it is for your computer only and cannot be shared or published.",
    ),
    (
        "Crear intento nuevo e instalar en Assetto Corsa",
        "Create new attempt and install in Assetto Corsa",
    ),
    ("Creando el coche…", "Creating the car…"),
    ("¡Coche instalado en Assetto Corsa!", "Car installed in Assetto Corsa!"),
    (
        "Abre el juego y búscalo en la lista de coches. Todavía no está probado: condúcelo para comprobar que va bien.",
        "Open the game and find it in the car list. It is not tested yet: drive it to check it behaves.",
    ),
    ("Terminar", "Finish"),
    (
        "El coche no se ha instalado: se han encontrado errores que lo impiden.",
        "The car was not installed: errors were found that prevent it.",
    ),
    (
        "No se ha podido crear o instalar el coche.",
        "The car could not be created or installed.",
    ),
    ("Ver los errores", "View the errors"),
    ("Revisa el campo marcado.", "Check the highlighted field."),
    (
        "Se creará un intento nuevo y el coche se copiará a tu Assetto Corsa como «{}». Si ya hay un coche con ese identificador, se sustituirá (el anterior se guarda en la papelera de beam2ac). ¿Continuar?",
        "A new attempt will be created and the car copied into your Assetto Corsa as “{}”. A car with that ID will be replaced (the old one is kept in the beam2ac trash). Continue?",
    ),
    (
        "No se han podido guardar los últimos cambios. ¿Salir igualmente?",
        "The latest changes could not be saved. Exit anyway?",
    ),
    (
        "Cuando todas las etapas terminen, se empaqueta y se instala el coche. Puede tardar un poco más.",
        "When all stages finish, the car is packaged and installed. It may take a bit longer.",
    ),
    (
        "(hecho)",
        "(done)",
    ),
    (
        "No (si el conversor detecta uno, se incluye)",
        "No (if the converter detects one, it is included)",
    ),
    (
        "(automático)",
        "(automatic)",
    ),
    (
        "No hay más piezas que se puedan unir a este aro.",
        "There are no more parts that can be joined to this rim.",
    ),
    (
        "Elige antes el aro.",
        "Choose the rim first.",
    ),
    (
        "Al hacer clic en el coche",
        "When clicking the car",
    ),
    (
        "Al hacer clic en el coche:",
        "When clicking the car:",
    ),
    (
        "añadir o quitar una pieza",
        "add or remove a part",
    ),
    (
        "elegir el aro",
        "choose the rim",
    ),
    (
        "Este coche ya trae el volante configurado y comprobado, con todas sus piezas: no hace falta elegir nada y una elección manual no se aplicaría.",
        "This car already has its steering wheel configured and checked, with all its parts: nothing to choose, and a manual choice would not be applied.",
    ),
    (
        "En rojo el aro y en naranja las piezas que giran con él. Izquierda: sobre el coche. Derecha: solo el volante. Arrastra para girar, rueda para acercar. Al añadir, un clic marca la pieza de arriba y otro la quita.",
        "Rim in red and the parts turning with it in orange. Left: on the car. Right: the wheel only. Drag to rotate, scroll to zoom. When adding, one click ticks the top part and another removes it.",
    ),
    (
        "Piezas que giran con el volante",
        "Parts turning with the steering wheel",
    ),
    (
        "(marca las que falten)",
        "(tick the missing ones)",
    ),
    (
        "Añadida: {}. Pulsa «Guardar».",
        "Added: {}. Press “Save”.",
    ),
    (
        "Quitada: {}.",
        "Removed: {}.",
    ),
    (
        "Este coche ya trae el volante configurado. No tienes que elegir nada: pulsa «Siguiente».",
        "This car already has its steering wheel configured. Nothing to choose: press “Next”.",
    ),
    (
        "¿No estás seguro? Ábrelo: verás el aro en rojo y el resto de piezas que giran en naranja. Puedes añadir las que falten. Pulsa «Guardar», cierra la ventana y pulsa «Siguiente».",
        "Not sure? Open it: the rim is red and the other turning parts orange. You can add the missing ones. Press “Save”, close the window and press “Next”.",
    ),
    (
        "(automático: solo la parte cercana al aro)",
        "(automatic: only the part near the rim)",
    ),
    (
        "Coche: en rojo el material que estás viendo, en verde las luces de la lista. Clic = elegir material (clics repetidos van a las capas de dentro)",
        "Car: the material you are viewing in red, the listed lights in green. Click = pick a material (repeated clicks go to inner layers)",
    ),
    (
        "Izquierda: en rojo el material que estás viendo («Ver») y en verde las demás luces de la lista. Derecha: solo el material en rojo. Arrastra para girar, rueda para acercar.",
        "Left: the material you are viewing (“View”) in red and the other listed lights in green. Right: the red material only. Drag to rotate, scroll to zoom.",
    ),
    (
        "{} ya gira con el volante.",
        "{} already turns with the wheel.",
    ),
    (
        "Se usarán las reglas de la versión más parecida sin haberlas comprobado: el coche puede conducir mal. ¿Continuar?",
        "The rules of the closest version will be used without having been checked: the car may drive badly. Continue?",
    ),
    (
        "Este coche viene de una versión de Automation que no está comprobada.",
        "This car comes from an Automation version that has not been checked.",
    ),
    (
        "Se está convirtiendo con la versión más parecida. Pruébalo bien en el juego.",
        "It is being converted with the closest version. Test it well in the game.",
    ),
    (
        "Parte de sus programas internos es distinta de las versiones conocidas. Puedes intentar convertirlo usando la versión más parecida.",
        "Some of its internal scripts differ from the known versions. You can try converting it with the closest version.",
    ),
    (
        "Dejar de usar la versión parecida",
        "Stop using the closest version",
    ),
    (
        "Convertir de todos modos (sin verificar)",
        "Convert anyway (unverified)",
    ),
    (
        "Versiones de Automation",
        "Automation versions",
    ),
    (
        "El coche carga en Assetto Corsa",
        "The car loads in Assetto Corsa",
    ),
    (
        "Arranca y avanza con normalidad",
        "It starts and moves normally",
    ),
    (
        "Frena con normalidad",
        "It brakes normally",
    ),
    (
        "Cambia de marcha con normalidad",
        "It shifts normally",
    ),
    (
        "Los choques y bordillos se sienten normales",
        "Crashes and kerbs feel normal",
    ),
    (
        "El volante y las manos se mueven bien",
        "The wheel and hands move properly",
    ),
    (
        "Esta versión se aceptará para todos tus coches, sin marcarlos como «sin verificar». ¿Continuar?",
        "This version will be accepted for all your cars, without marking them as “unverified”. Continue?",
    ),
    (
        "Aceptar para todos los coches",
        "Accept for all cars",
    ),
    (
        "Versión aceptada.",
        "Version accepted.",
    ),
    (
        "1. Qué ha cambiado",
        "1. What changed",
    ),
    (
        "Versión que declara el coche:",
        "Version declared by the car:",
    ),
    (
        "se parece a",
        "looks like",
    ),
    (
        "programa nuevo, sin versión parecida (se ignora)",
        "new script with no similar version (ignored)",
    ),
    (
        "Ver las líneas que cambian",
        "Show the changed lines",
    ),
    (
        "2. Convertir con la versión parecida",
        "2. Convert with the similar version",
    ),
    (
        "Activado en este proyecto: el coche se marca como «sin verificar».",
        "Enabled in this project: the car is marked as “unverified”.",
    ),
    (
        "Mientras no lo actives, este coche no se puede exportar.",
        "Until you enable it, this car cannot be exported.",
    ),
    (
        "Guardado. Vuelve a ejecutar las etapas o la conversión guiada.",
        "Saved. Run the stages or the guided conversion again.",
    ),
    (
        "3. Probar en Assetto Corsa",
        "3. Test in Assetto Corsa",
    ),
    (
        "Ya hay una exportación hecha así. Condúcela y marca lo que funcione.",
        "There is already an export made this way. Drive it and tick what works.",
    ),
    (
        "Primero exporta el coche (conversión guiada o «Exportar») con la opción de arriba activada. Si faltan datos, no se podrá exportar.",
        "First export the car (guided conversion or “Export”) with the option above enabled. If data is missing, it cannot be exported.",
    ),
    (
        "4. Aceptar",
        "4. Accept",
    ),
    (
        "Solo se activa con las seis comprobaciones marcadas. Puedes retirarlo cuando quieras.",
        "Enabled only with all six checks ticked. You can undo it at any time.",
    ),
    (
        "Todos los programas de este coche se reconocen: no hay nada que aceptar.",
        "All scripts of this car are recognised: nothing to accept.",
    ),
    (
        "Ejecuta primero las etapas de este coche para poder analizarlo.",
        "Run this car's stages first so it can be analysed.",
    ),
    (
        "Versiones que has aceptado",
        "Versions you have accepted",
    ),
    (
        "¿Retirar esta aceptación? Los coches que la usan volverán a quedar sin verificar.",
        "Remove this acceptance? Cars that use it will be unverified again.",
    ),
    (
        "Aceptación retirada.",
        "Acceptance removed.",
    ),
    (
        "Retirar",
        "Remove",
    ),
    (
        "Ninguna todavía.",
        "None yet.",
    ),
    (
        "Guía para mantener el programa: knowledge_base/md/09_Mantenimiento_de_versiones.md",
        "Maintenance guide: knowledge_base/md/09_Mantenimiento_de_versiones.md",
    ),
    (
        "Abrir el asistente de versiones",
        "Open the version assistant",
    ),
]

# --- patrones de estado de la etapas y otros textos cortos que aparecen dentro de frases
SRC = Path(__file__).resolve().parents[1] / "src" / "app" / "static"


def main() -> int:
    table: dict[str, str] = {}
    for es, en in PAIRS:
        table.setdefault(" ".join(es.split()) if "\n" in es else es.strip(), en.strip())
    js = (
        "// Generado por tools/gen_i18n.py. Español = idioma de origen; aquí solo el inglés.\n"
        "window.B2A_EN = " + json.dumps(table, ensure_ascii=False, indent=0) + ";\n"
    )
    (SRC / "i18n_en.js").write_text(js, encoding="utf-8")
    print(len(table), "entradas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
