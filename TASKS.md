# Tareas de Mark en Obsidian

Abre tu bóveda en Obsidian y busca `Kowalski/Tareas.md`. Mark guarda ahí las tareas, incluso las archivadas. Puedes trabajar con el mismo archivo desde cualquier editor Markdown. El sistema funciona sin complementos, conexión a Internet ni una cuenta de Obsidian.

## Organiza el día

En **Primeros pasos** o **Ajustes → Mi espacio**, elige **Lo esencial**. [La lista diaria](docs/hoy.png) agrupa los pendientes en Hoy, Atrasadas, Próximas y Sin fecha límite. Marca la casilla para completar una tarea o toca su título para ver los detalles. **Vista completa** abre los proyectos, filtros, calendario y demás vistas con las mismas tareas.

Si completas una tarea sin repetición por error, tienes diez segundos para pulsar **Deshacer** y volver al estado anterior. Después puedes abrir **Completadas** y desmarcar la casilla para devolverla a Pendiente. Si reabres una tarea repetitiva, se conserva la siguiente fecha ya creada.

Desde el inicio, pulsa **Recordatorio** para escribir o dictar el motivo, elegir día y hora y revisar el aviso antes de guardarlo. Se crea una tarea que vence a esa hora. Mantén Mark abierto para recibir el aviso.

## Vistas, métricas y avisos

- **Todas las tareas** reúne todas salvo las archivadas. **Bandeja de entrada** recoge pendientes sin proyecto. Para crear un proyecto, asigna un nombre en el editor de una tarea. Puedes reutilizar un nombre existente.
- Los estados Pendiente, En progreso y En espera suman en **Pendientes**. Las canceladas cuentan en el total y quedan fuera de pendientes, productividad y progreso. El indicador de productividad divide completadas entre tareas no canceladas ni archivadas. Si el denominador es cero, aparece 0 %.
- **Hoy**, **Próximas** y **Esta semana** filtran las pendientes por fecha de vencimiento o, si falta, por fecha de inicio. **Atrasadas** requiere un vencimiento, con el final del día como hora predeterminada. **Progreso semanal** compara las completadas con todas las previstas de lunes a domingo, incluidas las ya terminadas. Las cifras superiores describen la bóveda entera aunque filtres la lista.
- El **calendario** usa las mismas fechas y conserva aparte las tareas sin fecha. Pulsa un día para crear una tarea con ese vencimiento. Para cambiar el estado en **Kanban**, arrastra una tarjeta o usa su selector con teclado o pantalla táctil.
- La **hora de vencimiento** y el **recordatorio** son independientes. Elige una fecha y hora de recordatorio para recibir un aviso dentro de Mark. Puedes activar avisos del sistema en el panel si el navegador y el sistema lo permiten. Mantén la página abierta. Si el dispositivo estaba suspendido, el aviso puede llegar al volver. La interfaz interpreta las horas según el navegador y los comandos relativos como «mañana» usan la fecha del equipo que ejecuta Mark.

## Comandos del chat

Prueba un mensaje a la vez. Puedes reemplazar el título por el ID de ocho caracteres si hay coincidencias.

| Mensaje | Resultado |
| --- | --- |
| `Tarea: reservar sala para mañana a las 09:30 en proyecto "Recital" prioridad alta #teatro` | Crea una tarea con esos campos. |
| `Recuérdame mañana a las nueve por la noche llamar al taller` | Crea una tarea con aviso para las 21:00. |
| `Mis recordatorios` | Reúne los avisos futuros de las tareas y los temporizadores activos. |
| `¿Qué tengo para hoy?` o `Tareas de hoy` o `Tareas atrasadas` | Consulta las fechas y estados actuales. |
| `Inicia tarea reservar sala` o `Pausa tarea reservar sala` | Cambia entre En progreso y En espera. |
| `Recuérdame la tarea reservar sala mañana a las 08:00` | Programa el aviso. |
| `Mueve tarea reservar sala para 2028-06-24 a las 10:00` | Cambia la fecha límite y su hora. |
| `Completa tarea reservar sala` o `Reabre tarea reservar sala` | Cambia su casilla Markdown. |
| `Archiva tarea reservar sala` o `Restaura tarea reservar sala` | Cambia de vista sin perder la tarea. |
| `Elimina tarea reservar sala` | Solicita confirmación y comprueba la versión antes de borrar. |

## Prueba de ida y vuelta

