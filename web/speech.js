'use strict'

// Un solo turno de lectura, incluso si la API tarda más que el siguiente mensaje.
let speechTurn=0, releaseSpeech=null
function stopSpeech(){
  speechTurn++
  releaseSpeech?.()
  window.speechSynthesis?.cancel()
}
function playVoiceFile(result,rate=1){
  const bytes=Uint8Array.from(atob(result.audio),c=>c.charCodeAt(0))
  const url=URL.createObjectURL(new Blob([bytes],{type:result.mime}))
  return new Promise((resolve,reject)=>{
    const player=new Audio()
    function finish(ok,error){
      if(releaseSpeech!==cancel)return
      releaseSpeech=null
      player.onended=player.onerror=null
      player.pause()
      URL.revokeObjectURL(url)
      if(error)reject(error)
      else resolve(ok)
    }
    const cancel=()=>finish(false)
    releaseSpeech=cancel
    player.onended=()=>finish(true)
    player.onerror=()=>finish(false,Error('Formato de audio incompatible.'))
    player.src=url
    player.playbackRate=rate
    player.play().catch(e=>finish(false,e))
  })
}
const speechStyles={
  normal:{rate:1,pitch:1},calm:{rate:.94,pitch:.91},quick:{rate:1.12,pitch:1.02}
}
function nativeVoices(){
  return (window.speechSynthesis?.getVoices()||[]).filter(v=>v.localService&&/^es([-_]|$)/i.test(v.lang))
}
function nativeKey(v){return (v.lang+' · '+(v.name||v.voiceURI||'')).slice(0,300)}
function listNativeVoices(field,selected){
  if(!field)return
  const voices=nativeVoices()
  field.replaceChildren(new Option(voices.length?'Automática · español':'Sin voz de español instalada',''))
  for(const v of voices)field.add(new Option(nativeKey(v),nativeKey(v)))
  if(selected&&!voices.some(v=>nativeKey(v)===selected))field.add(new Option('Voz guardada · no disponible',selected))
  field.value=selected
}
window.speechSynthesis?.addEventListener('voiceschanged',()=>{
  const field=document.getElementById('speech-native')
  if(field)listNativeVoices(field,field.value)
})

async function playLocalVoice(text,turn,settings){
  const synth=window.speechSynthesis
  if(!synth)throw Error('Tu navegador no incluye lectura de voz.')
  if(!synth.getVoices().length){
    await new Promise(resolve=>{
      function loaded(){synth.removeEventListener('voiceschanged',loaded);clearTimeout(timer);resolve()}
      const timer=setTimeout(loaded,750)
      synth.addEventListener('voiceschanged',loaded)
    })
  }
  if(turn!==speechTurn)return false
  const local=nativeVoices()
  if(!local.length)throw Error('No encuentro una voz local en español. En Ajustes puedes instalar las voces de Mark.')
  return new Promise((resolve,reject)=>{
    const message=new SpeechSynthesisUtterance(text)
    message.voice=local.find(v=>nativeKey(v)===settings.native)||local.find(v=>v.lang==='es-CO')||local[0]
    message.lang=message.voice.lang
    Object.assign(message,speechStyles[settings.style]||speechStyles.normal)
    function finish(ok,error){
      if(releaseSpeech!==cancel)return
      releaseSpeech=null
      if(error)reject(error)
      else resolve(ok)
    }
    const cancel=()=>finish(false)
    releaseSpeech=cancel
    message.onend=()=>finish(true)
    message.onerror=()=>finish(false,Error('La voz local no está disponible.'))
    try{synth.speak(message)}catch(error){finish(false,error)}
  })
}

