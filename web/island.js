'use strict'

// El reproductor vive en otro origen. Solo se intercambian el vídeo, su estado y controles.
const Island=(()=>{
  const box=$('#music-dialog'), form=box.querySelector('form'), song=form.elements.song
  const stage=$('#music-stage'), frameBox=$('#music-frame'), seek=$('#music-seek')
  const toggle=$('[data-music=toggle]'), pin=$('#music-pin'), link=$('#music-link')
  const labels={waiting:'Pulsa reproducir',blocked:'Pulsa reproducir en el vídeo',playing:'Reproduciendo',
    paused:'En pausa',loading:'Cargando…',ended:'Finalizado',error:'Vídeo no disponible'}
  let track=null, frame=null, session='', timer, loading, opening=false, syncing=false, dictating=false
  let voiceStage='', micBusy=false, retryTimer, desktopWanted=false, closing=Promise.resolve()
  const handsFree=()=>$('#music-auto').checked
  const cleanSeconds=n=>Number.isFinite(n)&&n>=0&&n<1e9?n:0
  const clock=n=>[Math.floor(n/3600)||null,Math.floor(n/60)%60,Math.floor(n%60)]
    .filter(t=>t!==null).map((t,i)=>i?String(t).padStart(2,'0'):t).join(':')
  const choice=i=>'<div class="choice music-choice"><button class="primary" data-yes="'+i+'" data-playback="island">'+
    icon('headphones')+'Reproducir en la isla</button><button class="secondary" data-yes="'+i+'">Abrir en YouTube '+
    icon('arrow-up-right')+'</button><button data-no="'+i+'">Cancelar</button></div>'

  function open(){
    if(!data||!system||box.open)return
    if(voiceMode||processing)endVoiceMode()
    if(narrow.matches)menu(false)
    box.classList.add('starter')
    box.querySelector('.starter-error').hidden=true
    box.showModal()
  }
  function problem(message){
    const error=box.querySelector('.starter-error')
    error.textContent=message
    error.hidden=false
  }
  $('#music-open').onclick=open
  $('#music-desktop').onclick=()=>{
    box.close()
    if(session)hideDesktop()
    else showDesktop()
  }
  box.querySelector('.starter-close').onclick=()=>box.close()
  box.onclose=()=>{
    if(dictating)endVoiceMode()
    box.classList.remove('starter')
  }
  $('#music-auto').checked=false
  $('#music-auto').onchange=()=>{
    $('#music-open').classList.toggle('hands-free',handsFree())
    if(!handsFree()&&micBusy)endVoiceMode()
  }
  $('#music-sample').onclick=()=>{song.value='El Rey de Vicente Fernández';song.focus()}
  $('#music-dictate').onclick=async()=>{
    if(dictating){stopCapture?.();return}
    if(processing||busy)return problem('Espera a que termine el turno actual.')
    const btn=$('#music-dictate')
    dictating=true
    box.querySelector('.starter-error').hidden=true
    try{await listen(song,stage=>{btn.textContent=stage})}
    catch(error){problem(error.message)}
    finally{dictating=false;btn.textContent='Dictar'}
  }
  form.onsubmit=event=>{
    event.preventDefault()
    if(dictating||busy)return problem('Espera a que termine el turno actual.')
    if(input.value.trim()||attachment)return problem('Conservé tu borrador. Envíalo o retíralo antes de pedir música.')
    const query=song.value.trim()
    if(!query)return problem('Escribe el título de una canción o pega su enlace.')
    const direct=/^(?:https?:\/\/)?(?:(?:(?:www|m|music)\.)?youtube\.com|youtu\.be)\//i.test(query)
    if(!direct&&query.includes('://'))return problem('Usa un enlace de YouTube o el título de una canción.')
    box.close()
    song.value=''
    draft(direct?query:'Pon en YouTube '+query)
    send()
  }

  function paint(){
    $('#music-desktop').disabled=opening
    $('#music-desktop span').textContent=session?'Ocultar isla del escritorio':'Mostrar isla en el escritorio'
    if(!track)return
    const {title,time,duration,state}=track
    const playing=state==='playing',failed=state==='error',unavailable=failed||state==='loading'
    stage.hidden=false
    stage.dataset.state=state
    $('#music-title').textContent=title
    $('#music-title').title=title
    const label=failed&&!track.videoId?'Elige un resultado en YouTube':labels[state]
    if($('#music-state').textContent!==label)$('#music-state').textContent=label
    $('#music-time').textContent=duration?' · '+clock(time)+' / '+clock(duration):''
    if(toggle.dataset.playing!==String(playing)){
      toggle.dataset.playing=String(playing)
      toggle.innerHTML=icon(playing?'pause':'play')
      toggle.title=playing?'Pausar':'Reproducir'
      toggle.setAttribute('aria-label',toggle.title)
    }
    toggle.disabled=unavailable
    $('[data-music=back]').disabled=$('[data-music=forward]').disabled=unavailable||!duration
    seek.disabled=unavailable||!duration
    if(!seek.matches(':active')){
      seek.max=duration||1
      seek.value=time
      seek.setAttribute('aria-valuetext',clock(time))
    }
    seek.style.setProperty('--played',(duration?Math.min(100,100*time/duration):0)+'%')
    frameBox.hidden=failed
    pin.disabled=opening||failed&&!session
    pin.setAttribute('aria-pressed',String(!!session))
    pin.querySelector('span').textContent=opening?'Abriendo…':session?'Ocultar isla':'Mostrar en escritorio'
  }
  function control(command,value){
    if(command==='stop'){stop();return}
    if(command==='show'){showDesktop();return}
    if(command==='hide'){hideDesktop();return}
    if(!frame||track.state==='error')return 'Pídeme una canción para empezar. Prueba «Pon El Rey de Vicente Fernández en YouTube».'
    if(command==='toggle')command=track.state==='playing'?'pause':'play'
    frame.contentWindow.postMessage({type:'control',command,value},track.player)
  }
  function stop(){
    clearTimeout(loading)
    hideDesktop()
    frameBox.replaceChildren()
    frame=null
    track=null
    stage.hidden=true
    delete stage.dataset.state
    $('#music-title').textContent=''
    $('#music-title').title=''
    link.removeAttribute('href')
  }
  function failed(){
    if(!track)return
    clearTimeout(loading)
    frameBox.replaceChildren()
    frame=null
    track.state='error'
    if(!handsFree())hideDesktop()
    paint()
  }
  function receive(result){
    if(result.playbackControl){
      const info=control(result.playbackControl)
      if(info)result.reply=info
      return
    }
    const media=result.media
    if(!media||!/^https:\/\/www\.youtube\.com\/(?:watch\?v=|results\?search_query=)/.test(media.url))return
    clearTimeout(loading)
    frameBox.replaceChildren()
    frame=null
    track={...media,time:0,duration:0,state:'loading'}
    link.href=media.url
    link.firstChild.textContent=media.videoId?'Ver en YouTube ':'Abrir resultados '
    if(!media.videoId||!/^http:\/\/127\.0\.0\.1:\d+$/.test(media.player)||!/^[\w-]{11}$/.test(media.videoId)){
      failed()
      return
    }
    frame=document.createElement('iframe')
    frame.title='Reproductor de YouTube'
    frame.referrerPolicy='no-referrer'
    frame.allow='autoplay; encrypted-media; fullscreen; picture-in-picture'
    frame.sandbox='allow-scripts allow-same-origin allow-presentation allow-popups allow-popups-to-escape-sandbox'
    frame.src=media.player+'/'
    paint()
    frameBox.append(frame)
    loading=setTimeout(failed,19000)
    showDesktop()
  }
  window.addEventListener('message',event=>{
    if(!frame||event.source!==frame.contentWindow||event.origin!==track.player)return
    const msg=event.data
    if(!msg||typeof msg!=='object')return
    if(msg.type==='ready'){
      frame.contentWindow.postMessage({type:'load',videoId:track.videoId,start:track.start},track.player)
    }else if(msg.type==='status'&&Object.hasOwn(labels,msg.state)){
      if(msg.state==='error')return failed()
      if(msg.state!=='loading')clearTimeout(loading)
      if(typeof msg.title==='string'&&msg.title.trim())track.title=msg.title.trim().slice(0,240)
      track.state=msg.state
      track.time=cleanSeconds(msg.time)
      track.duration=cleanSeconds(msg.duration)
      paint()
    }
  })
  stage.querySelectorAll('[data-music]').forEach(b=>b.onclick=()=>control(b.dataset.music))
  seek.onchange=()=>control('seek',Number(seek.value))
  link.onclick=()=>{if(frame)control('pause')}

  // Un clic de la isla escucha una única frase y usa una ruta de solo música.
  async function askFromDesktop(owner){
    if(!handsFree()||!session||owner!==session)return
    if(micBusy){if(recording)stopCapture?.();return}
    if(processing||voiceMode||busy||document.querySelector('dialog[open]'))return
    clearTimeout(retryTimer)
    micBusy=true
    const valid=()=>owner===session&&handsFree()
    try{
      voiceStage='authorize'
      const text=await listen(null,()=>{voiceStage='listening'},true)
      if(!valid()||!text)return
      voiceStage='working'
      const result=await api('chat',{text,musicOnly:true})
      if(!valid())return
      if(result.playbackControl){
        const message=control(result.playbackControl)
        if(message)toast(message)
      }else if(result.mediaChoice&&result.operation==='youtube'&&result.confirm){
        const answer=await api('decide',{id:result.confirm,approve:true,playback:'island'})
        if(valid())receive(answer)
      }
    }catch(error){
      if(valid()){
        toast(error.message)
        voiceStage='retry'
        retryTimer=setTimeout(()=>{voiceStage=''},3600)
      }
    }finally{
      micBusy=false
      if(voiceStage!=='retry')voiceStage=''
    }
  }
  function desktopStatus(){
    if(voiceStage||!track){
      const now=new Date().toLocaleTimeString('es',{hour:'2-digit',minute:'2-digit'})
      return {title:system.agent_name+'  ·  '+now,state:voiceStage||'idle',time:0,duration:0}
    }
    const {title,state,time,duration}=track
    return {title,state,time,duration}
  }
  function disconnected(){
    if(micBusy)endVoiceMode()
    session=''
    desktopWanted=false
    paint()
  }
  // La sesión de escritorio nunca se guarda en el historial ni se entrega a YouTube.
  async function heartbeat(){
    if(!session||syncing)return
    const owner=session, current=track
    syncing=true
    try{
      const result=await api('island',{op:'sync',session:owner,...desktopStatus(),mic:handsFree()})
      if(owner!==session)return
      if(result.closed){disconnected();return}
      if(current===track)for(const event of result.events){
        if(event==='mic')askFromDesktop(owner)
        else control(event)
      }
    }catch{
      if(owner===session){
        hideDesktop()
        toast('Perdí la conexión con la isla. Puedes volver a abrirla.')
      }
    }finally{
      syncing=false
      if(session)timer=setTimeout(heartbeat,400)
    }
  }
  async function showDesktop(){
    desktopWanted=true
    if(session||opening)return
    opening=true
    paint()
    try{
      // Al cambiar de canción de inmediato, no compitas con el cierre anterior de Tk.
      await closing
      if(!desktopWanted)return
      const opened=await api('island',{op:'open'})
      session=opened.session
      if(!desktopWanted)hideDesktop()
      else heartbeat()
    }catch(error){
      if(desktopWanted)toast(track&&window.documentPictureInPicture?
        'No pude abrir la isla de escritorio. Prueba «Ventana flotante» en la barra superior.':error.message)
    }
    finally{opening=false;paint()}
  }
  function hideDesktop(){
    clearTimeout(timer)
    if(session)closing=api('island',{op:'close',session}).catch(()=>{})
    disconnected()
  }
  pin.onclick=()=>session?hideDesktop():showDesktop()
  window.addEventListener('pagehide',stop)
  function floatingControls(doc){
    const controls=doc.createElement('div')
    const title=doc.querySelector('p')
    controls.style.cssText='display:flex;gap:6px;justify-content:center'
    for(const [id,label] of [['back','−10 s'],['toggle','Reproducir'],['forward','+10 s']]){
      const button=doc.createElement('button')
      button.textContent=label
      button.onclick=()=>control(id)
      controls.append(button)
    }
    doc.body.append(controls)
    return ()=>{
      const enabled=!!frame&&!busy&&!voiceMode&&!recording
      controls.style.display=enabled?'flex':'none'
      title.style.cssText=enabled?'overflow:hidden;text-overflow:ellipsis;white-space:nowrap':''
      if(enabled){
        title.textContent=clock(track.time)+' · '+track.title
        controls.children[1].textContent=track.state==='playing'?'Pausar':'Reproducir'
      }
      return enabled
    }
  }
  return {choice,open,receive,handsFree,floatingControls}
})()
