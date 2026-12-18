'use strict'

// Un solo turno de lectura, incluso si la API tarda más que el siguiente mensaje.
let speechTurn=0, releaseSpeech=null
function stopSpeech(){
  speechTurn++
  releaseSpeech?.()
  window.speechSynthesis?.cancel()
}
function playVoiceFile(result){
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
    player.play().catch(e=>finish(false,e))
  })
}
async function playLocalVoice(text,turn){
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
  const local=synth.getVoices().filter(v=>v.localService&&/^es([-_]|$)/i.test(v.lang))
  if(!local.length)throw Error('Instala una voz local en español en tu equipo para leer sin conexión.')
  return new Promise((resolve,reject)=>{
    const message=new SpeechSynthesisUtterance(text)
    message.voice=local.find(v=>v.lang==='es-CO')||local[0]
    message.lang=message.voice.lang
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
    synth.speak(message)
  })
}
async function readSpeech(text,config){
  stopSpeech()
  const turn=speechTurn
  const words=text.replace(/[*#`]/g,'').trim().slice(0,1600)
  if(!words)return false
  let failed=false
  try{
    const settings=config||await api('speech')
    if(turn!==speechTurn)return false
    if(settings.enabled){
      const audio=await api('speech/test',{text:words})
      if(turn!==speechTurn)return false
      return await playVoiceFile(audio)?'api':false
    }
  }catch{
    if(turn!==speechTurn)return false
    failed=true
    toast('La API de voz no respondió con audio reproducible. Probaré la voz local.')
  }
  try{
    return await playLocalVoice(words,turn)?'local':false
  }catch(error){
    if(turn!==speechTurn)return false
    if(failed)throw Error('La API de voz falló y no hay una voz local disponible. Puedes seguir leyendo el texto.')
    throw error
  }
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
    '<b>Lectura de respuestas</b>'+
    '<label class="row"><input type="checkbox" name="enabled">Usar una API de voz</label>'+
    '<small>Sin esta opción, Mark busca una voz local en español. Al activar una API se envía el texto que Mark lee, incluidos avisos y datos personales que aparezcan en él. El servicio podría cobrar.</small>'+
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
    '<label class="row" id="speech-clear"><input type="checkbox" name="clear_token">Eliminar la clave al guardar</label>'+
    '<div class="row"><button class="primary">Guardar voz</button><button class="secondary" id="speech-test" value="test">'+icon('volume-2')+' Guardar y probar</button></div>'+
    '<small role="status" id="speech-status"></small>'
  const fields=form.elements
  const status=form.querySelector('#speech-status')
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
    const payload={enabled:fields.enabled.checked,clear_token:fields.clear_token.checked}
    for(const k of ['url','provider','model','voice','header','token'])payload[k]=fields[k].value.trim()
    if(payload.enabled&&!payload.url){fields.url.focus();return toast('Indica la dirección de la API de voz.')}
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
        status.textContent=used==='api'?'La API reprodujo la prueba.':used==='local'?
          (config.enabled?'Falló la API. Se usó la voz local.':'Voz local disponible.'):'Prueba detenida.'
      }
    }catch(error){status.textContent=error.message;fail(error)}
    finally{fields.token.value='';buttons.forEach(b=>b.disabled=false)}
  }
}