function speechParts(text){
  const parts=[]
  while(text.length>300){
    const first=text.slice(0,300)
    const cut=Math.max(first.lastIndexOf('. '),first.lastIndexOf('? '),first.lastIndexOf('! '))
    const end=cut>100?cut+1:first.lastIndexOf(' ')>100?first.lastIndexOf(' '):300
    parts.push(text.slice(0,end))
    text=text.slice(end).trimStart()
  }
  if(text)parts.push(text)
  return parts
}
async function readSpeech(text,config){
  stopSpeech()
  const turn=speechTurn
  let words=text.replace(/[*#`]/g,'').trim().slice(0,1600)
  if(!words)return false
  let settings=config||{}
  try{
    if(!config)settings=await api('speech')
    if(turn!==speechTurn)return false
    if(settings.enabled){
      const audio=await api('speech/test',{text:words})
      if(turn!==speechTurn)return false
      return await playVoiceFile(audio)?'api':false
    }
  }catch{
    if(turn!==speechTurn)return false
    toast('La API de voz no respondió con audio reproducible. Probaré la voz local.')
  }
  if(settings.installed&&settings.profile!=='system'){
    const parts=speechParts(words)
    try{
      const fetchPart=i=>api('speech/test',{text:parts[i],local:settings.profile}).catch(()=>null)
      let next=fetchPart(0)
      for(let i=0;i<parts.length;i++){
        const audio=await next
        if(turn!==speechTurn)return false
        if(!audio)throw Error()
        // Prepara el fragmento siguiente mientras se reproduce el actual.
        if(i+1<parts.length)next=fetchPart(i+1)
        if(!await playVoiceFile(audio,speechStyles[settings.style]?.rate))return false
        if(turn!==speechTurn)return false
        words=parts.slice(i+1).join(' ')
      }
      return 'neural'
    }catch{
      if(turn!==speechTurn)return false
      toast('La voz neuronal no respondió. Probaré la voz del equipo.')
    }
  }
  return await playLocalVoice(words,turn,settings)?'local':false
}

async function renderSpeech(container){
  const form=document.createElement('form')
  form.className='card'
  form.autocomplete='off'
  container.replaceChildren(form)
  let config
  try{config=await api('speech')}
  catch(error){form.textContent='No se pudieron cargar los ajustes de voz.';fail(error);return}
  if(!form.isConnected)return
  form.innerHTML=
    '<div class="row"><b>Voz local</b><small>Sin conexión</small></div>'+
    '<div class="speech-profiles" role="group" aria-label="Voz local">'+
      '<button type="button" data-profile="system">'+icon('monitor')+'<span>Equipo<small>Voz del sistema</small></span></button>'+
      '<button type="button" data-profile="claude">'+icon('audio-lines')+'<span>Claude<small>México · serena</small></span></button>'+
      '<button type="button" data-profile="daniela">'+icon('audio-lines')+'<span>Daniela<small>Argentina · cálida</small></span></button>'+
    '</div>'+
    '<input type="hidden" name="profile">'+
    '<div class="row" id="speech-package"><button type="button" class="secondary" id="speech-install">'+icon('download')+' Instalar las dos voces</button><small>Gratis · unos 72 MB</small></div>'+
    '<div class="row" id="speech-options"><select name="native" id="speech-native" aria-label="Voz del sistema"></select>'+
    '<select name="pace" aria-label="Ritmo de lectura"><option value="normal">Natural</option><option value="calm">Pausado</option><option value="quick">Ágil</option></select>'+
    '<button type="button" class="secondary" id="speech-preview">'+icon('play')+' Escuchar</button></div>'+
    '<small id="speech-feedback" role="status"></small>'+
    '<details id="speech-advanced"><summary>API de voz opcional</summary><div class="speech-api">'+
    '<label class="row"><input type="checkbox" name="enabled">Usar una API de voz</label>'+
    '<small>Al activar una API se envía el texto que Mark lee, incluidos avisos y datos personales. El servicio podría cobrar. Si falla, Mark usa tu voz local.</small>'+
    '<label for="speech-provider">Formato</label>'+
    '<select id="speech-provider" name="provider"><option value="openai">Compatible con OpenAI</option><option value="elevenlabs">ElevenLabs</option><option value="simple">JSON simple · text</option></select>'+
    '<label for="speech-url">URL de la API de voz</label>'+
    '<input id="speech-url" type="url" name="url" maxlength="2048" spellcheck="false" placeholder="https://…/v1/audio/speech">'+
    '<small id="speech-help"></small>'+
    '<div class="row" id="speech-fields"><label for="speech-model">Modelo</label><input id="speech-model" name="model" placeholder="Modelo" maxlength="160"><label for="speech-voice">Voz</label><input id="speech-voice" name="voice" placeholder="Nombre o ID de voz" maxlength="160"></div>'+
    '<label for="speech-token">Clave de API opcional</label>'+
    '<div class="row"><select name="header" aria-label="Cabecera de autenticación" style="flex-basis:180px"><option value="Authorization">Authorization · Bearer</option><option>X-API-Key</option><option>xi-api-key</option></select>'+
    '<input id="speech-token" type="password" name="token" autocomplete="new-password" maxlength="2048" placeholder="Sin clave" style="flex-basis:140px"></div>'+
    '<small>Escribe solo la clave. Mark la guarda en tu equipo y la elimina si cambias de URL, formato o cabecera.</small>'+
    '<label class="row" id="speech-clear"><input type="checkbox" name="clear_token">Eliminar la clave al guardar</label></div></details>'+
    '<div class="row"><button class="primary">Guardar voz</button><button class="secondary" id="speech-test" value="test">'+icon('volume-2')+' Guardar y probar</button></div>'+
    '<small role="status" id="speech-status"></small>'
  const fields=form.elements
  const status=form.querySelector('#speech-status')
  const preview=form.querySelector('#speech-preview')
  const feedback=form.querySelector('#speech-feedback')
  const install=form.querySelector('#speech-install')
  const profiles=form.querySelectorAll('[data-profile]')
  const advanced=form.querySelector('#speech-advanced')
  function choose(profile){
    fields.profile.value=profile
    fields.native.hidden=profile!=='system'
    for(const button of profiles)button.setAttribute('aria-pressed',button.dataset.profile===profile)
    form.querySelector('#speech-package').hidden=config.installed
    feedback.textContent=''
  }
  function localSettings(){
    return {profile:fields.profile.value,style:fields.pace.value,native:fields.native.value,installed:config.installed}
  }
  async function installVoices(profile){
    if(!await ask('¿Instalar las voces de Mark?','Descargaré Claude y Daniela de GitHub y el motor de PyPI en una carpeta privada. Unos 72 MB, una sola vez. Las lecturas se procesan en tu equipo. Consulta las licencias en VOICE.md.','Instalar'))return
    stopSpeech()
    feedback.textContent='Descargando y probando las voces. Puede tardar unos minutos…'
    const controls=form.querySelectorAll('button')
    controls.forEach(button=>button.disabled=true)
    try{
      const result=await api('speech/install',{install:true})
      config.installed=result.installed
      choose(profile)
      feedback.textContent='Voces listas. Escucha una prueba y guarda tu elección.'
    }catch(error){feedback.textContent=error.message;fail(error)}
    finally{controls.forEach(button=>button.disabled=false)}
  }
  install.onclick=()=>installVoices('claude')
  for(const button of profiles)button.onclick=()=>{
    const profile=button.dataset.profile
    if(profile!=='system'&&!config.installed)return installVoices(profile)
    stopSpeech()
    choose(profile)
  }
  preview.onclick=async()=>{
    if(preview.dataset.playing){stopSpeech();return}
    const chosen=localSettings()
    feedback.textContent='Preparando la voz local…'
    preview.dataset.playing='yes'
    preview.innerHTML=icon('square')+' Detener'
    try{
      const used=await readSpeech('Hola, soy '+system.agent_name+'. Todo listo. ¿Por dónde empezamos?',chosen)
      feedback.textContent=!used?'Prueba detenida.':used==='neural'?'Prueba local terminada.':chosen.profile==='system'?'Voz del sistema disponible.':'Se usó la voz del sistema.'
    }catch(error){feedback.textContent=error.message}
    finally{delete preview.dataset.playing;preview.innerHTML=icon('play')+' Escuchar'}
  }
  function showFormat(){
    const kind=fields.provider.value
    form.querySelector('#speech-fields').hidden=kind==='simple'
    form.querySelector('#speech-help').textContent=kind==='elevenlabs'
      ?'Usa la URL base hasta /v1/text-to-speech. Escribe el ID de voz junto al modelo.'
      :'Indica la URL completa. Usa HTTPS o HTTP local, sin claves, parámetros ni fragmentos.'
  }
  function display(settings){
    config=settings
    for(const k of ['url','provider','model','voice','header'])fields[k].value=config[k]
    fields.enabled.checked=config.enabled
    advanced.open=config.enabled
    fields.pace.value=config.style
    listNativeVoices(fields.native,config.native)
    choose(config.installed?config.profile:'system')
    fields.clear_token.checked=false
    fields.token.value=''
    fields.token.disabled=false
    fields.token.placeholder=config.has_key?'Clave guardada':'Sin clave'
    form.querySelector('#speech-clear').hidden=!config.has_key
    showFormat()
  }
  display(config)
  fields.url.oninput=fields.header.onchange=()=>{fields.token.value=''}
  fields.provider.onchange=()=>{
    const eleven=fields.provider.value==='elevenlabs'
    fields.header.value=eleven?'xi-api-key':'Authorization'
    fields.model.value=eleven?'eleven_multilingual_v2':'tts-1'
    fields.voice.value=eleven?'':'alloy'
    fields.url.value=eleven?'https://api.elevenlabs.io/v1/text-to-speech':''
    fields.token.value=''
    showFormat()
  }
  fields.clear_token.onchange=()=>{
    fields.token.disabled=fields.clear_token.checked
    fields.token.value=''
  }
  form.onsubmit=async e=>{
    e.preventDefault()
    const test=e.submitter?.value==='test'
    const {profile,native,style}=localSettings()
    const payload={profile,native,style,enabled:fields.enabled.checked,clear_token:fields.clear_token.checked}
    for(const k of ['url','provider','model','voice','header','token'])payload[k]=fields[k].value.trim()
    if(payload.enabled&&!payload.url){advanced.open=true;fields.url.focus();return toast('Indica la dirección de la API de voz.')}
    const changed=['url','header','provider'].some(k=>config[k]!==payload[k])
    if(payload.enabled&&(changed||!config.enabled)){
      let host
      try{host=new URL(payload.url).host}catch{return toast('Revisa la URL de voz.')}
      if(!await ask('¿Activar la voz por API?',host+' recibirá el texto de cada lectura, que puede contener información personal. Este servicio puede tener coste.','Activar'))return
    }
    const buttons=form.querySelectorAll('button')
    buttons.forEach(b=>b.disabled=true)
    status.textContent='Guardando…'
    try{
      stopSpeech()
      display(await api('speech/save',payload))
      status.textContent='Voz guardada.'
      if(test){
        status.textContent='Probando la voz…'
        const used=await readSpeech('Hola, soy '+system.agent_name+'. Así sonará mi voz.',config)
        status.textContent=used==='api'?'La API reprodujo la prueba.':!used?'Prueba detenida.':
          config.enabled?'Falló la API. Se usó la voz local.':used==='neural'?'Voz neuronal disponible.':
          config.profile==='system'?'Voz local disponible.':'Se usó la voz del sistema.'
      }
    }catch(error){status.textContent=error.message;fail(error)}
    finally{fields.token.value='';buttons.forEach(b=>b.disabled=false)}
  }
}
