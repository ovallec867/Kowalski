# Tu segundo cerebro

Elige una carpeta privada como bóveda de Mark. Si ya usas Obsidian, elige la misma carpeta que contiene tus notas. También puedes empezar con una carpeta vacía y abrirla después como bóveda en Obsidian. La memoria funciona sin instalar Obsidian ni contratar sincronización.

## Mapa de memoria

En **Ajustes → Memoria, Obsidian y archivos**, elige la carpeta raíz de la bóveda. En **Memoria → Ver mapa**, cada punto representa un archivo Markdown. Los puntos morados conectan con más de una nota. El mapa usa los enlaces escritos en las notas y respeta las que siguen sueltas.

1. Crea `Viaje.md` y `Presupuesto.md` en Obsidian. En la primera, escribe `[[Presupuesto]]`.
2. Dile a Mark «Recuerda reservar el hotel para el [[Viaje]]». En el mapa verás las conexiones entre Recuerdos, Viaje y Presupuesto.
3. Busca una nota por nombre o carpeta. Pulsa un punto para ver a qué notas enlaza y cuáles lo mencionan. Puedes saltar entre ellas o elegir **Abrir en Obsidian** si la aplicación tiene registrada esa bóveda.
4. Arrastra el mapa y usa la rueda o los botones de zoom. La diana recupera la vista completa. Pulsa **Actualizar mapa** después de editar la bóveda.

Mark lee localmente los archivos `.md` al abrir o actualizar el mapa. El navegador recibe las rutas relativas y las conexiones. El mapa deja intactas las notas y mantiene su contenido fuera del contexto del modelo. El lector reconoce enlaces como `[[Carpeta/Nota#Título|alias]]` y `[nombre](../Otra%20nota.md)`. Omite referencias sin destino, nombres ambiguos sin ruta, archivos ocultos, enlaces del sistema y algunos nombres sensibles como `secrets` y `contraseñas`. Los recuerdos de Mark comparten un único nodo, `Kowalski/Recuerdos.md`.

Para mantener ágil la lectura, cada consulta tiene límites de 1500 notas, 6000 enlaces, 1 MiB por archivo y 24 MiB en total. El panel avisa si la lectura queda incompleta o se omiten entradas por tamaño o errores de acceso.

## Prueba en español

| Dile a Mark | Resultado |
| --- | --- |
| Recuerda que trabajo en Bogotá | Guarda un recuerdo con un identificador corto. |
| ¿Qué recuerdas? | Muestra los recuerdos activos más recientes. |
| Busca en mis notas bogota | Encuentra «Bogotá» aunque falten tildes. |
| Enseña a @Ada a usar pruebas | Guarda una preferencia para Ada. |
| Añade una tarea: llamar al dentista | Añade una casilla pendiente. |
| Completa la tarea llamar al dentista | Marca la casilla del título exacto. |
| Mis tareas | Muestra pendientes y completadas. |
| Tareas pendientes | Muestra solo las pendientes. |
| Reabre la tarea llamar al dentista | Desmarca la casilla. |
| Olvida trabajo en Bogotá | Archiva ese recuerdo. |

También puedes usar el identificador de ocho caracteres en lugar del título. Es útil cuando varias tareas se llaman igual. Cada entrada admite hasta 2000 caracteres en una sola línea. Las listas del chat muestran hasta 30 resultados. Las [tareas](TASKS.md) admiten recordatorios y repeticiones.

## Cómo editar la memoria

- En `Kowalski/Recuerdos.md` puedes ajustar las notas y las preferencias para @Mark, @Ada, @Vega, @Luna, @Iris, @Bruno y tus agentes personalizados. Por ejemplo, escribe «Enséñale a Vega que calcule en pesos colombianos». Estas preferencias sirven de contexto cuando Mark consulta al modelo. Los pesos del modelo permanecen intactos.
- En `Kowalski/Tareas.md` puedes marcar casillas directamente desde Obsidian. Conserva la primera línea y los identificadores como `^km-a1b2c3d4`. Mantén el comentario de metadatos junto a cada tarea. Mark vuelve a leer los cambios guardados mientras está abierto.
- Si activas el diario, el historial se guarda como texto en `Kowalski/Diario/AAAA-MM-DD.md`. El diario queda fuera de la búsqueda de recuerdos y del contexto que genera este módulo.
- «Olvida» deja el texto marcado con `#archivado` para poder recuperarlo. Puedes quitar el prefijo `> #archivado ` en tu editor. Para borrar información de forma permanente, elimina la línea archivada y revisa también el historial de conversación, el diario y cualquier copia sincronizada.

La búsqueda desde el chat se limita a los registros de Mark. El contexto para el modelo prioriza hasta ocho preferencias recientes y seis recuerdos o tareas pendientes según las palabras de tu pregunta y su antigüedad. Usa extractos de hasta 350 caracteres por entrada y 3200 en total. Evita almacenar contraseñas o datos sensibles. Los archivos Markdown son texto sin cifrar y cualquier sincronización de tu carpeta puede copiarlos a otro dispositivo.

Usa una carpeta real, sin enlaces simbólicos. Mark se detiene si encuentra otro archivo con el mismo nombre sin su cabecera. Cada archivo admite hasta 8 MiB. Si se llena, mueve notas antiguas a un documento aparte. Evita editar el mismo archivo a la vez desde diferentes programas.
