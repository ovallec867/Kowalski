'use strict'

// Las preferencias de inicio viven en este navegador, fuera del contexto de los modelos.
const Start=(()=>{
  const keyName='kowalski-welcome'
  const dayKey=date=>[date.getFullYear(),date.getMonth()+1,date.getDate()].map(n=>String(n).padStart(2,'0')).join('-')
  const tomorrow=()=>{const d=new Date();d.setDate(d.getDate()+1);return dayKey(d)}
  const modes={basic:'Modo básico',local:'IA local',external:'IA externa',unavailable:'Revisar IA'}
  const available=()=>['local','external'].includes(system.mode)
  let identity={},panel,screen='',nextId='',lastMinute=-1
  try{
    const stored=JSON.parse(localStorage.getItem(keyName))
    if(stored&&typeof stored.name==='string')identity={name:stored.name.slice(0,36),simple:!!stored.simple,saved:true}
  }catch{}
  function navigation(expanded=false){
    const simple=Boolean(identity.simple)
    $('#more-nav').hidden=!simple
    $('#more-nav').setAttribute('aria-expanded',String(expanded))
    for(const name of ['team','repositories']){
      const el=$('aside [data-view='+name+']')
      el.hidden=simple&&!expanded
    }
  }
  function init(){
    navigation()
    $('#more-nav').onclick=()=>navigation($('#more-nav').getAttribute('aria-expanded')!=='true')
    if(/Mac|iPhone|iPad/.test(navigator.platform))$('#quick-find kbd').textContent='⌘ K'
    $('#today-preview').onclick=()=>showTask(nextId)
    setInterval(()=>{if(data&&system&&lastMinute!==Math.floor(Date.now()/60000))home()},30000)
    $('#voice').setAttribute('aria-label','Modo voz')
  }
  function home(){
    if(!data||!system)return
    const now=new Date()
    lastMinute=Math.floor(now.getTime()/60000)
    const today=dayKey(now)
    const heading=$('.hero h1')
    heading.replaceChildren(document.createTextNode(identity.name?
      (now.getHours()<12?'Buenos días, ':now.getHours()<19?'Buenas tardes, ':'Buenas noches, '):'Hola, soy '))
    const name=document.createElement('em')
    name.textContent=identity.name||system.agent_name
    heading.append(name)
    $('#prompt').textContent='Pulsa la esfera para hablar o escribe abajo.'
    $('#orb').title='Hablar con '+system.agent_name
    $('#orb').setAttribute('aria-label',$('#orb').title)
    $('#intro-link').hidden=identity.saved
    const next=data.tasks.filter(t=>TaskUI.pending(t)&&(t.due||t.start)===today)
      .sort((a,b)=>(a.time||'24:00').localeCompare(b.time||'24:00'))
    // Dar prioridad a la próxima hora futura antes que a una hora que ya pasó.
    const task=next.find(t=>t.time&&new Date(today+'T'+t.time)>=now)||next[0]
    const el=$('#today-preview')
    el.hidden=!task
    nextId=task?.id||''
    if(task)el.innerHTML='<button>'+icon('calendar-days')+'<b>Hoy'+(task.time?' · '+esc(task.time):'')+
      '</b><span>'+esc(task.text)+'</span>'+(next.length>1?'<small>+'+(next.length-1)+'</small>':'')+icon('chevron-right')+'</button>'
  }
  function status(){
    const mode=system.mode
    $('#model').dataset.mode=mode
    $('#model-text').textContent=modes[mode]||modes.basic
    $('#model').title=available()?system.model_name+' · Ver configuración':'Ver cómo activar la IA'
    $('#model').setAttribute('aria-label',system.agent_name+' · '+$('#model-text').textContent+'. Ver opciones de IA')
    $('#privacy').innerHTML=mode==='external'?'Tus mensajes pueden enviarse al proveedor de IA':
      (mode==='local'?'El historial se guarda en este navegador':
        'Tareas y notas disponibles · <button data-launch="ai">'+(mode==='basic'?'Activar IA':'Revisar IA')+icon('arrow-right')+'</button>')
    if($('#setup-label'))$('#setup-label').textContent=modes[mode]+(available()?' · '+system.model_name:'')
    if(panel?.open&&screen==='ai')drawAI()
  }
  function disconnected(){
    $('#prompt').textContent='No pude conectar con Mark. Vuelve a abrir el enlace de la ventana de inicio.'
    $('#intro-link').hidden=false
    $('#intro-link').textContent='Volver a conectar'
    $('#intro-link').onclick=()=>location.reload()
    $('#model-text').textContent='Sin conexión'
    $('#model').dataset.mode='unavailable'
  }
  function modal(kind,title,symbol,content){
    if(!panel){
      panel=document.createElement('dialog')
      panel.className='starter'
      panel.setAttribute('aria-labelledby','starter-name')
      document.body.append(panel)
      panel.addEventListener('cancel',e=>{if(panel.hasAttribute('aria-busy'))e.preventDefault()})
    }
    screen=kind
    panel.innerHTML='<div class="starter-top"><i class="lilac">'+icon(symbol)+'</i><h2 id="starter-name">'+esc(title)+
      '</h2><button type="button" class="starter-close" aria-label="Cerrar">'+icon('x')+'</button></div>'+
      content+'<p class="starter-error" role="alert" hidden></p>'
    panel.querySelector('.starter-close').onclick=()=>panel.close()
    if(!panel.open)panel.showModal()
    panel.scrollTop=0
    panel.querySelector('[autofocus]')?.focus()
    return panel
  }
  function intro(){
    const box=modal('intro','Tu espacio con '+system.agent_name,'sparkles',
      '<p>Ya puedes guardar ideas, programar avisos y organizar el día. Puedes cambiar estas preferencias en Ajustes.</p>'+
      '<form><label>¿Cómo te llamo? <small>Opcional</small><input name="name" autocomplete="given-name" maxlength="36" autofocus placeholder="Tu nombre" value="'+esc(identity.name||'')+'"></label>'+
      '<fieldset><legend>¿Qué prefieres tener a la vista?</legend>'+
      [['simple','Lo esencial','Tareas en una lista sencilla. Agentes y repositorios en Más herramientas.','message-circle'],
       ['all','Todo a mano','También verás los agentes y los repositorios en el menú.','layout-grid']].map(([v,t,desc,symbol])=>
        '<label class="starter-option">'+icon(symbol)+'<span><b>'+t+'</b><small>'+desc+'</small></span>'+
        '<input type="radio" name="layout" value="'+v+'" '+((identity.saved&&!identity.simple?'all':'simple')===v?'checked':'')+'></label>').join('')+
      '</fieldset><small>'+icon('lock')+' Tu nombre se usará para saludarte en este navegador.</small>'+
      '<div class="starter-actions"><button type="button" class="secondary" data-skip>Ahora no</button><button class="primary">Guardar y continuar '+icon('arrow-right')+'</button></div></form>')
    box.querySelector('[data-skip]').onclick=()=>box.close()
    box.querySelector('form').onsubmit=e=>{
      e.preventDefault()
      const fields=e.currentTarget.elements
      const next={name:fields.namedItem('name').value.trim(),simple:fields.layout.value==='simple',saved:true}
      try{localStorage.setItem(keyName,JSON.stringify(next))}catch{return problem('El navegador no pudo guardar tus preferencias.')}
      identity=next
      navigation();home()
      if($('#profile-label'))$('#profile-label').textContent=profileLabel()
      const ready=modal('ready','Todo listo','circle-check',
        '<p>Prueba algo ahora. También puedes tocar el micrófono para dictar y revisar el mensaje antes de enviarlo.</p>'+
        '<div class="starter-picks">'+[['note','lightbulb','Guardar mi primera idea'],['reminder','bell','Programar un aviso'],['help','book-open','Ver ejemplos de lo que puedo pedir']].map(
          ([id,s,label])=>'<button data-pick="'+id+'">'+icon(s)+label+icon('chevron-right')+'</button>').join('')+'</div>'+
        '<div class="starter-actions"><button class="primary" data-done>Listo</button></div>')
      ready.querySelectorAll('[data-pick]').forEach(b=>b.onclick=()=>{
        ready.close()
        if(b.dataset.pick==='help')navigate('help')
        else open(b.dataset.pick)
      })
      ready.querySelector('[data-done]').onclick=()=>ready.close()
    }
  }
  function profileLabel(){return [identity.name,identity.simple?'Lo esencial':'Todo a mano'].filter(Boolean).join(' · ')}
  function problem(message){
    const el=panel.querySelector('.starter-error')
    el.textContent=message
    el.hidden=false
  }
  function showTask(id){
    const item=data.tasks.find(t=>t.id===id)
    if(!item)return toast('Esa tarea ya no está en tu carpeta actual.')
    navigate('tasks')
    openTaskDetails(item)
  }
  const forms={
    note:['Guardar una idea','lightbulb','¿Qué quieres recordar?','Una idea, una preferencia o algo que aprendiste…','Guardar idea'],
    task:['Crear una tarea','list-plus','¿Qué tienes que hacer?','Por ejemplo, preparar la presentación','Crear tarea'],
    reminder:['Nuevo recordatorio','bell','¿Qué quieres que te recuerde?','Por ejemplo, llamar a mamá','Programar aviso']
  }
  function capture(kind){
    const [title,symbol,label,hint,submit]=forms[kind]
    const vault=data.config.vault,alert=kind==='reminder',note=kind==='note'
    const box=modal(kind,title,symbol,'<form><label>'+label+
      (note?'<textarea rows="4"':'<input')+' required autofocus name="text" maxlength="1200" placeholder="'+hint+'">'+
      (note?'</textarea>':'')+'</label>'+
      '<button class="starter-dictate" type="button" aria-live="polite">'+icon('mic')+'Dictar</button>'+
      (note?'<small>'+icon('brain')+' Se guardará en Memoria. Podrás encontrarla con Buscar.</small>':
      '<div class="starter-date"><label>Día<input name="day" type="date" '+(alert?'required':'')+'></label>'+
      (alert?'<label>Hora<input name="time" type="time" required></label>':'')+'</div>'+
      '<div class="starter-dates"><button type="button" data-date="today">Hoy</button><button type="button" data-date="next">Mañana</button>'+
      (alert?'':'<button type="button" data-date="none">Sin fecha</button>')+'</div>'+
      '<small>'+icon(alert?'bell':'list-checks')+(alert?'Se guardará como tarea. Mantén la página de Mark abierta para recibir el aviso.':'Podrás añadir prioridad, proyecto y más detalles en Tareas.')+'</small>')+
      '<div class="starter-actions"><button type="button" class="secondary" data-cancel>Cancelar</button><button class="primary" type="submit">'+submit+'</button></div></form>')
    const form=box.querySelector('form'),fields=form.elements
    const mic=form.querySelector('.starter-dictate')
    let dictating=false
    const interrupted=()=>{if(dictating)endVoiceMode()}
    box.addEventListener('close',interrupted,{once:true})
    mic.onclick=async()=>{
      if(dictating){stopCapture?.();return}
      if(processing||busy)return problem('Espera a que termine la acción en curso.')
      box.querySelector('.starter-error').hidden=true
      dictating=true
      form.querySelector('.primary').disabled=true
      try{
        await listen(fields.text,stage=>{
          mic.innerHTML=icon('square')+esc(stage)
          mic.title='Detener dictado'
        })
      }catch(error){if(form.isConnected&&box.open)problem(error.message)}
      finally{
        dictating=false
        form.querySelector('.primary').disabled=false
        mic.innerHTML=icon('mic')+'Dictar'
        mic.title='Dictar'
      }
    }
    box.querySelector('[data-cancel]').onclick=()=>box.close()
    if(!note){
      const soon=new Date(Date.now()+60*60*1000)
      const dates=box.querySelectorAll('[data-date]')
      const mark=()=>dates.forEach(b=>b.setAttribute('aria-pressed',String(fields.day.value===dateValue(b.dataset.date))))
      const dateValue=choice=>choice==='today'?dayKey(new Date()):choice==='next'?tomorrow():''
      fields.day.value=alert?dayKey(soon):dayKey(new Date())
      fields.day.onchange=mark
      if(alert){
        fields.day.min=dayKey(new Date())
        fields.time.value=soon.toTimeString().slice(0,5)
      }
      dates.forEach(b=>b.onclick=()=>{fields.day.value=dateValue(b.dataset.date);mark()})
      mark()
    }
    form.onsubmit=async e=>{
      e.preventDefault()
      if(box.hasAttribute('aria-busy')||dictating)return
      const text=fields.text.value.trim()
      if(!text)return problem('Escribe algo antes de guardar.')
      const task=note?null:{text,due:fields.day.value}
      if(alert){
        task.time=fields.time.value
        task.reminder=task.due+'T'+task.time
        if(!(Date.parse(task.reminder)>Date.now()))return problem('Esa hora ya pasó. Prueba una hora posterior o selecciona Mañana.')
      }
      box.setAttribute('aria-busy','true')
      box.querySelectorAll('button,input,textarea').forEach(el=>el.disabled=true)
      try{
        const result=note?await api('organize',{text:'Recuerda que '+text,vault}):await api('tasks',{op:'create',task,vault})
        setState(result)
        if(view==='tasks'||view==='memory')navigate(view)
        const label=note?'Idea guardada':alert?'Aviso programado':'Tarea creada'
        const when=alert?new Date(task.reminder).toLocaleString('es',{dateStyle:'medium',timeStyle:'short'}):''
        const done=modal('success',label,'circle-check',
          '<p class="starter-saved">'+esc(text)+'</p>'+(when?'<p>'+icon('bell')+' '+esc(when)+' · Mantén Mark abierto.</p>':'')+
          '<div class="starter-actions"><button data-go class="secondary">'+(note?'Ver memoria':'Ver tarea')+icon('arrow-up-right')+'</button><button data-done autofocus class="primary">Listo</button></div>')
        done.querySelector('[data-go]').onclick=()=>{done.close();note?navigate('memory'):showTask(result.changed)}
        done.querySelector('[data-done]').onclick=()=>done.close()
      }catch(error){
        box.querySelectorAll('button,input,textarea').forEach(el=>el.disabled=false)
        problem(error.message)
      }finally{box.removeAttribute('aria-busy')}
    }
  }
  function open(kind){
    if(!data||!system)return
    if(narrow.matches)menu(false)
    if(voiceMode||processing)endVoiceMode()
    if(kind==='intro')intro()
    if(Object.hasOwn(forms,kind))capture(kind)
    if(kind==='ai')drawAI()
    if(kind==='youtube'){
      if(busy||input.value.trim()||attachment)return toast('Envía o retira el borrador antes de abrir YouTube.')
      draft('Abre YouTube')
      send()
    }
  }
  function receipt(message,index){
    const info=message.receipt
    if(!info)return ''
    if(info.kind==='form'&&Object.hasOwn(forms,info.form)){
      const [label,symbol]=forms[info.form]
      return '<div class="choice response-links"><button data-launch="'+esc(info.form)+'">'+icon(symbol)+label+'</button></div>'
    }
    if(info.kind==='alerts')return '<div class="choice response-links"><button data-view="tasks">'+icon('list-checks')+'Tareas</button><button data-launch="reminder">'+icon('bell')+'Nuevo aviso</button></div>'
    if(info.kind==='setup'||info.kind==='help'){
      return '<div class="choice response-links">'+(info.kind==='setup'?'<button data-launch="ai">'+icon('sparkles')+'Configurar IA</button>':'')+
        '<button data-launch="reminder">'+icon('bell')+'Recordatorio</button><button data-view="help">'+icon('book-open')+'Ver ejemplos</button></div>'
    }
    const label={task:'Ver tarea',tasks:'Ver tareas',note:'Ver idea',memory:'Ver memoria',timers:'Ver temporizadores'}[info.kind]
    if(!label)return ''
    return '<div class="choice response-links"><button data-receipt="'+index+'">'+esc(label)+icon('arrow-up-right')+'</button></div>'
  }
  async function follow(message){
    const {kind,id}=message.receipt
    if(id)await sync()
    if(kind==='task')return showTask(id)
    if(kind==='timers'||kind==='tasks'){
      navigate('tasks')
      if(kind==='timers'&&$('.task-timers')){
        $('.task-timers').open=true
        $('.task-timers').scrollIntoView({block:'center'})
      }
    }else if(kind==='memory'||kind==='note'){
      navigate('memory')
      const el=[...document.querySelectorAll('[data-forget]')].find(b=>b.dataset.forget===id)
      if(el){
        const row=el.closest('.item')
        row.scrollIntoView({block:'center'})
        row.classList.add('find-match')
        setTimeout(()=>row.classList.remove('find-match'),2600)
      }
      else if(id)toast('Esta idea ya no está en la memoria activa.')
    }
  }
  function friendly(result){
    // La API conserva el identificador para integraciones. Las acciones visibles usan el dato estructurado.
    const info=result.receipt
    if(info?.created)result.reply=result.reply.replace(/^(Recuerdo guardado|Tarea pendiente) \([a-f0-9]+\)/i,'$1')
    if(!info?.created&&['tasks','task','memory','timers'].includes(info?.kind)){
      result.reply=result.reply.replace(/ · [a-f0-9]{8}$/gmi,'').replace(/^☐ /gm,'• ')
    }
    if(info?.kind==='setup'&&system.mode==='basic'&&!result.model&&!system.warning){
      result.reply='Estoy en modo básico. Puedo guardar ideas, organizar tareas y programar avisos. Para conversar libremente, activa la IA en este equipo.'
    }
    return result
  }
  function approve(op){
    return ({open:'Abrir',app:'Abrir aplicación',youtube:'Buscar y abrir',move:'Mover cursor',read:'Leer archivo',
      list:'Mostrar archivos',edit:'Guardar cambios',create:'Crear archivo',delete_task:'Eliminar tarea',video:'Crear vídeo'})[op]||'Confirmar'
  }
  function drawAI(){
    const mode=system.mode
    const basic=mode==='basic',offline=!system.online
    let info='',actions=''
    if(mode==='local'){
      info='Tienes un modelo disponible en este equipo. Puedes conversar sin pagar por cada mensaje.'
    }else if(mode==='external'){
      info='Configuraste un proveedor externo. Puede recibir lo que le envíes y cobrar por el uso. La conexión se comprueba al enviar un mensaje.'
    }else if(!basic){
      info='La selección actual de IA no está disponible. Si usas un modelo local, comprueba que Ollama esté abierto. También puedes cambiar el modelo en Ajustes.'
    }else{
      info='Ya puedes usar notas, tareas y avisos. Para conversar y redactar con IA, puedes instalar un modelo gratuito en este equipo.'
    }
    if(!available()&&offline){
      actions='<li><a href="https://ollama.com/download" target="_blank" rel="noopener noreferrer">Descarga Ollama '+icon('external-link')+'</a>, instálalo y ábrelo en el equipo donde iniciaste Mark.</li>'+
        '<li>Vuelve aquí y pulsa <b>Comprobar conexión</b>.</li>'
    }else if(basic){
      actions='<li>Ollama está conectado.</li><li>Elige una descarga. Empieza con la ligera si tienes poco espacio.</li>'
    }
    const box=modal('ai','Inteligencia artificial','sparkles',
      '<p>'+esc(info)+'</p><div class="setup-current">'+icon(mode==='external'?'globe':'laptop')+'<b>'+esc(modes[mode])+'</b>'+
      (available()?'<span>'+esc(system.model_name)+'</span>':'')+'</div>'+
      (actions?'<ol>'+actions+'</ol>':'')+
      (basic&&!offline?'<div class="starter-picks">'+['Ligera · 400 MB','Recomendada · 2,5 GB'].map((label,i)=>
        '<button data-pull="'+esc(system.choices[i])+'">'+icon('download')+label+icon('chevron-right')+'</button>').join('')+'</div>':'')+
      '<div id="starter-progress" role="status"></div><div class="starter-actions">'+
      '<button class="secondary" data-advanced>'+icon('sliders-horizontal')+'Ver modelos</button>'+
      (!available()?'<button class="primary" data-check>Comprobar conexión</button>':'<button class="primary" data-done>Listo</button>')+'</div>')
    box.querySelector('[data-advanced]').onclick=()=>{
      box.close()
      openSettingsGroup('tech')
    }
    if(box.querySelector('[data-done]'))box.querySelector('[data-done]').onclick=()=>box.close()
    if(box.querySelector('[data-check]'))box.querySelector('[data-check]').onclick=async e=>{
      e.target.disabled=true
      e.target.textContent='Comprobando…'
      try{
        await refreshSystem()
        if(box.open&&screen==='ai'&&!system.online)problem('Aún no detecto Ollama. Comprueba que esté abierto y vuelve a intentarlo.')
        if(view==='settings')renderModels()
      }catch(err){if(box.open&&screen==='ai'){drawAI();problem(err.message)}}
    }
    progress()
  }
  function progress(){
    const d=data?.download
    const target=$('#starter-progress')
    if(target&&panel?.open&&screen==='ai'){
      target.replaceChildren()
      if(d?.model){
        const bar=document.createElement('progress')
        bar.max=100
        bar.value=d.percent
        target.textContent=d.status+' · '+d.percent+' %'
        target.append(bar)
      }
      panel.querySelectorAll('[data-pull]').forEach(button=>button.disabled=!!d?.running)
    }
    if(d?.running)$('#model-text').textContent='Descargando · '+d.percent+' %'
  }
  async function download(model){
    if(data.download?.running)return
    const index=system.choices.indexOf(model)
    if(index<0)return
    if(!await ask('¿Descargar este modelo?',model+' ocupa unos '+['400 MB','2,5 GB','2 GB'][index]+'. Se guardará en el equipo donde está Mark. Necesitas internet para descargarlo.','Descargar'))return
    data.download=await api('pull',{model})
    // El mismo seguimiento sigue activo aunque se cierre este diálogo.
    trackDownload()
  }
  return {simple:()=>!!identity.simple,init,open,home,status,receipt,follow,friendly,approve,profileLabel,disconnected,progress,download}
})()
