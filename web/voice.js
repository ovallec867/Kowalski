'use strict'
let voiceMode=false, recording=false, processing=false, stopCapture, consent=false, voiceRun=0
const statusVoice=$('#voice-status')
function soundIcon(){
  const b=$('#sound')
  b.innerHTML=icon(sayReplies?'volume-2':'volume-x')
  b.title=sayReplies?'Desactivar lectura en voz alta':'Activar lectura en voz alta'
  b.setAttribute('aria-label',b.title)
}
soundIcon()
$('#sound').onclick=()=>{
  sayReplies=!sayReplies
  if(!sayReplies)stopSpeech()
  localStorage.setItem('speak',sayReplies?'yes':'no')
  soundIcon()
}
async function speak(text){
  const run=voiceRun
  try{
    if(await readSpeech(text)){
      setTimeout(()=>{if(voiceMode&&run===voiceRun&&!busy)listen()},400)
    }
  }catch(error){endVoiceMode();fail(error)}
}
function endVoiceMode(){
  voiceMode=false
  voiceRun++
  stopCapture?.()
  $('#voice').classList.remove('listening')
  $('#voice span').textContent='Modo voz'
  $('#voice').title='Conversación por voz'
  $('#voice').setAttribute('aria-label','Modo voz')
}
function updateMic(on){
  recording=on
  document.body.classList.toggle('recording',on)
  $('#mic').classList.toggle('listening',on)
  $('#mic').innerHTML=icon(on?'square':'mic')
  $('#mic').title=on?'Terminar dictado':'Dictar un mensaje'
  $('#mic').setAttribute('aria-label',$('#mic').title)
  statusVoice.textContent=on?'Escuchando…':''
}
function browserSpeech(){
  return new Promise((resolve,reject)=>{
    const Rec=window.SpeechRecognition||window.webkitSpeechRecognition
    if(!Rec)return reject(Error('Este navegador no permite dictar. En Ajustes → Dictado y vídeo puedes instalar el dictado local.'))
    const rec=new Rec()
    rec.lang='es-CO'
    rec.onresult=e=>resolve(e.results[0][0].transcript)
    rec.onerror=e=>reject(Error(e.error==='no-speech'?'No te escuché. Acércate al micrófono e inténtalo de nuevo.':
      e.error==='not-allowed'?'Permite el micrófono en los ajustes del sitio y vuelve a intentarlo.':
      'No pude dictar. Prueba el dictado local en Ajustes → Dictado y vídeo.'))
    rec.onend=()=>resolve('')
    stopCapture=()=>rec.stop()
    rec.start()
  })
}
async function localSpeech(run){
  const stream=await navigator.mediaDevices.getUserMedia({audio:true})
  let ctx
  try{
    if(run!==voiceRun)return ''
    ctx=new AudioContext({sampleRate:16000})
    await ctx.resume()
    const src=ctx.createMediaStreamSource(stream)
    const node=ctx.createScriptProcessor(2048,1,1)
    const pcm=new Int16Array(16000*45)
    let count=0, last=0
    await new Promise(resolve=>{
      stopCapture=resolve
      const timeout=setTimeout(resolve,45000)
      node.onaudioprocess=e=>{
        const chunk=e.inputBuffer.getChannelData(0)
        let energy=0
        for(const v of chunk){
          if(count>=pcm.length)break
          energy+=v*v
          pcm[count++]=Math.max(-32768,Math.min(32767,v*32768))
        }
        if(Math.sqrt(energy/chunk.length)>.018)last=count
        if(count>=pcm.length||last&&count-last>18000||!last&&count>160000){
          clearTimeout(timeout);resolve()
        }
      }
      src.connect(node);node.connect(ctx.destination)
    })
    if(run!==voiceRun||count<4000)return ''
    const bytes=new Uint8Array(pcm.buffer,0,count*2)
    let binary=''
    for(let i=0;i<bytes.length;i+=16384)binary+=String.fromCharCode(...bytes.subarray(i,i+16384))
    return btoa(binary)
  }finally{
    stream.getTracks().forEach(t=>t.stop())
    await ctx?.close()
  }
}
async function listen(field=null,feedback=null,transcriptOnly=false){
  if(recording){stopCapture?.();return}
  if(!system||processing||busy)return
  const run=voiceRun
  if(!system.voice&&!consent){
    consent=await ask('Dictado del navegador','El navegador puede enviar audio a su proveedor. Puedes instalar el dictado local en Ajustes → Dictado y vídeo para hablar sin conexión.','Usar navegador')
    if(run!==voiceRun)return
    if(!consent){endVoiceMode();return}
  }
  stopSpeech()
  processing=true;updateMic(true)
  feedback?.('Escuchando…')
  try{
    let text
    if(system.voice){
      const audio=await localSpeech(run)
      if(audio){
        updateMic(false)
        statusVoice.textContent='Transcribiendo…'
        feedback?.('Transcribiendo…')
        text=(await api('voice',{audio})).text
      }
    }else text=await browserSpeech()
    if(run!==voiceRun)return
    if(!text){endVoiceMode();return}
    if(transcriptOnly)return text
    if(field){
      if(!field.isConnected||!field.closest('dialog[open]'))return
      const next=(field.value+' '+text).trim()
      if(next.length>field.maxLength)throw Error('El texto es demasiado largo. Dicta una frase más corta.')
      field.value=next
      field.focus()
      return
    }
    const hasDraft=!!(input.value.trim()||attachment)
    draft((input.value+' '+text).trim())
    if(voiceMode&&hasDraft){
      endVoiceMode()
      toast('Revisa el borrador antes de enviarlo.')
    }else if(voiceMode)send(true)
  }catch(e){
    if(run!==voiceRun)return
    endVoiceMode()
    const message=e.name==='NotAllowedError'?'Permite el micrófono en los ajustes del sitio y vuelve a intentarlo.':e.message
    if(field||transcriptOnly)throw Error(message)
    toast(message)
  }
  finally{stopCapture=null;processing=false;updateMic(false)}
}
$('#mic').onclick=()=>listen()
$('#voice').onclick=$('#orb').onclick=async()=>{
  if(voiceMode){
    endVoiceMode();stopSpeech();return
  }
  if(!system||processing||busy)return
  if(input.value.trim()||attachment){toast('Envía o retira tu borrador antes de activar el modo voz.');return}
  const music=Island.handsFree()?'Tus pedidos de música se enviarán a YouTube sin otro clic. ':''
  if(!await ask('Conversar con Mark','Cada pausa envía tu mensaje. Las tareas y notas se guardan al dictarlas. '+music+'Las acciones del equipo requieren confirmación. Pulsa Salir o Esc para terminar.','Empezar'))return
  navigate('chat')
  voiceMode=true
  $('#voice').classList.add('listening')
  $('#voice span').textContent='Salir'
  $('#voice').title='Salir del modo voz'
  $('#voice').setAttribute('aria-label','Salir del modo voz')
  listen()
}
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){endVoiceMode();stopSpeech()}
})
document.addEventListener('visibilitychange',()=>{if(document.hidden&&!window.documentPictureInPicture?.window){endVoiceMode();stopSpeech()}})

