'use strict'

window.Guide=(()=>{
  const topics={
    day:['Mi día','calendar-check','lilac','tasks','Ver mis tareas'],
    notes:['Memoria','lightbulb','peach','memory','Ver recuerdos'],
    apps:['Apps y web','globe','blue'],
    files:['Archivos','folder-open','mint','settings','Configurar carpeta'],
    repos:['Proyectos','git-branch','blue','repositories','Ver repositorios'],
    ai:['Con IA','sparkles','lilac','team','Conocer al equipo']
  }
  const fold=value=>value.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
  function entries(){
    const daily=examples.Productividad, todo=examples.Tareas, apps=examples['Aplicaciones y web']
    const files=examples['Archivos y vídeo'], repos=examples.Repositorios, ai=examples['Consultas al modelo']
    const rows=[]
    function add(topic,label,phrase,keywords='',tip='',symbol=topics[topic][1],color=topics[topic][2]){
      const permission=topic==='apps'||topic==='files'
      const note=topic==='ai'?'Necesita IA':permission?'Sin IA · Tú confirmas':'Sin IA'
      const index=fold([topics[topic][0],label,phrase,keywords,tip,note,permission?'confirmacion permiso':''].join(' '))
      const row={id:rows.length,topic,label,phrase,note,tip,index,symbol,color}
      rows.push(row)
      return row
    }
    // Los primeros seis son ejemplos de inicio que funcionan incluso sin un modelo.
    add('day','Crear una tarea','Anota como tarea llamar a mamá mañana','tareas agenda pendientes telefono','','list-plus')
    add('notes','Guardar una idea','Recuerda que quiero visitar Cartagena','notas recordar apuntar recuerdos obsidian')
    add('apps','Escuchar música','Mark, coloca YouTube, reproduce Vicente Fernández El Rey, la canción','canciones audio videos reproducir poner escuchar musica isla dinamica','Elige «Reproducir en la isla» para mover los controles sobre otras aplicaciones.','play','rose')
    add('day','Poner un recordatorio','Recuérdame en diez minutos tomar agua','recordatorios alarmas avisos temporizador','Mantén la ventana abierta.','bell','blue')
    add('day','Calcular un porcentaje',daily[3],'cuentas calculadora matematicas descuentos','','chart-no-axes-combined','mint')
    add('apps','Buscar una receta',apps[3],'internet cocinar comida','','search')
    add('day','Programar una llamada','Recuérdame mañana a las nueve llamar al dentista','recordatorios cita avisos alarma','Mantén la ventana abierta para recibir el aviso.','bell','blue')
    add('day','Ver mis tareas',daily[1],'tareas agenda lista')
    add('day','Planear el día',todo[1],'agenda pendientes')
    add('day','Consultar la semana',todo[2],'agenda pendientes')
    add('day','Trabajar con pausas',daily[2],'pomodoro tiempo recordatorios concentracion','Mantén la ventana abierta.')
    add('day','Consultar mis avisos','Mis recordatorios','alarma temporizadores')
    add('day','Fijar una entrega',todo[0],'fecha tareas agenda etiquetas')
    const taskTip='Usa el título exacto de una tarea guardada.'
    add('day','Empezar una tarea',todo[3],'tareas progreso',taskTip)
    add('day','Recibir un aviso de tarea',todo[4].replace(' hoy ',' mañana '),'alarma recordatorios tareas',taskTip)
    add('day','Marcar como completada',todo[5],'tareas terminar',taskTip)
    add('day','Archivar una tarea',todo[6],'tareas ocultar',taskTip)
    add('notes','Guardar un dato',daily[0],'notas recuerdo preferencias obsidian')
    add('notes','Ver mis recuerdos','¿Qué recuerdas de mí?','notas leer consultar obsidian')
    add('notes','Encontrar una idea','Busca en mis notas Cartagena','recuerdos obsidian')
    add('notes','Enseñar una preferencia',daily[4].replace('Vega',()=>system.agent_name),'personalizar agente equipo')
    add('apps','Escuchar un pódcast','Pon un pódcast de tecnología en YouTube','podcasts episodios escuchar audio','','headphones')
    add('apps','Buscar videos',apps[2],'youtube musica resultados')
    add('apps','Ver un video desde un momento',apps[1],'youtube reproducir enlace','Cambia el enlace por el de tu video.')
    add('apps','Buscar un lugar','Busca parques en Google Maps','mapas direcciones ruta')
    add('apps','Abrir WhatsApp Web','Abre WhatsApp Web','mensajes enviar chat','Tú escribes y envías los mensajes.')
    add('apps','Consultar el correo','Abre Gmail','email mensajes','Tú lees y envías los correos.')
    add('apps','Ir a mi calendario','Abre Google Calendar','agenda fechas')
    add('apps','Escuchar Spotify','Abre Spotify','musica canciones')
    add('apps','Abrir mi biblioteca de juegos',apps[4],'jugar','Requiere Steam instalado.')
    add('apps','Abrir el editor de código',apps[5],'programar','Requiere VS Code instalado.')
    add('apps','Mover el puntero',apps[7],'raton mouse pantalla')
    add('files','Abrir mi carpeta',apps[6],'documentos trabajo')
    add('files','Ver mis archivos',files[0],'listar carpeta documentos')
    add('files','Crear un documento',files[1],'guardar texto')
    const fileTip='Usa el nombre de un archivo de tu carpeta.'
    add('files','Añadir una frase',files[2],'escribir editar texto',fileTip)
    add('files','Leer un documento',files[3],'texto',fileTip)
    add('files','Comprobar una descarga',files[4],'seguridad integridad',fileTip)
    const videoTip=system.ffmpeg?fileTip:'Necesitas instalar FFmpeg para editar videos.'
    add('files','Hacer un video con una foto',files[5],'pelicula imagen editar',videoTip)
    add('files','Recortar un clip',files[6],'video pelicula editar',videoTip)
    add('repos','Probar un proyecto de GitHub',repos[0],'codigo aplicaciones descargar repositorios','Descarga una copia para revisarla antes de instalar.')
    add('repos','Abrir mi biblioteca',repos[1],'github codigo agentes equipo')
    add('ai','Redactar un mensaje','Ayúdame a escribir un mensaje para agradecer una invitación','correo texto respuesta','Revisa el texto y envíalo tú.')
    add('ai','Resumir un texto','Resume en tres puntos el siguiente texto','leer estudiar resumen','Añade el texto que quieras resumir.')
    add('ai','Entender una captura','Explícame lo que ves en esta pantalla y cómo seguir','vision imagen ayuda analizar','Adjunta la imagen con el botón +. Necesitas un modelo con visión.','monitor-up','blue').useImage=true
    add('ai','Pedir varias opiniones',ai[0],'agentes negocio estrategia')
    add('ai','Proteger mis documentos',ai[1].replace(/^@\S+ /,''),'seguridad archivos copias')
    add('ai','Revisar mi plan',ai[2].replace(/^@\S+ /,''),'mejorar ideas','Describe tu plan en el mensaje.')
    return rows
  }

  function render(section){
    const rows=entries()
    const root=document.createElement('div')
    root.className='guide'
    root.innerHTML='<h2>¿Qué puedo hacer?</h2><p>Elige un ejemplo para llevarlo al chat. Puedes editarlo antes de enviarlo.</p>'+
      '<div class="guide-search">'+icon('search')+
      '<input type="search" aria-label="Buscar ejemplos" placeholder="Busca música o tareas…" maxlength="120" autocomplete="off">'+
      '<button hidden aria-label="Borrar búsqueda" data-clear>'+icon('x')+'</button></div>'+
      '<div class="guide-topics" role="group" aria-label="Filtrar por tema">'+
      '<button data-topic="" aria-pressed="true">Todo</button>'+
      Object.entries(topics).map(([key,[name]])=>'<button data-topic="'+key+'" aria-pressed="false">'+name+'</button>').join('')+
      '</div><div class="guide-bar"><h3 aria-live="polite" aria-atomic="true"></h3><div></div></div>'+
      '<div class="guide-info" hidden></div><div class="guide-list"></div>'
    section.replaceChildren(root)
    const find=s=>root.querySelector(s)
    const search=find('input'), list=find('.guide-list'), info=find('.guide-info')
    let topic='', all=false

    function update(){
      const tokens=fold(search.value).match(/[a-z0-9]+/g)||[]
      const words=tokens.filter(word=>!['como','puedo','quiero','un','una','el','la','los','las','de','del','a','para','por','mi','mis'].includes(word))
      const matches=rows.filter(row=>(!topic||topic===row.topic)&&words.every(word=>row.index.includes(word)))
      const home=!topic&&!words.length&&!all
      const visible=home?matches.slice(0,6):matches
      const target=topics[topic]
      find('[data-clear]').hidden=!search.value
      for(const button of root.querySelectorAll('[data-topic]'))button.setAttribute('aria-pressed',button.dataset.topic===topic)
      find('h3').textContent=home?'Para empezar':visible.length===1?'1 ejemplo':visible.length+' ejemplos'
      const section=topic==='files'?' data-section="locations"':''
      find('.guide-bar div').innerHTML=target?.[3]?'<button data-view="'+target[3]+'"'+section+'>'+target[4]+icon('arrow-right')+'</button>':
        (!topic&&!words.length?'<button data-toggle>'+(home?'Ver los '+rows.length+' ejemplos':'Ver destacados')+icon('arrow-right')+'</button>':'')
      info.hidden=!(visible.length&&visible.every(row=>row.topic==='ai')&&['basic','unavailable'].includes(system.mode))
      if(!info.hidden)info.innerHTML=icon('sparkles')+'<span>Para estas ideas necesitas activar la IA.</span><button data-launch="ai">Activar IA '+icon('arrow-right')+'</button>'
      list.innerHTML=visible.map(row=>{
        return '<button class="guide-example" data-draft="'+row.id+'">'+
          '<span class="guide-title"><i class="'+row.color+'">'+icon(row.symbol)+'</i>'+esc(row.label)+'</span>'+
          '<span class="guide-phrase">«'+esc(row.phrase)+'»</span>'+
          (row.tip?'<small>'+esc(row.tip)+'</small>':'')+
          '<span class="guide-action"><small>'+row.note+'</small><span>Usar ejemplo '+icon('arrow-up-right')+'</span></span></button>'
      }).join('')
      if(!visible.length)list.innerHTML='<div class="guide-empty">'+icon('search')+
        '<b>No encontré ejemplos'+(topic?' en este tema':'')+'.</b>'+
        '<span>Prueba con una palabra como «tarea» o «música».</span>'+
        '<button class="secondary" data-reset>Ver todos los ejemplos</button></div>'
    }

    search.oninput=update
    root.onclick=async event=>{
      const button=event.target.closest('button')
      if(!button)return
      const d=button.dataset
      if('topic'in d){
        topic=d.topic
        all=true
        update()
      }else if('clear'in d||'reset'in d){
        search.value=''
        if('reset'in d){topic='';all=true}
        update()
        search.focus()
      }else if('toggle'in d){
        all=!all
        update()
        find('[data-toggle]').focus()
      }else if('draft'in d){
        const {phrase,useImage}=rows[Number(d.draft)]
        const clearImage=attachment&&!useImage
        const replace=clearImage?'Se quitarán la imagen y el texto sin enviar.':'Se sustituirá el texto sin enviar.'
        if((clearImage||input.value.trim()&&input.value!==phrase)&&
           !await ask('¿Reemplazar el borrador?',replace+' Podrás editar el ejemplo antes de enviarlo.','Usar ejemplo'))return
        if(clearImage)removeImage()
        draft(phrase)
      }
    }
    update()
  }
  function show(query=''){
    navigate('help')
    const field=$('.guide-search input')
    if(!field)return
    field.value=query.slice(0,field.maxLength)
    field.dispatchEvent(new Event('input'))
    field.focus()
  }
  return {render,show,entries}
})()
