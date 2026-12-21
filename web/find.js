'use strict'

// Only the active workspace and text already in this browser. No server requests to search.
window.QuickFind=(()=>{
  const fold=value=>value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
  const actions=[
    ['task','list-plus','Crear una tarea','nueva pendiente añadir lista'],
    ['note','lightbulb','Guardar una idea','anotar recordar nueva nota crear memoria'],
    ['reminder','bell','Programar un recordatorio','alarma aviso crear alerta recordar'],
    ['intro','sparkles','Primeros pasos','inicio bienvenida empezar personalizar'],
    ['island','headphones','Isla dinámica','reproductor youtube cancion musica escuchar controles'],
    ['ai','bot','Configurar la IA','activar inteligencia artificial ollama modelo descargar']
  ]
  const places=[
    ['chat','messages-square','Conversación','volver inicio hablar escribir chat'],
    ['tasks','list-checks','Tareas','mis pendientes hoy calendario kanban proyectos temporizadores'],
    ['memory','brain','Memoria','mis recuerdos notas ideas mapa obsidian'],
    ['team','users-round','Agentes','equipo especialistas'],
    ['repositories','git-branch','Repositorios','github proyectos probar'],
    ['settings','settings','Ajustes','preferencias opciones configuración voz tema oscuro privacidad'],
    ['settings','folder-open','Memoria, Obsidian y archivos','carpeta bóveda directorio diario trabajo','locations'],
    ['settings','mic','Dictado y vídeo','micrófono instalar reconocimiento vosk ffmpeg','dictation'],
    ['settings','cpu','Modelos de IA y descargas','proveedor api importar descargar modelo','tech'],
    ['help','circle-help','Qué puedo hacer','ayuda guía comandos ejemplos preguntas']
  ]
  function reveal(el){
    if(!el)return
    el.scrollIntoView({block:'center'})
    el.classList.add('find-match')
    setTimeout(()=>el.classList.remove('find-match'),2600)
  }
  async function conversation(chat,index){
    if(!chat||!chats.includes(chat))return
    if(busy)return toast('Espera a que termine la respuesta para cambiar de conversación.')
    if(voiceMode||processing)endVoiceMode()
    if(active!==chat){
      if((input.value||attachment)&&!await ask('¿Cambiar de conversación?',
        'Al cambiar, perderás el borrador y la imagen que tengas sin enviar.','Cambiar'))return
      if(busy||!chats.includes(chat))return
      active=chat
      removeImage()
      input.value=''
    }
    navigate('chat')
    if(index!==undefined)reveal(document.querySelectorAll('#messages .msg')[index])
  }
  function saved(type,id,vault){
    const item=data[type].find(row=>row.id===id)
    if(!item||data.config.vault!==vault)return toast('El contenido cambió. Vuelve a buscar.')
    if(type==='tasks'){
      navigate('tasks')
      openTaskDetails(item)
    }else{
      navigate('memory')
      const button=Array.from(document.querySelectorAll('[data-forget]')).find(b=>b.dataset.forget===id)
      reveal(button?.closest('.item'))
    }
  }
  function results(query){
    const words=fold(query).split(/\s+/).filter(Boolean)
    const matches=value=>{
      const text=fold(value)
      return words.every(w=>text.includes(w))
    }
    const groups=[]
    function collect(label,items,make,limit=query?5:2){
      const rows=[]
      for(const item of items){
        const row=make(item)
        if(row)rows.push(row)
        if(rows.length>=limit)break
      }
      if(rows.length)groups.push({label,rows})
    }
    collect('Acciones rápidas',actions,([key,symbol,title,hints])=>
      matches(title+' '+hints)&&{title,symbol,go:()=>key==='island'?Island.open():Start.open(key)},query?5:3)
    if(query)collect('Ir a',places,([key,symbol,title,hints,section])=>
      matches(title+' '+hints)&&{title,symbol,go:()=>section?openSettingsGroup(section):navigate(key)},places.length)
    collect('Conversaciones',chats,chat=>{
      const index=query?chat.findIndex(m=>matches(m.content)):0
      if(index<0||!chat.length)return
      let title=chat[index].content
      const at=words.length?fold(title).indexOf(words[0]):0
      if(at>32)title='…'+title.slice(at-24)
      return {title:title.slice(0,165),detail:index?chat[0].content.slice(0,90):'',symbol:'messages-square',
        go:()=>conversation(chat,index)}
    })
    const vault=data.config.vault
    collect('Tareas',data.tasks,t=>{
      if(!query&&!TaskUI.pending(t))return
      const detail=[t.archived?'Archivada':t.status,t.project,t.due,t.time].filter(Boolean).join(' · ')
      if(query&&!matches([t.text,t.description,detail,...t.tags,...t.subtasks.map(s=>s.text)].join(' ')))return
      return {title:t.text,detail,symbol:t.done?'circle-check':'check-square',go:()=>saved('tasks',t.id,vault)}
    })
    collect('Recuerdos',data.notes,n=>(!query||matches(n.text))&&
      {title:n.text,symbol:'sticky-note',go:()=>saved('notes',n.id,vault)})
    if(query)collect('Ejemplos',Guide.entries(),row=>matches(row.index)&&
      {title:row.label,detail:row.phrase,symbol:row.symbol,go:()=>Guide.show(row.label)},3)
    return groups
  }
  function open(){
    if(!data||!system||document.querySelector('dialog[open]'))return
    if(voiceMode||processing)endVoiceMode()
    const box=document.createElement('dialog')
    box.id='find-box'
    box.setAttribute('aria-label','Buscar en Kowalski')
    box.innerHTML='<div class="find-field">'+icon('search')+
      '<input type="text" role="combobox" aria-label="Buscar en Kowalski" aria-controls="find-list" aria-expanded="true" '+
      'aria-autocomplete="list" placeholder="Buscar en Kowalski" autocomplete="off" maxlength="200" autofocus>'+
      '<button aria-label="Cerrar búsqueda">'+icon('x')+'</button></div>'+
      '<div id="find-list" role="listbox" aria-label="Resultados"></div>'+
      '<div class="find-hint"><span role="status"></span><span>↑ ↓ Elegir &nbsp; ↵ Abrir &nbsp; Esc Cerrar</span></div>'
    const field=box.querySelector('input'),list=box.querySelector('#find-list')
    let selected=-1,options=[]
    function select(index,scroll=true){
      if(!options.length)return
      options[selected]?.el.setAttribute('aria-selected','false')
      selected=(index+options.length)%options.length
      const {el}=options[selected]
      el.setAttribute('aria-selected','true')
      field.setAttribute('aria-activedescendant',el.id)
      if(scroll)el.scrollIntoView({block:'nearest'})
    }
    function choose(index){
      if(!options[index]||!box.open)return
      box.close()
      if(narrow.matches)menu(false)
      options[index].go()
    }
    function render(){
      const query=field.value.trim()
      list.replaceChildren()
      selected=-1
      options=[]
      field.removeAttribute('aria-activedescendant')
      for(const {label,rows} of results(query)){
        const group=document.createElement('div')
        group.setAttribute('role','group')
        group.setAttribute('aria-label',label)
        const heading=document.createElement('h3')
        heading.textContent=label
        group.append(heading)
        for(const {title,detail,symbol,go} of rows){
          const index=options.length
          const el=document.createElement('div')
          el.id='find-item-'+index
          el.setAttribute('role','option')
          el.setAttribute('aria-selected','false')
          el.innerHTML='<i>'+icon(symbol)+'</i><div><span></span></div>'+icon('arrow-up-right')
          el.querySelector('span').textContent=title
          if(detail){
            const small=document.createElement('small')
            small.textContent=detail
            el.querySelector('div').append(small)
          }
          el.onclick=()=>choose(index)
          el.onpointermove=e=>{if(e.pointerType==='mouse'&&index!==selected)select(index,false)}
          options.push({el,go})
          group.append(el)
        }
        list.append(group)
      }
      if(!options.length){
        list.innerHTML='<div class="find-empty">'+icon('search')+'<b>Sin coincidencias</b>'+
          '<span>Prueba con otra palabra o con una parte del nombre.</span></div>'
      }
      list.scrollTop=0
      select(0,false)
      box.querySelector('[role=status]').textContent=query?(options.length===1?'1 resultado':options.length+' resultados'):'Solo en este dispositivo'
    }
    field.oninput=render
    field.onkeydown=e=>{
      if(e.isComposing)return
      if(e.key==='ArrowDown'||e.key==='ArrowUp'){
        e.preventDefault()
        select(selected+(e.key==='ArrowDown'?1:-1))
      }
      if(e.key==='Enter'){e.preventDefault();choose(selected)}
    }
    box.querySelector('button').onclick=()=>box.close()
    box.onclose=()=>box.remove()
    document.body.append(box)
    render()
    box.showModal()
  }
  document.addEventListener('DOMContentLoaded',()=>{
    const button=$('#quick-find')
    if(button){
      button.setAttribute('aria-keyshortcuts','Control+K Meta+K')
      button.onclick=open
    }
    document.addEventListener('keydown',e=>{
      if(!(e.metaKey||e.ctrlKey)||e.altKey||e.shiftKey||e.key.toLowerCase()!=='k'||e.isComposing)return
      e.preventDefault()
      if(!e.repeat)open()
    })
  })
  return {open,conversation}
})()