1. Crea una tarea en Mark, ponle un proyecto y elige una fecha límite.
2. Abre `Kowalski/Tareas.md` en Obsidian. Cambia el título de la tarea, marca la casilla y guarda.
3. Vuelve a consultar las tareas de Mark. Verás el nuevo título y el estado «Completada».
4. Reabre la tarea en Mark y comprueba en Obsidian que la casilla se desmarcó. Se conservan el proyecto, las fechas y el identificador.

## Formato del archivo

Esta tarea de ejemplo tiene una casilla Markdown, un identificador de bloque de Obsidian y un comentario con sus detalles.

```markdown
- [ ] Llamar al teatro ^km-73ce109a
<!-- km-meta {"id":"73ce109a","project":"Recital","priority":"Alta","due":"2027-01-22"} -->
```

- Puedes cambiar el título y marcar `[x]` o `[X]` directamente. Al desmarcar una tarea completada, vuelve a «Pendiente». La casilla visible prevalece sobre el estado de finalización guardado en el comentario.
- Conserva la primera línea del archivo, el sufijo `^km-xxxxxxxx` y el comentario inmediatamente debajo de la tarea. Al ordenar manualmente, mueve ambas líneas juntas. Para copiar una tarea, usa «Duplicar» en Mark. Así se genera un identificador propio, con la tarea y sus subtareas pendientes.
- Las tareas antiguas con identificador funcionan aunque carezcan de comentario. Se muestran con prioridad media, sin repetición y con sus fechas desconocidas vacías. El comentario aparece al editar esos registros en Mark. Las casillas personales sin identificador quedan fuera de la lista.
- Edita los campos adicionales desde Mark para evitar errores de sintaxis. Los comentarios usan JSON en una sola línea. Las fechas siguen el formato `AAAA-MM-DD`, las horas `HH:MM` y los recordatorios `AAAA-MM-DDTHH:MM` en hora local. Los textos de descripción con varias líneas quedan guardados como cadenas JSON.
- Archivar conserva la tarea. Restaurar quita la marca de archivo. Eliminar requiere confirmación y quita del documento la casilla y el comentario correspondientes. Las demás líneas se conservan.

## Repeticiones

Al completar una tarea diaria, semanal o mensual se crea una sola tarea siguiente, con sus subtareas pendientes. Esto también funciona cuando marcas la casilla en Obsidian y Mark vuelve a consultar la lista. La referencia `next` del comentario identifica la siguiente tarea. Consérvala para que volver a abrir y completar la misma tarea no cree otra copia. Cada aparición es independiente. Los cambios en una aparición anterior no modifican las siguientes que ya existen.

La repetición cuenta desde el vencimiento original. Si falta, usa la fecha de inicio, la del recordatorio o, por último, la de finalización. La nueva aparición conserva los intervalos entre inicio, vencimiento y recordatorio. En una repetición mensual del 31 de enero, la tarea de febrero se ajusta al último día del mes. La de marzo vuelve al 31. Mark crea una sola aparición por finalización, aunque haya varios periodos vencidos.

## Cambios simultáneos y recuperación

Mark comprueba el archivo cada cinco segundos con la página abierta y cuando recuperas la pestaña. Vuelve a leer el archivo en cada operación. Al guardar comprueba la versión de la tarea y vuelve a comparar el documento antes de reemplazarlo. Si el registro cambió, conserva tu borrador aparte, vuelve a cargar la lista y revisa las diferencias antes de guardar. Evita guardar al mismo tiempo desde dos programas. La comparación y el reemplazo del archivo son operaciones separadas del sistema.

Si hay identificadores duplicados o un comentario dañado o separado de su tarea, Mark detiene la escritura. Haz una copia del archivo y revisa la línea indicada. Restaura cada comentario bajo su casilla y comprueba que coincidan ambos identificadores. Si duplicaste una tarea en el editor, guarda el texto de la copia aparte y usa «Duplicar» desde Mark para recrearla con otro identificador.

Los datos se guardan sin cifrar. Guarda copias de seguridad de tu bóveda. La sincronización entre dispositivos depende del sistema que uses para compartir esa carpeta. El límite de tamaño de cada archivo de memoria es de 8 MiB.

## Verificación para desarrollo

Desde la raíz de Kowalski, ejecuta `python3 -m unittest -v test_tasks test_memory`. Las pruebas crean bóvedas temporales, simulan ediciones externas y conflictos de escritura y verifican las repeticiones, las casillas y la persistencia tras abrir de nuevo la memoria.
