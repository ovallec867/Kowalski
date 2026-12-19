'use strict';

(() => {
  const stages = new Map([
    ['reviewing',['blue','Revisando']], ['ready',['lilac','Revisado']],
    ['blocked',['rose','Bloqueado']], ['error',['rose','Error']],
    ['installing',['blue','Preparando']], ['installed',['mint','Disponible']]
  ])
  const kinds = new Map([
    ['static',['Página web','Guardar página','Se guardará una copia local. Al abrirla, tu navegador ejecutará el código de la página en una vista aislada.']],
    ['vite',['Página web · Vite','Instalar con Docker','Se descargarán la imagen oficial de Node y los paquetes de npm. Docker ejecutará la configuración y los complementos de Vite en un contenedor sin red.']],
    ['guide',['Explorador local','Crear explorador','Consulta los archivos y la documentación en una página local. Solo se ejecutarán funciones de Python compatibles si lo pides y tienes Docker.']]
  ])
  const working = item => ['reviewing','installing'].includes(item.stage)
  const previewLabel = item => item.kind==='guide'?'Abrir explorador':'Abrir página'
  function size(bytes){
    if(!bytes)return ''
    if(bytes<1024)return bytes+' B'
    return bytes<1048576?(bytes/1024).toLocaleString('es',{maximumFractionDigits:1})+' KiB':
      (bytes/1048576).toLocaleString('es',{maximumFractionDigits:2})+' MiB'
  }
  function status(item){
    const [tone,label]=stages.get(item.stage)||['peach','Pendiente']
    return '<span class="repo-status '+tone+'">'+label+'</span>'
  }

  // Conserva el informe elegido al ir al chat y volver. Las copias residen solo en Mark.
  let selected='', filter='', nextURL=''
  function open(url='',agentId=''){
    selected=''
    filter=agentId
    nextURL=url
    navigate('repositories')
  }

  function render(){
    const root=document.createElement('section')
    root.className='repos'
    root.innerHTML=title('Repositorios','Prueba proyectos de GitHub y guárdalos con el agente que elijas.')+
      '<form id="repo-form" class="card"><label for="repo-url">'+icon('git-branch')+' Probar repositorio</label>'+
      '<div class="row"><input id="repo-url" placeholder="https://github.com/usuario/proyecto" inputmode="url" autocomplete="off" maxlength="300" spellcheck="false" required>'+
      '<button class="primary">'+icon('shield-check')+' Revisar</button></div>'+
      '<small>Usa un enlace público. La revisión descarga una copia sin ejecutar su código.</small></form>'+
      '<div id="repo-alert" role="alert" hidden></div><div id="repo-link"></div><div id="repo-report" aria-live="polite"></div>'+
      '<div class="row repo-head"><h3>Biblioteca <span></span></h3><div class="spacer"></div>'+
      '<select id="repo-filter" aria-label="Filtrar por agente" hidden></select></div><div id="repo-list" aria-live="polite">Cargando…</div>'
    $('#page').replaceChildren(root)
    const input=$('#repo-url'), form=$('#repo-form'), alert=$('#repo-alert'), link=$('#repo-link')
    const report=$('#repo-report'), selector=$('#repo-filter'), list=$('#repo-list')
    const current=()=>root.isConnected && view==='repositories'
    let items=[], agents=[], timer, revision=0, pending=false, choice=''
    const opinions=new Map()
    const agent=id=>agents.find(a=>a.id===id)
    const find=id=>items.find(i=>i.id===id)
    const options=()=>agents.map(a=>'<option value="'+esc(a.id)+'">'+esc(a.name)+'</option>').join('')

    function error(err){
      alert.textContent=err instanceof TypeError?'No se pudo conectar con Mark. Comprueba la terminal.':err.message
      alert.hidden=false
      alert.scrollIntoView({block:'nearest'})
    }
    function library(){
      root.querySelector('h3 span').textContent=items.length||''
      if(filter!=='unassigned'&&!agent(filter))filter=''
      selector.innerHTML='<option value="">Todos los agentes</option>'+options()+'<option value="unassigned">Sin asignar</option>'
      selector.value=filter
      selector.hidden=!items.length&&!filter
      const visible=items.filter(i=>!filter||(filter==='unassigned'?!agent(i.agent):i.agent===filter))
      if(!visible.length){
        list.innerHTML='<div class="repo-empty">'+icon('folder-open')+'<b>'+(filter?'Sin proyectos en este filtro':'Aquí aparecerán tus proyectos')+'</b>'+
          (filter?'<button data-all>Mostrar todos</button>':'<small>También puedes pegar un enlace en la conversación con Mark.</small>')+'</div>'
        return
      }
      list.innerHTML=visible.map(i=>{
        const name=agent(i.agent)?.name||'Sin asignar'
        return '<article class="repo-item" data-repo="'+esc(i.id)+'"><button data-report aria-expanded="'+(selected===i.id)+'" aria-controls="repo-report">'+
          '<i class="'+(i.kind==='guide'?'blue':'lilac')+'">'+icon(i.kind==='guide'?'book-open':'git-branch')+'</i>'+
          '<span class="repo-name"><b>'+esc(i.name)+'</b><small>'+esc(name)+(i.revision?' · '+esc(i.revision):'')+'</small></span>'+status(i)+'</button>'+
          (i.stage==='installed'?'<button data-preview aria-label="'+esc(previewLabel(i)+' de '+i.name)+'" title="'+previewLabel(i)+'">'+icon('external-link')+'</button>':'')+
          '<button data-discard aria-label="Eliminar '+esc(i.name)+'" title="Eliminar" '+(working(i)?'disabled':'')+'>'+icon('trash-2')+'</button></article>'
      }).join('')
    }

    function assignment(item){
      const suggested=agent(item.recommended)
      const saved=item.stage==='installed'
      const reason=suggested?'Te recomiendo a '+suggested.name+'. '+(item.reason||suggested.role):
        'No encontré un especialista afín. Puedes crear uno'+(item.suggestion?.name?' como '+item.suggestion.name:'')+' o elegir a alguien de tu equipo.'
      const plan=kinds.get(item.kind)
      return '<div class="repo-assign"><label for="repo-agent">'+icon('users-round')+' Agente responsable</label>'+
        (!saved?'<div class="repo-advice">'+esc(reason)+'</div>':'')+
        '<div class="row"><select id="repo-agent" aria-describedby="repo-role" required><option value="" disabled>Elige un agente</option>'+options()+'</select>'+
        '<button class="secondary" data-create>'+icon('plus')+' Crear agente</button></div><small id="repo-role"></small></div>'+
        '<div class="repo-plan"><div class="row"><b>'+plan[0]+'</b><div class="spacer"></div>'+
        (saved?'<button class="secondary" data-assign hidden>Guardar cambio</button><button class="primary" data-preview>'+icon('external-link')+previewLabel(item)+'</button>':
          (item.kind!=='guide'?'<button class="secondary" data-guide>Solo explorar</button>':'')+
          '<button class="primary" data-assign>'+icon(item.kind==='guide'?'book-open':'download')+plan[1]+'</button>')+
        '</div>'+(!saved?'<small>'+plan[2]+'</small>':'')+'</div>'
    }

    function opinion(item){
      if(!item.reviewer||item.stage!=='ready')return ''
      const note=opinions.get(item.id)
      if(note)return '<div class="repo-opinion">'+esc(item.reviewer)+' · Opinión orientativa\n'+esc(note)+'</div>'
      return '<button data-opinion '+(note===null?'disabled':'')+'>'+icon('bot')+
        (note===null?'Consultando a '+esc(item.reviewer)+'…':'Pedir opinión a '+esc(item.reviewer)+' · IA local')+'</button>'
    }

    function detail(){
      const i=find(selected)
      if(!i){report.replaceChildren();return}
      const findings=(i.findings||[]).map(f=>{
        const [tone,symbol]=f.level==='danger'?['rose','circle-stop']:f.level==='warning'?['peach','info']:['blue','info']
        return '<li><i class="'+tone+'">'+icon(symbol)+'</i><span>'+esc(f.text)+'</span></li>'
      }).join('')
      const canAssign=i.stage==='ready'||i.stage==='installed'||(i.stage==='error'&&i.kind==='vite')
      const count=i.files===1?'1 archivo':i.files?Number(i.files).toLocaleString('es')+' archivos':''
      const meta=[count,size(i.bytes),i.revision].filter(Boolean)
      report.innerHTML='<article class="card" data-repo="'+esc(i.id)+'"><div class="row repo-header"><div class="repo-name"><b>'+esc(i.name)+'</b>'+
        '<small>'+esc(meta.join(' · '))+'</small></div>'+status(i)+'<button data-close aria-label="Cerrar informe">'+icon('x')+'</button></div>'+
        (i.summary?'<div>'+esc(i.summary)+'</div>':'')+
        (['ready','installed'].includes(i.stage)?'<div class="repo-home"><button data-home>'+icon('globe')+' Buscar página publicada</button></div>':'')+
        (working(i)?'<progress aria-label="Procesando"></progress>':'')+
        (i.message?'<div class="repo-message">'+esc(i.message)+'</div>':'')+
        ((findings||canAssign||i.stage==='blocked')?'<div class="repo-review"><b>'+icon(i.stage==='blocked'?'shield':'shield-check')+' Revisión de seguridad</b>'+
          (findings?'<ul>'+findings+'</ul>':'')+
          '<small>La revisión automática puede pasar por alto riesgos. Abre solo proyectos de confianza.</small>'+opinion(i)+'</div>':'')+
        (canAssign?assignment(i):i.stage==='error'?'<button class="secondary" data-retry>'+icon('refresh-cw')+' Volver a revisar</button>':'')+
        '</article>'
      const picker=report.querySelector('select')
      if(!picker)return
      picker.value=(agent(choice)||agent(i.agent)||(i.stage!=='installed'&&agent(i.recommended)))?.id||''
      picker.onchange=()=>{
        choice=picker.value
        const role=report.querySelector('#repo-role')
        role.textContent=agent(choice)?.role||''
        role.hidden=!role.textContent
        report.querySelectorAll('[data-assign],[data-guide]').forEach(b=>b.disabled=!choice)
        if(i.stage==='installed')report.querySelector('[data-assign]').hidden=!choice||choice===i.agent
      }
      picker.onchange()
    }

    function update(snapshot){
      const old=find(selected)
      const changed=JSON.stringify(agents)!==JSON.stringify(snapshot.agents)
      const redraw=changed||JSON.stringify(items)!==JSON.stringify(snapshot.items)||list.querySelector('[data-refresh]')
      agents=snapshot.agents
      items=snapshot.items
      if(redraw)library()
      if(changed||JSON.stringify(old)!==JSON.stringify(find(selected)))detail()
      clearTimeout(timer)
      if(items.some(working))timer=setTimeout(refresh,1500)
    }
    async function refresh(){
      if(!current()||pending)return
      const n=++revision
      try{
        const snapshot=await api('repositories')
        if(current()&&n===revision)update(snapshot)
      }catch(err){
        if(!current()||n!==revision)return
        error(err)
        list.innerHTML='<button class="secondary" data-refresh>'+icon('refresh-cw')+' Reintentar</button>'
      }
    }
    function show(id=''){
      selected=id
      choice=''
      detail()
      library()
      if(id)report.scrollIntoView({block:'nearest'})
    }

    // Invalida la consulta previa para que una respuesta tardía no sobrescriba la acción.
    async function change(path,body){
      if(pending||!current())return
      pending=true
      ++revision
      clearTimeout(timer)
      form.querySelector('button').disabled=true
      alert.hidden=true
      link.replaceChildren()
      try{
        const result=await api('repositories/'+path,body)
        if(!current())return
        if(path==='remove'){
          items=items.filter(i=>i.id!==body.id)
          if(selected===body.id)show()
          else library()
          toast('Repositorio eliminado')
        }else{
          items=[result,...items.filter(i=>i.id!==result.id)]
          if(path==='review'){
            input.value=''
            if(result.revision)toast('Esta copia ya está en tu biblioteca. Para cargar otra versión, elimina la copia y pega el enlace otra vez.')
          }
          filter=''
          show(result.id)
        }
      }catch(err){
        if(current())error(err)
      }finally{
        pending=false
        form.querySelector('button').disabled=false
        refresh()
      }
    }

    async function preview(item){
      // Se abre con el gesto original para evitar el bloqueo de ventanas emergentes.
      alert.hidden=true
      link.replaceChildren()
      const tab=window.open('about:blank','_blank')
      if(tab)tab.opener=null
      try{
        const result=await api('repositories/open',{id:item.id})
        const url=new URL(result.url)
        if(url.protocol!=='http:'||url.hostname!=='127.0.0.1'||url.username||url.password||!url.port||url.origin===location.origin)
          throw Error('La dirección de la vista previa no es local.')
        if(tab&&!tab.closed)tab.location.replace(url.href)
        else if(current()){
          const a=document.createElement('a')
          a.href=url.href
          a.rel='noopener noreferrer'
          a.target='_blank'
          a.textContent=previewLabel(item)+' · '+item.name
          link.replaceChildren(a)
          a.focus()
        }
      }catch(err){tab?.close();if(current())error(err)}
    }

    form.onsubmit=e=>{
      e.preventDefault()
      change('review',{url:input.value.trim()})
    }
    selector.onchange=()=>{filter=selector.value;show()}
    root.onclick=async e=>{
      const b=e.target.closest('button')
      if(!b||pending)return
      const d=b.dataset
      if('refresh'in d){alert.hidden=true;return refresh()}
      if('all'in d){filter='';return show()}
      const item=find(b.closest('[data-repo]')?.dataset.repo)
      if(!item)return
      const {id,name}=item
      if('close'in d)return show()
      if('report'in d)return show(id)
      if('retry'in d)return change('review',{url:item.url})
      if('preview'in d)return preview(item)
      if('home'in d){
        b.disabled=true
        b.textContent='Consultando GitHub…'
        try{
          const result=await api('repositories/homepage',{id})
          if(!b.isConnected)return
          if(!result.url){
            b.parentElement.textContent='GitHub no indica una página pública compatible.'
            return
          }
          const url=new URL(result.url)
          if(url.protocol!=='https:'||url.username||url.password)throw Error('Dirección web no admitida.')
          const a=document.createElement('a')
          a.textContent='Abrir '+url.hostname+' ↗'
          a.href=url.href
          a.target='_blank'
          a.rel='noopener noreferrer'
          b.parentElement.replaceChildren(a,document.createTextNode('Sitio externo sin revisar.'))
        }catch(err){if(b.isConnected){b.disabled=false;b.textContent='Reintentar búsqueda';error(err)}}
      }
      if('opinion'in d){
        opinions.set(id,null)
        detail()
        try{
          const answer=await api('repositories/opinion',{id})
          opinions.set(id,answer.opinion)
        }catch(err){opinions.delete(id);if(current())error(err)}
        if(current()&&selected===id)detail()
      }
      if('discard'in d){
        if(await ask('¿Eliminar '+name+'?','Se borrarán la copia local, el informe y su vínculo con el agente. El original de GitHub se conservará.','Eliminar'))
          change('remove',{id,confirm:true})
      }
      if('create'in d){
        try{
          await Catalog.createAgent(item.suggestion,(newId,snapshot)=>{
            if(!current())return
            agents=snapshot.agents
            choice=newId
            detail()
            library()
            refresh()
          })
        }catch(err){error(err)}
      }
      if('assign'in d||'guide'in d){
        const guide='guide'in d
        const action=kinds.get(guide?'guide':item.kind)
        const chosen=agent(choice)
        if(!chosen)return
        const saved=item.stage==='installed'
        if(await ask(saved?'¿Cambiar de agente?':action[1],name+' quedará a cargo de '+chosen.name+'. '+(saved?'':action[2]),saved?'Guardar':action[1]))
          change('install',{id,agent:chosen.id,confirm:true,guide})
      }
    }
    if(nextURL){
      input.value=nextURL
      nextURL=''
      form.requestSubmit()
    }else refresh()
  }

  window.Repositories={render,open,forAgent:id=>open('',id)}
})()