// La ventana flotante no recibe la clave. Refleja el turno o controla el reproductor activo.
const floatButton=$('#float')
floatButton.hidden=!window.documentPictureInPicture
floatButton.onclick=async()=>{
  try{
    const pip=window.documentPictureInPicture
    if(pip.window){pip.window.close();return}
    const win=await pip.requestWindow({width:360,height:155})
    const doc=win.document
    doc.title='Mark'
    doc.body.innerHTML='<style>*{box-sizing:border-box}body{margin:0;font:14px system-ui;color:white;background:#1d1a32;padding:14px}header{display:flex;align-items:center;gap:8px}img{width:26px}b{flex:1}button{font:inherit;font-size:12px;color:white;background:#6643df;padding:8px 12px;border:0;border-radius:25px;cursor:pointer}p{margin:10px 0;line-height:1.45;word-break:break-word;color:#ece7ff}</style><header><img alt="" src="mark.svg"><b>Mark</b><button id="stop">Detener voz</button><button id="back">Volver</button></header><p></p>'
    doc.querySelector('#stop').onclick=()=>{endVoiceMode();stopSpeech()}
    doc.querySelector('#back').onclick=()=>{window.focus();win.close()}
    const reflectMusic=Island.floatingControls(doc)
    function reflect(){
      doc.querySelector('#stop').hidden=!(voiceMode||recording||releaseSpeech||window.speechSynthesis?.speaking)
      if(reflectMusic())return
      const last=active?.at(-1)
      const label=last?.confirm?'Confirma en la ventana principal · ':''
      const info=busy?'Estoy trabajando…':statusVoice.textContent||label+(last?.content||'Activa el modo voz en la ventana principal para hablar mientras trabajas.')
      doc.querySelector('p').textContent=info.slice(0,180)+(info.length>180?'…':'')
    }
    reflect()
    const interval=setInterval(reflect,250)
    win.onpagehide=()=>{clearInterval(interval);if(document.hidden){endVoiceMode();stopSpeech()}}
  }catch{toast('Este navegador no permite abrir el panel flotante.')}
}
