'use strict'
const $ = s => document.querySelector(s)
const icon = name => '<svg aria-hidden="true"><use href="icons.svg#'+name+'"/></svg>'
const esc = value => String(value).replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const input = $('#text')
const key = location.hash.slice(1) || sessionStorage.getItem('key')
history.replaceState(null,'',location.pathname)
if(key) sessionStorage.setItem('key',key)
let data, system, view, active, busy=false, attachment='', toastTimeout, poll
let chats=JSON.parse(localStorage.getItem('chats')||'[]')
let sayReplies=localStorage.getItem('speak')==='yes'
const waiting=new Set()
const narrow=matchMedia('(max-width:900px)')
const examples={
  'Productividad':['Recuerda que trabajo en Cali','Mis tareas','Pon un temporizador de 25 minutos para descansar','¿Cuánto es 15% de 250?','Enseña a Vega: expresa los precios en pesos colombianos'],
  'Tareas':['Tarea: preparar la propuesta para mañana a las 09:30 prioridad alta #ventas','Tareas de hoy','Tareas de esta semana','Inicia tarea preparar la propuesta','Recuérdame la tarea preparar la propuesta hoy a las 18:00','Completa tarea preparar la propuesta','Archiva tarea preparar la propuesta'],
  'Aplicaciones y web':['Pon jazz para estudiar en YouTube','Abre https://youtu.be/aqz-KE-bpKQ?t=30','Abre YouTube y busca jazz','Busca en Google recetas fáciles','Abre Steam','Abre VS Code','Abre mi carpeta','Mueve el cursor a 320 240'],
  'Repositorios':['Prueba https://github.com/omarzamurai/dino','Mis repositorios'],
  'Archivos y vídeo':['Lista mis archivos','Crea el archivo ideas.txt con Grabar un tutorial','Añade a ideas.txt: Preparar el guion','Lee ideas.txt','Calcula el hash de ideas.txt','Crea un video con foto.jpg de 5 segundos','Recorta video.mp4 de 2 a 8 segundos'],
  'Consultas al modelo':['@equipo Evalúa lanzar una tienda de café por suscripción','@Ada ¿Cómo protejo los respaldos de mis documentos?','@Bruno Critica mi plan de trabajo']
}
async function api(endpoint,payload={}){
  const limit=({'chat':1600000,'install-voice':620000,'speech/test':75000,'speech/install':620000,'repositories/opinion':320000,'browse':135000,'decide':180000})[endpoint]||20000
  const signal=AbortSignal.timeout?.(endpoint==='voice'?70000:limit)
  const r=await fetch('/api/'+endpoint,{signal,method:'POST',headers:{'Content-Type':'application/json','X-Mark':key||''},body:JSON.stringify(payload)})
  const result=await r.json()
  if(!r.ok) throw Error(result.error||'No se pudo completar la operación.')
  return result
}
function toast(message,undo){
  clearTimeout(toastTimeout)
  const notice=$('#toast')
  notice.textContent=message
  if(undo){
    const button=document.createElement('button')
    button.textContent='Deshacer'
    button.onclick=()=>{clearTimeout(toastTimeout);notice.hidden=true;undo()}
    notice.append(button)
  }
  notice.hidden=false
  toastTimeout=setTimeout(()=>{notice.hidden=true;notice.replaceChildren()},undo?10000:5000)
}
function fail(error){
  toast(error instanceof TypeError?'No puedo conectar con Mark. Comprueba la terminal.':error.message)
}
function ask(title,description,ok='Aceptar'){
  const dlg=$('#dialog')
  $('#modal').innerHTML='<h2>'+esc(title)+'</h2><p>'+esc(description)+'</p><div class="row"><button>Cancelar</button><button class="primary">'+esc(ok)+'</button></div>'
  dlg.returnValue=''
  dlg.showModal()
  $('#modal button').onclick=()=>dlg.close()
  $('#modal .primary').onclick=()=>dlg.close('yes')
  return new Promise(res=>dlg.onclose=()=>res(dlg.returnValue==='yes'))
}
function menu(open){
  document.body.classList.toggle('closed',!open&&!narrow.matches)
  document.body.classList.toggle('opened',open&&narrow.matches)
  $('#scrim').hidden=!open||!narrow.matches
}
function storeChats(){
  try{
    // Capturas y permisos no se restauran desde el almacenamiento del navegador.
    localStorage.setItem('chats',JSON.stringify(chats,(k,v)=>['image','confirm'].includes(k)?undefined:v))
  }catch{toast('Historial lleno. Elimina alguna conversación para guardar más.')}
  recent()
}
function recent(){
  $('#recent').innerHTML=chats.map((c,i)=>'<div class="recent-row"><button class="previous" data-chat="'+i+'">'+esc(c[0].content.slice(0,72))+'</button><button data-remove="'+i+'" title="Eliminar conversación">'+icon('trash-2')+'</button></div>').join('')||'<p>Tus conversaciones aparecerán aquí.</p>'
}
function formatted(value){
  return esc(value).replace(/`{3}[^\n]*\n([\s\S]*?)`{3}|\*\*([^\n]+?)\*\*|`([^`\n]+)`/g,(_,block,bold,code)=>block!==undefined?'<code class="block">'+block+'</code>':bold?'<strong>'+bold+'</strong>':'<code>'+code+'</code>')
}
function renderChat(){
  const empty=!active?.length
  $('#welcome').hidden=!empty
  $('#thread').hidden=empty
  $('#messages').innerHTML=(active||[]).map((m,i)=>{
    if(m.role==='user')return '<div class="msg user">'+(m.image?'<img alt="Captura enviada" src="data:image/jpeg;base64,'+esc(m.image)+'">':'')+'<p>'+esc(m.content)+'</p></div>'
    const info=[...(m.agents||[]).slice(1),m.model].filter(Boolean).join(' · ')
    return '<div class="msg"><div class="by"><img src="mark.svg" alt=""><b>'+esc(system.agent_name)+'</b><small>'+esc(info)+'</small><button title="Copiar" data-copy="'+i+'">'+icon('copy')+'</button><button title="Leer en voz alta" data-read="'+i+'">'+icon('volume-2')+'</button></div><p>'+formatted(m.content)+'</p>'+Start.receipt(m,i)+
      (m.repository!==undefined?'<div class="choice"><button class="primary" data-repo="'+i+'">'+icon('git-branch')+' Ver repositorios</button></div>':'')+
      (m.confirm?(m.mediaChoice?Island.choice(i):'<div class="choice"><button class="primary" data-yes="'+i+'">'+Start.approve(m.operation)+'</button><button class="secondary" data-no="'+i+'">Cancelar</button></div>'):'')+'</div>'
  }).join('')+(busy?'<div class="by thinking"><img src="mark.svg" alt="">'+esc(system.agent_name)+' está trabajando…</div>':'')
  $('#thread').scrollTop=$('#thread').scrollHeight
  $('#send').disabled=busy
  $('#new').disabled=busy
}
function draft(text){
  navigate('chat')
  input.value=text
  resize()
  input.focus()
}
function resize(){
  input.style.height='auto'
  input.style.height=input.scrollHeight+'px'
}
async function newChat(){
  if(busy)return
  if((input.value.trim()||attachment)&&!await ask('¿Nueva conversación?','Se descartará el borrador actual.','Continuar'))return
  if(busy)return
  active=null
  removeImage()
  draft('')
}
function setState(result){
  data=result
  $('#task-count').textContent=data.tasks.filter(TaskUI.pending).length||''
  if(data.warning)toast(data.warning)
  TaskAlerts.schedule()
  if(system)Start.home()
  tick()
}
async function sync(){
  setState(await api('state'))
}
async function send(spoken=false){
  if(busy||!data)return
  const allowSong=spoken===true&&voiceMode&&Island.handsFree()&&!attachment
  const turn=voiceRun
  const text=input.value.trim()||(attachment?'Describe esta imagen.':'')
  if(!text){input.focus();return}
  if(!active){active=[];chats.unshift(active)}
  const history=active.slice(-10).map(({role,content})=>({role,content:content.slice(-3600)}))
  const image=attachment
  active.push({role:'user',content:text,image})
  input.value='';resize();removeImage()
  storeChats()
  busy=true;renderChat()
  let result
  try{
    result=await api('chat',{text,history,image})
    if(result.warning)toast(result.warning)
  }catch(e){
    result={reply:e.message}
    if(!image&&/^(?:recu[eé]rdame|av[ií]same)\b/i.test(text))result.receipt={kind:'alerts'}
  }
  if(allowSong&&voiceMode&&turn===voiceRun&&Island.handsFree()&&result.mediaChoice&&result.operation==='youtube'&&result.confirm){
    endVoiceMode()
    return resolveProposal(result.confirm,true,true)
  }
  finish(result)
}
function finish(result){
  result=Start.friendly(result)
  const music=result.media||result.playbackControl
  if(music){
    endVoiceMode()
    stopSpeech()
    Island.receive(result)
  }
  active.push({role:'assistant',content:result.reply,agents:result.agents,model:result.model,confirm:result.confirm,repository:result.repository,receipt:result.receipt,operation:result.operation,mediaChoice:result.mediaChoice})
  busy=false
  storeChats();renderChat()
  sync().then(()=>{if(view==='tasks'||view==='memory')panel()}).catch(fail)
  if(!music&&(sayReplies||voiceMode)) speak(result.reply)
  if(result.confirm) endVoiceMode()
  if(result.repository!==undefined&&view==='chat') Repositories.open(result.repository)
}
async function decide(index,approve,island=false){
  if(busy)return
  const message=active[index]
  const id=message.confirm
  delete message.confirm
  busy=true;renderChat()
  return resolveProposal(id,approve,island)
}
async function resolveProposal(id,approve,island){
  if(island)stopSpeech()
  try{finish(await api('decide',{id,approve,playback:island?'island':'external'}))}
  catch(e){finish({reply:e.message})}
}
function removeImage(){
  attachment=''
  $('#attachment img').removeAttribute('src')
  $('#attachment').hidden=true
  $('#file').value=''
}
function attachImage(source,w,h){
  if(!w||!h)throw Error('No se pudo leer la imagen.')
  const c=document.createElement('canvas'),scale=Math.min(1,1440/Math.max(w,h))
  c.width=Math.max(1,w*scale);c.height=Math.max(1,h*scale)
  const ctx=c.getContext('2d')
  ctx.fillStyle='white';ctx.fillRect(0,0,c.width,c.height)
  ctx.drawImage(source,0,0,c.width,c.height)
  $('#attachment img').src=c.toDataURL('image/jpeg',.86)
  attachment=$('#attachment img').src.split(',')[1]
  $('#attachment').hidden=false
  input.focus()
}
async function capture(){
  if(!navigator.mediaDevices?.getDisplayMedia){toast('Usa + para adjuntar una captura guardada.');return}
  let stream
  try{
    stream=await navigator.mediaDevices.getDisplayMedia({video:true,audio:false})
    const v=document.createElement('video')
    v.muted=true;v.srcObject=stream
    await v.play()
    attachImage(v,v.videoWidth,v.videoHeight)
    if(!input.value)draft('Analiza esta captura y dime qué mejorarías.')
  }catch{toast('No se capturó la pantalla. También puedes subir una imagen.')}
  finally{stream?.getTracks().forEach(t=>t.stop())}
}
async function organize(text){
  try{
    const r=await api('organize',{text})
    setState(r);panel();toast(r.reply)
  }catch(e){fail(e)}
}
function title(name,info){return '<h2>'+name+'</h2><p>'+info+'</p>'}
function panel(){
  const section=$('#page')
  section.classList.toggle('preferences',view==='settings')
  section.classList.toggle('task-page',view==='tasks')
  if(view==='tasks'){
    TaskUI.render()
  }else if(view==='repositories'){
    Repositories.render()
  }else if(view==='memory'){
    section.innerHTML=title('Memoria','Tus recuerdos y las conexiones entre tus notas de Obsidian.')+
      '<div id="memory-map"></div>'+
      '<form id="add" class="row"><input required maxlength="600" placeholder="¿Qué quieres que recuerde?"><button class="primary">'+icon('plus')+' Añadir</button></form>'+
      '<h3>Recuerdos</h3>'+data.notes.map(r=>'<div class="item"><i class="lilac">'+icon('sticky-note')+'</i><span>'+esc(r.text)+'</span><button data-forget="'+esc(r.id)+'" title="Archivar recuerdo">'+icon('archive')+'</button></div>').join('')+
      (!data.notes.length?'<p>Tu memoria está vacía.</p>':'')+'<h3>Carpeta de memoria</h3><p>'+esc(data.config.vault)+'</p><button class="secondary" data-view="settings" data-section="locations">Cambiar carpeta</button>'
    MemoryMap.render($('#memory-map'))
    $('#add').onsubmit=e=>{e.preventDefault();const v=$('#add input').value.trim();if(v)organize('Recuerda que '+v)}
  }else if(view==='team'){
    section.innerHTML='<div id="agents"></div>'
    renderAgents($('#agents'))
  }else if(view==='help'){
    Guide.render(section)
  }else if(view==='settings')settings()
}
function navigate(name){
  if(!data)return
  view=name
  if(narrow.matches)menu(false)
  $('#chat').hidden=name!=='chat'
  $('#panel').hidden=name==='chat'
  document.querySelectorAll('aside [data-view]').forEach(b=>b.classList.toggle('active',b.dataset.view===view))
  if(name==='chat'){renderChat();resize()}
  else if(name==='tasks'){endVoiceMode();panel();$('#panel').scrollTop=0;TaskAlerts.poll()}
  else{
    endVoiceMode()
    panel();$('#panel').scrollTop=0
    if(name==='settings')refreshSystem().then(()=>{if(view==='settings')renderModels()}).catch(fail)
  }
}
async function refreshSystem(){
  system=await api('system')
  $('#model b').textContent=system.agent_name
  if(system.warning)toast(system.warning)
  Start.home()
  Start.status()
}
function openSettingsGroup(id){
  if(!['locations','tech','dictation'].includes(id))return
  if(view!=='settings')navigate('settings')
  const group=document.getElementById(id)
  group.open=true
  group.scrollIntoView({block:'start'})
  group.querySelector('summary').focus({preventScroll:true})
}
function settings(){
  $('#page').innerHTML=title('Ajustes','Personaliza cómo quieres usar '+esc(system.agent_name)+'.')+
    '<div class="card pref-main"><button data-launch="intro"><i class="lilac">'+icon('palette')+'</i><span>Mi espacio<small id="profile-label">'+esc(Start.profileLabel())+'</small></span>'+icon('chevron-right')+'</button>'+
    '<label><i class="blue">'+icon('moon')+'</i><span>Modo oscuro</span><input type="checkbox" id="dark"></label>'+
    '<button data-launch="ai"><i class="mint">'+icon('sparkles')+'</i><span>Inteligencia artificial<small id="setup-label"></small></span>'+icon('chevron-right')+'</button></div>'+
    '<h3>Voz del asistente</h3><div id="speech"></div>'+
    '<h3>Música</h3><div class="card pref-main"><button data-music-dialog><i class="lilac">'+icon('headphones')+'</i><span>Isla dinámica<small>YouTube, controles de escritorio y reproducción por voz</small></span>'+icon('chevron-right')+'</button></div>'+
    '<h3>Más opciones</h3><details class="pref-group" id="locations"><summary>'+icon('folder-open')+'Memoria, Obsidian y archivos</summary><form id="config" class="card">'+
    [['vault','Bóveda de Obsidian o carpeta de memoria'],['folder','Carpeta de trabajo']].map(([k,label])=>'<label for="'+k+'">'+label+'</label><div class="row"><input id="'+k+'" required value="'+esc(data.config[k])+'"><button type="button" title="Elegir carpeta" class="secondary" data-browse="'+k+'">'+icon('folder-open')+'</button></div>').join('')+
    '<small>Elige carpetas existentes. Mark crea una subcarpeta Kowalski en tu bóveda. Cambiar de ruta conserva los archivos en su ubicación anterior.</small>'+
    '<label class="row"><input type="checkbox" id="journal" '+(data.config.journal?'checked':'')+'>Copiar mensajes y respuestas al diario de Obsidian</label><small>Solo texto, sin imágenes ni resultados de confirmaciones. Si sincronizas la bóveda, las copias también se sincronizan.</small>'+
    '<div><button class="primary">Guardar carpetas y diario</button></div></form></details>'+
    '<details class="pref-group" id="dictation"><summary>'+icon('mic')+'Dictado y vídeo</summary><div class="card"><b>'+(system.voice?'Dictado local activo · Vosk':'Dictado del navegador')+'</b><small>'+(system.voice?'El audio se procesa en tu equipo.':'Tu navegador puede procesar audio en internet. Instala Vosk para dictar sin conexión. Consulta VOICE.md.')+'</small>'+(system.voice?'':'<button class="secondary" id="install-voice">Instalar dictado local</button>')+'<b>FFmpeg · '+(system.ffmpeg?'disponible':'pendiente de instalar')+'</b></div></details>'+
    '<details class="pref-group" id="tech"><summary>'+icon('cpu')+'Modelos de IA y descargas</summary><div id="catalog"></div><h3>Descargas locales</h3><div class="card" id="models"></div></details>'+
    '<details class="pref-group"><summary>'+icon('git-branch')+'Repositorios</summary><div class="card"><small>Pega un enlace público de GitHub, revisa los avisos y elige un agente para el proyecto.</small><div><button class="secondary" data-view="repositories">'+icon('git-branch')+' Probar repositorio</button></div></div></details>'+
    '<details class="pref-group"><summary>'+icon('shield-check')+'Privacidad e historial</summary><p>Las conversaciones permanecen en este navegador. Borrarlas aquí conserva los recuerdos, las tareas y los diarios ya escritos en tu bóveda.</p><button id="clear" class="secondary">Borrar historial del navegador</button></details>'
  Start.status()
  $('#dark').checked=document.documentElement.dataset.theme==='dark'
  $('#dark').onchange=e=>{
    const theme=e.target.checked?'dark':'light'
    document.documentElement.dataset.theme=theme
    localStorage.setItem('theme',theme)
  }
  renderCatalog($('#catalog'))
  renderSpeech($('#speech'))
  renderModels()
  $('#config').onsubmit=async e=>{
    e.preventDefault()
    await save({...data.config,vault:$('#vault').value,folder:$('#folder').value,journal:$('#journal').checked})
  }
  if($('#install-voice'))$('#install-voice').onclick=async e=>{
    if(!await ask('Instalar el dictado local','Se descargará el modelo de español de Vosk (40 MB) y sus dependencias de Python desde PyPI. Se instalarán en tu carpeta personal, sin permisos de administrador.','Instalar'))return
    const button=e.target
    button.disabled=true
    button.textContent='Instalando Vosk…'
    try{
      const result=await api('install-voice',{install:true})
      system.voice=result.voice
      toast('Dictado local disponible')
      button.textContent='Dictado instalado'
      if(button.previousElementSibling){
        button.previousElementSibling.textContent='El audio se procesa en tu equipo.'
        button.previousElementSibling.previousElementSibling.textContent='Dictado local activo · Vosk'
      }
    }catch(err){fail(err);button.disabled=false;button.textContent='Reintentar instalación'}
  }
  $('#clear').onclick=async()=>{
    if(!busy&&await ask('¿Borrar todos los chats?','El historial desaparecerá de este navegador.','Borrar')){
      chats=[];active=null;storeChats();toast('Historial borrado')
    }
  }
}
function renderModels(){
  const el=$('#models')
  if(!el)return
  const choices=[['Ligero','400 MB'],['Recomendado','2,5 GB'],['Visión','2 GB']]
  el.innerHTML='<div class="row"><b>Ollama · '+(system.online?'conectado':'sin conexión')+'</b><div class="spacer"></div><button id="refresh" title="Actualizar">'+icon('refresh-cw')+'</button></div>'+
    (!system.online?'<p><a target="_blank" rel="noopener noreferrer" href="https://ollama.com/download">Instala Ollama</a>, ábrelo y pulsa actualizar. Sin él puedes usar notas, tareas y acciones locales.</p>':
    '<small>Sin tarifas por token. El tamaño de cada descarga es aproximado. La velocidad depende de tu equipo.</small>'+
    system.choices.map((m,i)=>'<div class="item"><span>'+esc(m)+'<br><small>'+choices[i][0]+' · '+choices[i][1]+'</small></span>'+(system.models.includes(m)?'Instalado':'<button class="secondary" data-pull="'+m+'">'+icon('download')+' Descargar</button>')+'</div>').join('')+'<div id="progress"></div>')
  $('#refresh').onclick=()=>refreshSystem().then(()=>{renderModels();if($('#catalog'))renderCatalog($('#catalog'))}).catch(fail)
  trackDownload()
}
async function save(config){
  try{setState(await api('settings',config));await refreshSystem();toast('Ajustes guardados. Las propuestas pendientes caducaron.')}
  catch(e){fail(e)}
}
function trackDownload(){
  const d=data.download
  if(d.model&&$('#progress')){
    $('#progress').innerHTML=esc(d.model+' · '+d.status)+'<progress max="100" value="'+Number(d.percent)+'"></progress>'
    document.querySelectorAll('[data-pull]').forEach(b=>b.disabled=d.running)
  }
  clearTimeout(poll)
  Start.progress()
  if(d.running)poll=setTimeout(async()=>{
    try{
      await sync()
      if(!data.download.running){await refreshSystem();renderModels();if($('#catalog'))renderCatalog($('#catalog'));toast(data.download.status)}
      else trackDownload()
    }catch(e){fail(e)}
  },1500)
}
function tick(){
  if(!data)return
  $('#clock').hidden=!data.timers.length
  data.timers.forEach((t,i)=>{
    let s=Math.max(0,Math.ceil(t.end-Date.now()/1000))
    const remaining=s?[Math.floor(s/3600),Math.floor(s/60)%60,s%60].map(n=>String(n).padStart(2,'0')).join(':'):'¡Tiempo!'
    if($('#t'+t.id))$('#t'+t.id).textContent=remaining
    if(i===0)$('#clock').innerHTML=icon('timer')+remaining
    if(!s&&!waiting.has(t.id)){
      waiting.add(t.id)
      toast('Tiempo terminado · '+t.label)
      if(window.speechSynthesis)speak('Tiempo terminado. '+t.label)
    }
  })
}
setInterval(tick,1000)
document.querySelectorAll('[data-i]').forEach(b=>{
  b.innerHTML=icon(b.dataset.i)
  b.setAttribute('aria-label',b.title)
})
$('#expand').onclick=()=>menu(true)
$('#collapse').onclick=$('#scrim').onclick=()=>menu(false)
narrow.onchange=()=>menu(!narrow.matches)
$('#model').onclick=()=>Start.open('ai')
$('#clock').onclick=()=>navigate('tasks')
$('#new').onclick=newChat
$('#send').onclick=send
input.oninput=resize
input.onkeydown=e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&!narrow.matches){e.preventDefault();send()}
}
$('#screen').onclick=capture
$('#attach').onclick=()=>$('#file').click()
$('#unattach').onclick=removeImage
$('#file').onchange=async()=>{
  const file=$('#file').files[0]
  if(!file)return
  if(file.size>14000000||!['image/png','image/jpeg','image/webp'].includes(file.type))return toast('Elige una imagen JPG, PNG o WebP de hasta 14 MB.')
  try{
    const bmp=await createImageBitmap(file)
    attachImage(bmp,bmp.width,bmp.height);bmp.close()
  }catch{toast('No pude leer la imagen.')}
}
document.addEventListener('click',async e=>{
  const button=e.target.closest('button')
  if(!button||!data)return
  const d=button.dataset
  try{
    if(d.view){
      if(d.view==='settings'&&d.section)openSettingsGroup(d.section)
      else navigate(d.view)
    }
    if(d.launch)Start.open(d.launch)
    if(d.receipt!==undefined)await Start.follow(active[d.receipt])
    if(d.agent)draft('@'+d.agent+' ')
    if(d.teach)draft('Enseña a '+d.teach+': ')
    if(d.example)draft(d.example)
    if(d.timer)organize('Temporizador '+d.timer+' minutos para '+(d.timer==='25'?'concentración':'descanso'))
    if(d.stop)organize('Cancela temporizador '+d.stop)
    if(d.forget&&await ask('¿Archivar este recuerdo?','Quedará como una cita en Markdown. Mark dejará de usarlo como recuerdo.','Archivar'))organize('Olvida '+d.forget)
    if(d.chat!==undefined)await QuickFind.conversation(chats[d.chat])
    if(d.remove&&!busy&&await ask('¿Eliminar conversación?','Solo se borrará de este navegador.','Eliminar')){
      if(chats[d.remove]===active){active=null;renderChat()}
      chats.splice(d.remove,1);storeChats()
    }
    if(d.repo)Repositories.open(active[d.repo].repository)
    if(d.copy){await navigator.clipboard.writeText(active[d.copy].content);toast('Copiado')}
    if(d.read)speak(active[d.read].content)
    if(d.musicDialog!==undefined)Island.open()
    if(d.yes||d.no)decide(d.yes||d.no,!!d.yes,d.playback==='island')
    if(d.browse){
      const result=await api('browse')
      if(result.path&&$('#'+d.browse))$('#'+d.browse).value=result.path
    }
    if(d.pull)await Start.download(d.pull)
  }catch(err){fail(err)}
})
async function boot(){
  try{
    await sync();await refreshSystem()
    recent();Start.init();navigate('chat');trackDownload()
  }catch(e){
    $('#prompt').textContent=e.message
    Start.disconnected()
    fail(e)
  }
}
document.documentElement.dataset.theme=localStorage.getItem('theme')||(matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light')
document.addEventListener('DOMContentLoaded',boot)
