'use strict'

const TaskAlerts=(()=>{
  let checking=false,timeout,lastError='',lastMinute=0
  const storageKey='mark-task-notifications'
  function enabled(){
    return window.Notification?.permission==='granted'&&localStorage.getItem(storageKey)==='yes'
  }
  function controls(){
    return '<div class="task-notices"><button data-alerts aria-pressed="'+enabled()+'">'+icon('bell')+(enabled()?'Avisos del sistema activos':'Activar avisos del sistema')+'</button><small>Mantén Mark abierto para recibir recordatorios.</small></div>'
  }
  async function request(){
    if(enabled())localStorage.removeItem(storageKey)
    else{
      if(!window.Notification||!Notification.requestPermission)return toast('Este navegador solo admite los avisos dentro de Mark.')
      try{
        if(await Notification.requestPermission()!=='granted')return toast('El navegador no autorizó las notificaciones. Seguirás viendo los avisos en Mark.')
        localStorage.setItem(storageKey,'yes')
      }catch{return toast('No pude activar notificaciones en este navegador.')}
    }
    TaskUI.render()
  }
  function announce(t,key){
    const el=document.createElement('div')
    el.className='task-notice'
    el.setAttribute('role','status')
    el.innerHTML='<i class="lilac">'+icon('bell')+'</i><button></button><button title="Descartar">'+icon('x')+'</button>'
    const open=el.querySelector('button')
    open.textContent=t.text
    open.onclick=()=>{
      const current=data.tasks.find(row=>row.id===t.id)
      if(current){navigate('tasks');openTaskDetails(current)}
      el.remove()
    }
    el.lastChild.onclick=()=>el.remove()
    let stack=$('#task-notice-stack')
    if(!stack){
      stack=document.createElement('div')
      stack.id='task-notice-stack'
      document.body.append(stack)
    }
    stack.append(el)
    if(enabled()){
      try{
        const notice=new Notification('Kowalski · Recordatorio',{body:t.text,tag:key})
        notice.onclick=()=>{window.focus();open.click();notice.close()}
      }catch{toast('El navegador solo permite avisos dentro de Mark.')}
    }
  }
  function schedule(){
    clearTimeout(timeout)
    let next=Infinity
    const now=Date.now()
    for(const t of data.tasks){
      if(!TaskUI.pending(t)||!t.reminder)continue
      const time=Date.parse(t.reminder)
      if(time>now){next=Math.min(next,time);continue}
      const key='kw-alert-'+t.id
      if(localStorage.getItem(key)===t.reminder)continue
      localStorage.setItem(key,t.reminder)
      announce(t,key)
    }
    if(Number.isFinite(next))timeout=setTimeout(schedule,Math.max(20,Math.min(next-now,2147483000)))
  }
  async function poll(){
    if(!data||checking||TaskUI.isEditing())return
    checking=true
    const previous=data
    try{
      const state=await api('tasks/watch',{stamp:data.task_stamp,vault:data.config.vault})
      if(data!==previous||TaskUI.isEditing())return
      const minute=Math.floor(Date.now()/60000)
      const refresh=!state.unchanged||minute!==lastMinute
      if(!state.unchanged)setState(state)
      if(refresh&&view==='tasks')TaskUI.render()
      lastMinute=minute
      lastError=''
    }catch(e){
      if(e.message!==lastError)fail(e)
      lastError=e.message
    }finally{checking=false}
  }
  setInterval(poll,5000)
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)poll()})
  return {poll,request,controls,schedule}
})()
