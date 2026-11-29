Guía de la aplicación de escritorio

Cómo convertir un coche pantalla por pantalla

La aplicación es un servidor local con interfaz web. Con python -m src.app desktop --window se abre en una ventana propia; sin --window, en el navegador. El artículo 02 explica cómo arrancarla.

# Importar un coche

1. En la pantalla de inicio (botón Inicio de la barra lateral), en «Convertir un coche», usa Elegir carpeta… / Elegir zip… (solo en la ventana nativa) o escribe la ruta y pulsa Intro.

1. El coche se analiza y el proyecto se crea y se abre solo. Desde Inicio no se convierte nada: la conversión se hace dentro del proyecto (Realizar conversión guiada o el Pipeline).

Solo se detiene para preguntar lo que no puede decidir:

| Caso | Qué hace |
|---|---|
| Varias configuraciones (.pc) | Pide elegir una antes de crear el proyecto. |
| La masa calculada no cuadra con la declarada | Pide elegir la masa; el proyecto se crea al decidir. |
| Coche que no viene de Automation, o que no se puede leer | Explica el motivo; no crea el proyecto. |

El proyecto toma el nombre del vehículo (con sufijo si ya existe; nunca sobrescribe) y un piloto de 70 kg, que se puede cambiar dentro del proyecto. El car_id, el destino y las opciones se eligen al exportar. Las medidas opcionales en BeamNG están en Diagnóstico (vista avanzada).

# Trabajar con proyectos (control fino)

Cuando quieres decidir valores dudosos o repetir una exportación, usa la barra lateral Proyectos (botón + Nuevo). Cada proyecto tiene pestañas:

| Pestaña | Para qué sirve |
|---|---|

| Resumen | Etapas con resultado, decisiones, bloqueos, avisos e intentos de exportación; último veredicto. |

| Diagnóstico | Vuelve a analizar el origen del proyecto. Aviso: se muestra «sin las decisiones del proyecto». |

| Asistente | Ejecutar etapas, Ejecutar con modelo 3D y el formulario Exportar (pide marcar «Confirmo: crear un intento de exportación nuevo»). |

| Atributos y decisiones | Editor donde se registran decisiones humanas (valor manual, elegir referencia, no hay correspondencia…). Exige unidades válidas y justificación. |

| Resultados | Tabla de intentos: veredicto, errores, avisos, si es distribuible y fecha. Abre la carpeta en el Explorador o la vista 3D. |

| Vista 3D | Vista esquemática del paquete y acceso al editor de cabina. |

## Editor de cabina

Desde «Vista 3D» → Editar cámaras y piloto se abre un editor con la geometría real del coche. Permite mover cuatro cosas: la cámara de ojos del conductor, la cámara del capó, la del parachoques y las caderas del piloto.

- Guardar crea una versión nueva (nunca se pierde la anterior). Restaurar este devuelve el ítem a su valor original solo en el borrador (hay que pulsar Guardar); Restaurar todo vuelve a los originales y guarda directamente.

- Los cambios se aplican en la próxima conversión o exportación; no modifican paquetes ya hechos.

- Se asocian a la huella del origen: sobreviven a reanálisis y reinicios.

- Assetto Corsa solo lee posiciones de cámara, no orientaciones.

# Panel «Entorno»

El botón Comprobar revisa (solo lectura) si hay instalación de Assetto Corsa, Steam y el catálogo. Úsalo antes de la primera conversión.

# Mensajes de error frecuentes

| Mensaje (resumido) | Causa y solución |
|---|---|

| ya existe <destino>/<car_id> | Cambia el car_id o el destino; la aplicación no pisa carpetas. |

| masa del piloto fuera de rango | Usa un valor entre 0 y 150 kg. |

| hay varios vehículos en …: elija uno | Apunta a la carpeta concreta vehicles/<id>/. |

| no declara Automation como origen | El coche está fuera del alcance del conversor. |

![03_Guia_de_la_aplicacion_image1.png](img/03_Guia_de_la_aplicacion_image1.png)
