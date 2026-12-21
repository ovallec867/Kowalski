'use strict'

// Este documento solo recibe el identificador del vídeo y órdenes de reproducción.
;(()=>{
  const origin=document.documentElement.dataset.parent
  if(parent===window||!origin)return
  const send=message=>parent.postMessage(message,origin)
  const states={0:'ended',1:'playing',2:'paused',3:'loading',5:'waiting'}
  let player,requested=false,ready=false,closed=false,state='loading'
  let timeout,poll
  const seconds=value=>Number.isFinite(value)&&value>=0?value:0
  function status(next=state){
    if(closed)return
    state=next
    const video=ready?player.getVideoData?.():null
    send({type:'status',state,
      title:typeof video?.title==='string'?video.title.slice(0,240):'',
      time:ready?seconds(player.getCurrentTime?.()):0,
      duration:ready?seconds(player.getDuration?.()):0,
      volume:ready&&!player.isMuted?.()?Math.min(100,seconds(player.getVolume?.())):0})
  }
  function destroy(){
    closed=true
    clearTimeout(timeout)
    clearInterval(poll)
    player?.destroy?.()
  }
  function fail(){
    if(closed)return
    ready=false
    status('error')
    destroy()
  }
  function load(videoId,start){
    requested=true
    status('loading')
    timeout=setTimeout(fail,15000)
    window.onYouTubeIframeAPIReady=()=>{
      if(closed)return
      try{
        player=new YT.Player('player',{
          host:'https://www.youtube-nocookie.com',
          videoId,width:'100%',height:'100%',
          playerVars:{origin:location.origin,autoplay:1,controls:1,playsinline:1,hl:'es',start},
          events:{
            onReady(event){
              if(closed)return
              clearTimeout(timeout)
              player=event.target
              ready=true
              status(states[player.getPlayerState?.()]||'waiting')
              if(state!=='playing')player.playVideo()
              poll=setInterval(()=>{if(state==='playing')status()},500)
            },
            onStateChange(event){status(states[event.data]||'waiting')},
            onError:fail,
            onAutoplayBlocked(){status('blocked')}
          }
        })
      }catch{fail()}
    }
    const script=document.createElement('script')
    script.src='https://www.youtube.com/iframe_api'
    script.onerror=fail
    document.head.append(script)
  }
  function control(command,value){
    const time=seconds(player.getCurrentTime())
    const duration=seconds(player.getDuration())
    const seek=t=>player.seekTo(Math.max(0,Math.min(t,duration||t)),true)
    switch(command){
      case 'play':player.playVideo();break
      case 'pause':player.pauseVideo();break
      case 'back':seek(time-10);break
      case 'forward':seek(time+10);break
      case 'seek':if(Number.isFinite(value)&&duration)seek(value);else return;break
      case 'up':
      case 'down':{
        const volume=player.isMuted?.()?0:seconds(player.getVolume())
        if(command==='up')player.unMute?.()
        player.setVolume(Math.max(0,Math.min(100,volume+(command==='up'?10:-10))))
        break
      }
      default:return
    }
    setTimeout(()=>status(),200)
  }
  window.addEventListener('message',event=>{
    if(closed||event.origin!==origin||event.source!==parent)return
    const data=event.data
    if(!data||typeof data!=='object')return
    if(data.type==='load'&&!requested){
      const {videoId,start=0}=data
      if(typeof videoId==='string'&&/^[a-zA-Z0-9_-]{11}$/.test(videoId)&&
         Number.isSafeInteger(start)&&start>=0)load(videoId,start)
    }else if(data.type==='control'&&ready){
      try{control(data.command,data.value)}catch{fail()}
    }
  })
  window.addEventListener('pagehide',destroy,{once:true})
  send({type:'ready'})
})()
