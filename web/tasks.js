'use strict'

// Los filtros se conservan entre vistas. Los datos proceden siempre de la bóveda.
const TaskUI = (() => {
  const states=['Pendiente','En progreso','En espera','Completada','Cancelada']
  const priorities=['Urgente','Alta','Media','Baja']
  const modes=['Lista','Kanban','Calendario','Tabla']
  const folders=['Bandeja de entrada','Hoy','Próximas','Esta semana','Todas las tareas','Completadas','Archivadas']
  const symbols=['folder','sun','calendar-days','calendar-check','list-checks','circle-check','archive']
  const pad=n=>String(n).padStart(2,'0')
  const iso=d=>[d.getFullYear(),pad(d.getMonth()+1),pad(d.getDate())].join('-')
  const date=s=>new Date(s+'T12:00:00')
  const shift=(d,n)=>new Date(d.getFullYear(),d.getMonth(),d.getDate()+n,12)
  const startWeek=d=>shift(d,-((d.getDay()+6)%7))
  const format=(d,opts={day:'numeric',month:'short'})=>d.toLocaleDateString('es',opts)
  const fold=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
  const pending=t=>!t.archived&&!t.done&&t.status!=='Cancelada'
  const pct=items=>items.length?Math.round(100*items.filter(t=>t.done).length/items.length):0
  const due=t=>t.due||t.start
  const overdue=(t,now)=>pending(t)&&t.due&&dateTime(t.due,t.time||'23:59')<now
  const dateTime=(day,time)=>new Date(day+'T'+time+':59.999')
  let selection=4,mode='Lista',project='',query='',status='',priority='',tag='',vault='',cal='Mensual'
  let cursor=new Date(),writing=false,drag=null,expanded=false
  const reset=()=>{project=query=status=priority=tag=''}
  function collections(now){
    const today=iso(now),week=startWeek(now),first=iso(week),last=iso(shift(week,6))
    const all=data.tasks.filter(t=>!t.archived)
    const open=all.filter(pending)
    const weekTasks=all.filter(t=>t.status!=='Cancelada'&&due(t)>=first&&due(t)<=last)
    const groups=[
      open.filter(t=>!t.project),open.filter(t=>due(t)===today),
      open.filter(t=>due(t)>today).sort((a,b)=>due(a).localeCompare(due(b))),
      weekTasks.filter(pending),all,all.filter(t=>t.done),data.tasks.filter(t=>t.archived)
    ]
    const projects=new Map()
    for(const task of all){
      if(!task.project)continue
      if(!projects.has(task.project))projects.set(task.project,[])
      projects.get(task.project).push(task)
    }
    return {groups,projects,all,open,weekTasks}
  }
  function stats(now,{groups,all,open,weekTasks}){
    const weekly=pct(weekTasks),greeting=now.getHours()<12?'Buenos días':now.getHours()<19?'Buenas tardes':'Buenas noches'
    const metrics=[
      ['Total',all.length,'list-checks','lilac',4],['Completadas',groups[5].length,'circle-check','mint',5],
      ['Pendientes',open.length,'clock','peach','open'],['Atrasadas',open.filter(t=>overdue(t,now)).length,'bell','rose','late'],
      ['Hoy',groups[1].length,'sun','blue',1],['Productividad',pct(all.filter(t=>t.status!=='Cancelada'))+'%','target','lilac',4]
    ]
    return '<div class="task-heading"><div><small>'+greeting+' · '+format(now,{weekday:'long',day:'numeric',month:'long'})+'</small><h2>Tareas</h2></div>'+
      '<button class="primary" data-new="full">'+icon('plus')+'Nueva tarea</button></div>'+
      '<div class="metrics">'+metrics.map(([label,value,symbol,color,key])=>
        '<button data-folder="'+key+'" title="'+(label==='Productividad'?'Completadas sobre el total sin canceladas ni archivadas':label)+'">'+
        '<i class="'+color+'">'+icon(symbol)+'</i><b>'+value+'</b><small>'+label+'</small></button>').join('')+'</div>'+
      '<div class="weekly" title="Tareas con límite o inicio esta semana, salvo archivadas y canceladas">'+
      '<span>Progreso semanal</span><progress value="'+weekly+'" max="100"></progress><span>'+weekTasks.filter(t=>t.done).length+' de '+weekTasks.length+' · <b>'+weekly+'%</b></span></div>'
  }
  function sidebar({groups,projects}){
    return '<div class="task-folders">'+folders.map((name,i)=>
      '<button data-folder="'+i+'" aria-pressed="'+(i===selection&&!project)+'">'+icon(symbols[i])+name+'<small>'+groups[i].length+'</small></button>').join('')+
      '<h3>Proyectos</h3>'+([...projects].map(([key,items])=>{
        const ratio=pct(items.filter(t=>t.status!=='Cancelada'))
        return '<button class="project" aria-pressed="'+(project===key)+'" data-project="'+esc(key)+'"><span>'+esc(key)+'</span><small>'+ratio+'%</small><progress value="'+ratio+'" max="100"></progress></button>'
      }).join('')||'<small>Asigna un proyecto al crear una tarea.</small>')+'</div>'
  }
  const tagOptions=()=>[...new Set(data.tasks.flatMap(t=>t.tags))].sort()
  function select(name,label,options,value){
    return '<select aria-label="'+label+'" data-filter="'+name+'"><option value="">'+label+'</option>'+options.map(v=>'<option '+(value===v?'selected':'')+'>'+esc(v)+'</option>').join('')+'</select>'
  }
  function controls(){
    const label=project||folders[selection]||(selection==='late'?'Atrasadas':'Pendientes')
    return '<div class="task-bar"><h3>'+esc(label)+'</h3><div class="task-modes">'+modes.map(m=>'<button aria-pressed="'+(m===mode)+'" data-mode="'+m+'">'+m+'</button>').join('')+'</div></div>'+
      '<div class="task-filters"><input type="search" placeholder="Buscar tareas…" aria-label="Buscar tareas" value="'+esc(query)+'" id="task-search">'+
      select('status','Estado',states,status)+select('priority','Prioridad',priorities,priority)+select('tag','Etiqueta',tagOptions(),tag)+
      '<button data-reset title="Limpiar filtros">'+icon('rotate-ccw')+'</button></div>'
  }
  function filtered(now,c){
    const source=project?c.projects.get(project)||[]:selection==='open'?c.open:selection==='late'?c.open.filter(t=>overdue(t,now)):c.groups[selection]
    const q=fold(query.trim())
    return source.filter(t=>(!status||t.status===status)&&(!priority||t.priority===priority)&&(!tag||t.tags.includes(tag))&&
      (!q||fold([t.text,t.description,t.project,...t.tags,...t.subtasks.map(s=>s.text)].join(' ')).includes(q)))
  }
  function timerPanel(){
    return '<details class="task-timers"><summary>'+icon('timer')+' Temporizadores · '+data.timers.length+'</summary><p>Mantén Mark abierto para recibir avisos.</p>'+
      '<button class="secondary" data-timer="25">Concentración · 25 min</button> <button class="secondary" data-timer="5">Descanso · 5 min</button>'+
      data.timers.map(t=>'<div class="item"><span>'+esc(t.label)+'</span><b id="t'+esc(t.id)+'"></b><button title="Descartar" data-stop="'+esc(t.id)+'">'+icon('x')+'</button></div>').join('')+'</details>'
  }
  function chip(t,key){
    const value=t[key],i=key==='status'?states.indexOf(value):priorities.indexOf(value)
    return '<span class="task-badge '+key+'-'+i+'">'+esc(value)+'</span>'
  }
  function deadline(t){
    if(!due(t))return ''
    return '<small class="'+(overdue(t,new Date())?'is-late':'')+'">'+(t.due?'':'Inicio ')+
      format(date(due(t)))+' '+esc(t.time)+(t.reminder?' · '+icon('bell'):'')+'</small>'
  }
  function titleButton(t){
    const sub=t.subtasks.length?' · '+t.subtasks.filter(s=>s.done).length+'/'+t.subtasks.length:''
    return '<button class="task-name" data-details="'+esc(t.id)+'"><span class="'+(t.done?'done':'')+'">'+esc(t.text)+'</span>'+
      '<small>'+esc([t.project,...t.tags.map(s=>'#'+s)].filter(Boolean).join(' · '))+sub+'</small></button>'
  }
  const edit=t=>'<button class="task-edit" title="Editar tarea" data-edit="'+esc(t.id)+'">'+icon('pencil-line')+'</button>'
  function list(items,simple=false){
    return items.map(t=>'<div class="task-line"><input aria-label="'+(t.done?'Reabrir ':'Completar ')+esc(t.text)+'" type="checkbox" data-toggle="'+esc(t.id)+'" '+(t.done?'checked':'')+'>'+
      titleButton(t)+deadline(t)+(simple?(t.priority==='Urgente'?chip(t,'priority'):''):chip(t,'priority')+chip(t,'status'))+edit(t)+'</div>').join('')
  }
  function daily(now,{open,groups:folders}){
    const completed=folders[5].sort((a,b)=>b.completed.localeCompare(a.completed))
    const today=iso(now),groups=[[],[],[],[]]
    for(const t of open){
      const day=due(t)
      // Una fecha de inicio anterior, por sí sola, no implica retraso.
      if(overdue(t,now))groups[1].push(t)
      else if(day===today)groups[0].push(t)
      else if(day>today)groups[2].push(t)
      else groups[3].push(t)
    }
    const order=t=>due(t)+(t.time||'24:00')
    const section=(label,symbol,tone,items)=>{
      items.sort((a,b)=>order(a).localeCompare(order(b)))
      return '<section class="day-section"><h3><i class="'+tone+'">'+icon(symbol)+'</i>'+label+'<small>'+items.length+'</small></h3>'+
        (items.length?list(items,true):'<small>No tienes tareas pendientes para hoy.</small>')+'</section>'
    }
    return '<div class="task-heading"><div><small>'+format(now,{weekday:'long',day:'numeric',month:'long'})+'</small><h2>Tareas</h2></div>'+
      '<button class="primary" data-launch="task">'+icon('plus')+'Nueva tarea</button></div>'+
      '<div class="task-bar"><span>'+(open.length===1?'1 tarea pendiente':open.length+' tareas pendientes')+'</span>'+
      '<button data-task-layout="full">'+icon('layout-grid')+'Vista completa</button></div>'+
      (open.length?[
        ['Hoy','sun','lilac'],['Atrasadas','clock','rose'],['Próximas','calendar-days','blue'],['Sin fecha límite','folder','peach']
      ].map(([label,symbol,tone],i)=>i&&!groups[i].length?'':section(label,symbol,tone,groups[i])).join(''):
        '<section class="day-section task-empty"><i class="mint">'+icon('circle-check')+'</i><b>Todo al día</b>'+
        '<small>Usa «Nueva tarea» o dile a Mark «Anota como tarea comprar fruta mañana».</small></section>')+
      (completed.length?'<details class="day-section day-done" '+($('.day-done')?.open?'open':'')+'>'+
        '<summary>Completadas · '+completed.length+'</summary>'+list(completed,true)+'</details>':'')+
      TaskAlerts.controls()+timerPanel()
  }
  function table(items){
    return '<div class="task-scroll"><table><thead><tr><th>Tarea</th><th>Inicio</th><th>Límite</th><th>Prioridad</th><th>Estado</th><th></th></tr></thead><tbody>'+
      items.map(t=>'<tr><td>'+titleButton(t)+'</td><td>'+esc(t.start||'—')+'</td><td>'+esc(t.due||'—')+' '+esc(t.time)+'</td><td>'+chip(t,'priority')+'</td><td>'+chip(t,'status')+'</td><td>'+edit(t)+'</td></tr>').join('')+'</tbody></table></div>'
  }
  function board(items){
    return '<div class="kanban task-scroll">'+states.map((s,i)=>{
      const col=items.filter(t=>t.status===s)
      return '<div class="task-column" data-column="'+s+'"><div>'+chip({status:s},'status')+' <small>'+col.length+'</small></div>'+
        col.map(t=>'<div class="kanban-card" draggable="true" data-drag="'+t.id+'">'+titleButton(t)+'<div>'+chip(t,'priority')+deadline(t)+'</div>'+
        '<select data-move="'+t.id+'" aria-label="Estado de '+esc(t.text)+'">'+states.map(v=>'<option '+(v===s?'selected':'')+'>'+v+'</option>').join('')+'</select></div>').join('')+
        '<button data-new="full" data-status="'+s+'">'+icon('plus')+' Añadir</button></div>'
    }).join('')+'</div>'
  }
  function calendar(items){
    const month=cal==='Mensual',daily=cal==='Diario'
    const first=month?startWeek(new Date(cursor.getFullYear(),cursor.getMonth(),1)):daily?cursor:startWeek(cursor)
    const last=month?shift(startWeek(new Date(cursor.getFullYear(),cursor.getMonth()+1,0)),6):shift(first,daily?0:6)
    const label=month?format(cursor,{month:'long',year:'numeric'}):daily?format(cursor,{day:'numeric',month:'long',year:'numeric'}):format(first)+' – '+format(last,{day:'numeric',month:'short',year:'numeric'})
    let days=''
    const today=iso(new Date()),schedule=new Map()
    for(const t of items){
      const day=due(t)
      if(!schedule.has(day))schedule.set(day,[])
      schedule.get(day).push(t)
    }
    for(let d=first;iso(d)<=iso(last);d=shift(d,1)){
      const key=iso(d)
      const entries=(schedule.get(key)||[]).sort((a,b)=>a.time.localeCompare(b.time))
      days+='<div class="calendar-cell '+(month&&cursor.getMonth()!==d.getMonth()?'adjacent ':'')+(today===key?'current':'')+'">'+
        '<button data-day="'+key+'" title="Nueva tarea el '+key+'">'+format(d,{weekday:'short',day:'numeric'})+'</button>'+
        (daily?list(entries):entries.map(t=>'<button title="'+esc(t.text)+'" class="calendar-task status-'+states.indexOf(t.status)+'" data-details="'+t.id+'">'+esc(t.time+' '+t.text)+'</button>').join(''))+'</div>'
    }
    return '<div class="task-bar calendar-bar"><button title="Anterior" data-offset="-1">'+icon('arrow-left')+'</button><b>'+label+'</b><button title="Siguiente" data-offset="1">'+icon('arrow-right')+'</button>'+
      '<button data-offset="0">Hoy</button>'+select('calendar','Periodo',['Diario','Semanal','Mensual'],cal).replace('<option value="">Periodo</option>','')+'</div>'+
      '<div class="task-scroll"><div class="task-calendar '+(daily?'daily':'')+'">'+days+'</div></div>'+
      (schedule.get('')?.length?'<h3>Sin fecha</h3>'+list(schedule.get('')):'')
  }
  function results(){
    const el=$('#task-results')
    if(!el)return
    const now=new Date(),items=filtered(now,collections(now))
    if(mode==='Calendario')el.innerHTML=calendar(items)
    else if(mode==='Kanban')el.innerHTML=board(items)
    else if(items.length)el.innerHTML=mode==='Tabla'?table(items):list(items)
    else el.innerHTML='<div class="task-empty"><i class="lilac">'+icon('list-checks')+'</i><b>Sin tareas en esta vista</b><button class="secondary" data-new="quick">'+icon('plus')+' Tarea rápida</button></div>'
    $('#result-count').textContent=items.length===1?'1 tarea':items.length+' tareas'
  }
  function find(id){return data.tasks.find(t=>t.id===id)}
  function prefill(){
    return {project,priority:priority||'Media',status:status||'Pendiente',tags:tag?[tag]:[],
      due:selection===1?iso(new Date()):selection===2?iso(shift(new Date(),1)):''}
  }
  function render(){
    if(view!=='tasks')return
    if(vault!==data.config.vault){
      reset();selection=4;vault=data.config.vault
    }
    const page=$('#page'),now=new Date(),c=collections(now)
    if(data.tasks_error){
      page.innerHTML='<h2>Tareas</h2><p role="alert">'+esc(data.tasks_error)+'</p><p>Revisa Kowalski/Tareas.md en la bóveda. Mark volverá a leerlo cuando cambie.</p>'
      return
    }
    if(project&&!c.projects.has(project))project=''
    const timersOpen=!!$('.task-timers')?.open
    if(Start.simple()&&!expanded){
      page.innerHTML='<div id="tasks-app" class="task-day">'+daily(now,c)+'</div>'
      const root=$('#tasks-app')
      root.onclick=onClick
      root.onchange=onChange
      $('.task-timers').open=timersOpen
      tick()
      return
    }
    const focused=document.activeElement?.id==='task-search'
    const scroll=$('.task-scroll')?.scrollLeft||0
    const folderScroll=$('.task-folders')?.scrollLeft||0
    const start=focused?document.activeElement.selectionStart:0
    const back=Start.simple()?'<button data-task-layout="simple">'+icon('arrow-left')+'Lo esencial</button>':''
    page.innerHTML='<div id="tasks-app">'+back+stats(now,c)+TaskAlerts.controls()+'<div class="task-layout">'+sidebar(c)+
      '<div class="task-body">'+controls()+'<div class="task-bar"><button class="quick-add" data-new="quick">'+icon('plus')+'Tarea rápida</button>'+
      '<small id="result-count"></small></div><div id="task-results"></div></div></div>'+timerPanel()+'</div>'
    results()
    $('.task-timers').open=timersOpen
    $('.task-folders').scrollLeft=folderScroll
    if(focused){$('#task-search').focus({preventScroll:true});$('#task-search').setSelectionRange(start,start)}
    if($('.task-scroll'))$('.task-scroll').scrollLeft=scroll
    const root=$('#tasks-app')
    root.onclick=onClick
    root.onchange=onChange
    $('#task-search').oninput=e=>{query=e.target.value;results()}
    root.ondragstart=e=>{
      const card=e.target.closest('[data-drag]')
      if(!card)return
      drag=find(card.dataset.drag)
      e.dataTransfer.effectAllowed='move'
      e.dataTransfer.setData('text/plain',drag.id)
    }
    root.ondragover=e=>{
      const target=e.target.closest('[data-column]')
      if(!target||!drag)return
      e.preventDefault()
      root.querySelectorAll('.drop-zone').forEach(el=>el.classList.remove('drop-zone'))
      target.classList.add('drop-zone')
    }
    root.ondragend=()=>{drag=null;root.querySelectorAll('.drop-zone').forEach(el=>el.classList.remove('drop-zone'))}
    root.ondrop=e=>{
      const target=e.target.closest('[data-column]')
      if(!drag||!target)return
      e.preventDefault()
      if(target.dataset.column!==drag.status)action('update',drag,{status:target.dataset.column})
      root.ondragend()
    }
    tick()
  }
  function onClick(e){
    const d=e.target.closest('button')?.dataset
    if(!d)return
    if(d.taskLayout){
      expanded=d.taskLayout==='full'
      render()
      $('#panel').scrollTop=0
      $('[data-task-layout]')?.focus({preventScroll:true})
      return
    }
    if(d.alerts!==undefined)return TaskAlerts.request()
    if(d.new)return openTaskEditor(null,d.new==='quick',{...prefill(),...(d.status?{status:d.status}:{})})
    if(d.day)return openTaskEditor(null,false,{...prefill(),due:d.day})
    if(d.edit)return openTaskEditor(find(d.edit))
    if(d.details)return openTaskDetails(find(d.details))
    if(d.project){reset();project=d.project;selection=4}
    else if(d.folder){reset();selection=isNaN(+d.folder)?d.folder:+d.folder}
    else if(d.mode)mode=d.mode
    else if(d.reset!==undefined){query=status=priority=tag=''}
    else if(d.offset){
      const n=Number(d.offset)
      cursor=!n?new Date():cal==='Mensual'?new Date(cursor.getFullYear(),cursor.getMonth()+n,1):shift(cursor,n*(cal==='Diario'?1:7))
      return results()
    }else return
    render()
  }
  function onChange(e){
    const {filter,toggle,move}=e.target.dataset,v=e.target.value
    if(toggle||move){
      const next=move?v:e.target.checked?'Completada':'Pendiente'
      return action('update',find(toggle||move),{status:next})
    }
    if(filter==='priority')priority=v
    if(filter==='status')status=v
    if(filter==='tag')tag=v
    if(filter==='calendar')cal=v
    if(filter)results()
  }
  async function action(op,task,changes={}){
    if(writing){toast('Espera a que termine el cambio anterior.');return false}
    if(op==='delete'&&!await ask('¿Eliminar la tarea?',task.text+' · Se quitará también de la bóveda. Esta acción es permanente.','Eliminar')){
      toast('Eliminación cancelada');return false
    }
    writing=true
    try{
      const result=await api('tasks',{op,task:changes,id:task?.id,version:task?.version,confirm:op==='delete',vault})
      setState(result)
      if(op==='create'||op==='duplicate'){
        const c=collections(new Date())
        if(!filtered(new Date(),c).some(t=>t.id===result.changed)){
          selection=4;reset()
        }
        const created=find(result.changed)
        if(mode==='Calendario'&&created&&due(created))cursor=date(due(created))
      }
      render()
      const saved=find(result.changed)
      if(op==='update'&&changes.status==='Completada'&&Object.keys(changes).length===1&&
          task.repeat==='Nunca'&&pending(task)&&saved?.done){
        const source=result.config.vault
        toast('Tarea completada',()=>{
          if(source!==data.config.vault||source!==vault)return toast('Cambió la carpeta de memoria. Revisa tus tareas.')
          // La versión guardada evita sobrescribir ediciones posteriores de Obsidian.
          action('update',saved,{status:task.status})
        })
      }else{
        toast({create:'Tarea creada',update:'Tarea actualizada',archive:'Tarea archivada',restore:'Tarea restaurada',duplicate:'Tarea duplicada',delete:'Tarea eliminada'}[op])
      }
      return true
    }catch(err){
      fail(err)
      try{await sync();render()}catch{}
      return false
    }finally{writing=false}
  }
  return {render,action,pending,isEditing:()=>writing||!!drag}
})()
const taskAction=TaskUI.action
