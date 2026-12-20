'use strict';

(() => {
  const badges = new Map([
    ['mark',['audio-lines','lilac']], ['ada',['code-xml','blue']],
    ['vega',['chart-no-axes-combined','mint']], ['luna',['palette','peach']],
    ['iris',['scan-eye','rose']], ['bruno',['target','lilac']]
  ])
  const defaults = {provider:'ollama',endpoint:'',context:4096,temperature:0.35,max_tokens:900,active:true,vision:false}
  const example = {name:'Qwen local',model:'qwen3:4b',...defaults}
  const disclosure = 'El servidor de la API puede recibir mensajes, historial, recuerdos relevantes e imágenes. Comprueba el destino y sus tarifas antes de usarlo.'

  // El identificador estable prevalece sobre el nombre de Ollama de versiones anteriores.
  function lookup(models,value){
    if(!value)return null
    return models.find(m=>m.id===value)||models.find(m=>m.provider==='ollama'&&m.model===value)
  }

  function options(models,value,initial){
    const current=lookup(models,value)
    const choices=[new Option(initial,'')]
    for(const m of models){
      if(!m.active&&m!==current)continue
      const suffix=m.active?(m.provider==='ollama'?'Ollama':'API'):'inactivo'
      const choice=new Option(m.name+' · '+suffix,m.id)
      choice.disabled=!m.active
      choices.push(choice)
    }
    if(value&&!current){
      const missing=new Option(value+' · no disponible',value)
      missing.disabled=true
      choices.push(missing)
    }
    return choices
  }

  function fillSelect(select,models,value,initial){
    select.replaceChildren(...options(models,value,initial))
    select.value=lookup(models,value)?.id||value||''
  }

  function editButton(name,index){
    const label='Editar '+esc(name)
    return '<button class="cat-edit" data-edit="'+index+'" aria-label="'+label+'" title="'+label+'">'+icon('pencil-line')+'</button>'
  }

  function agents(root,snapshot){
    const {agents,models,templates=[]}=snapshot
    const team=agents.some(a=>['ada','vega','luna','bruno'].includes(a.id))
    root.innerHTML='<div class="row cat-head"><h2>Agentes</h2><div class="spacer"></div>'+
      (team?'<button class="secondary" data-agent="equipo">'+icon('users-round')+' Consultar al equipo</button>':'')+
      '<button class="primary" data-add>'+icon('plus')+' Crear agente</button></div>'+
      '<p>Cada agente tiene sus propias instrucciones. Escribe @ y su nombre en el chat para consultarlo directamente.</p>'+
      '<div class="grid">'+agents.map((agent,index)=>{
        const [symbol,color]=badges.get(agent.id)||['bot','blue']
        const model=lookup(models,agent.model||data.config.model)
        const label=agent.model?(model?.name||'Modelo no disponible'):'Modelo general'+(model?' · '+model.name:'')
        const name=esc(agent.name)
        return '<article class="card cat-agent"><div class="cat-row"><i class="'+color+'">'+icon(symbol)+'</i>'+
          '<div class="cat-grow"><b>'+name+'</b><small>'+esc(agent.role)+'</small></div>'+
          '<div class="cat-tools">'+editButton(agent.name,index)+
          (agent.id==='mark'?'':'<button class="cat-delete" data-delete-agent="'+index+'" aria-label="Eliminar '+name+'" title="Eliminar '+name+'">'+icon('trash-2')+'</button>')+'</div></div>'+
          '<div class="cat-intro">'+esc(agent.description)+'</div>'+
          '<div class="cat-route">'+icon(model?.provider==='openai'?'globe':'cpu')+'<span>'+esc(label)+(model?.provider==='openai'?' · API':'')+(model&&!model.active?' · Inactivo':'')+'</span></div>'+
          '<div class="row"><button class="secondary" data-agent="'+name+'">Consultar</button><button data-teach="'+name+'">Enseñar</button>'+
          '<button class="cat-repos" data-agent-repos="'+index+'" aria-label="Repositorios de '+name+'" title="Repositorios de '+name+'">'+icon('folder-open')+'<span>Repositorios</span></button></div></article>'
      }).join('')+'</div>'+
      (templates.length?'<div class="row cat-foot cat-restore"><small>Restaurar con las instrucciones originales</small>'+
        templates.map((t,i)=>'<button data-restore="'+i+'">'+icon('rotate-ccw')+' Restaurar '+esc(t.name)+'</button>').join('')+'</div>':'')+
      '<div class="row cat-foot"><small>Las enseñanzas quedan en la memoria como preferencias.</small>'+
      '<button data-view="settings" data-section="tech">Configurar modelos '+icon('arrow-right')+'</button></div>'
    root.querySelector('[data-add]').onclick=()=>editAgent(root,snapshot)
    root.querySelectorAll('[data-edit]').forEach(button=>{
      button.onclick=()=>editAgent(root,snapshot,agents[button.dataset.edit])
    })
    root.querySelectorAll('[data-agent-repos]').forEach(button=>{
      button.onclick=()=>Repositories.forAgent(agents[button.dataset.agentRepos].id)
    })
    root.querySelectorAll('[data-delete-agent]').forEach(button=>{
      button.onclick=()=>removeAgent(root,snapshot,agents[button.dataset.deleteAgent])
    })
    root.querySelectorAll('[data-restore]').forEach(button=>{
      const {id,...template}=templates[button.dataset.restore]
      button.onclick=()=>editAgent(root,snapshot,{...template,restore:id})
    })
  }

  async function removeAgent(root,snapshot,agent){
    const warning='Se eliminarán sus instrucciones y su asignación de modelo. Conservarás los repositorios, chats y recuerdos.'+
      (agent.id==='iris'?' Para analizar imágenes tendrás que restaurar Iris.':'')
    if(!await ask('¿Eliminar a '+agent.name+'?',warning,'Eliminar'))return
    root.inert=true
    try{
      const next=await api('catalog/agent/delete',{id:agent.id,revision:snapshot.revision})
      if(root.isConnected)agents(root,next)
      toast('Agente eliminado')
    }catch(err){fail(err)}
    finally{root.inert=false}
  }

  function catalog(root,snapshot){
    const {models,agents}=snapshot
    const lead=agents.find(a=>a.id==='mark')
    const override=lookup(models,lead?.model)
    root.innerHTML='<h3>Modelos</h3><div class="card cat-models">'+
      '<label for="choice">Modelo general</label><select id="choice"></select><small data-route></small>'+
      (override?'<small>'+esc(lead.name)+' tiene asignado '+esc(override.name)+' en Agentes. Esa elección tiene prioridad.</small>':'')+
      '<div class="cat-model-list">'+models.map((m,i)=>{
        const local=m.provider==='ollama'
        return '<div class="cat-row cat-model"><i class="'+(local?'mint':'blue')+'">'+icon(local?'cpu':'globe')+'</i>'+
          '<div class="cat-grow"><b>'+esc(m.name)+'</b><small>'+(local?'Ollama':esc(m.endpoint))+' · '+esc(m.model)+
          ' · '+Number(m.context).toLocaleString('es-ES')+' tokens'+(m.vision?' · Visión':'')+(m.has_token?' · Con clave':'')+'</small></div>'+
          (!m.active?'<small>Inactivo</small>':'')+editButton(m.name,i)+'</div>'
      }).join('')+'</div>'+
      '<div class="row"><button class="primary" data-add>'+icon('plus')+' Añadir modelo</button>'+
      '<button class="secondary" data-import>'+icon('file-text')+' Importar JSON</button>'+
      '<input hidden type="file" accept=".json,application/json" aria-label="Definición JSON"></div>'+
      '<small>Importa una configuración de hasta 64 KiB, sin claves ni pesos. <button data-sample>Descargar ejemplo</button></small></div>'

    const select=root.querySelector('#choice')
    function updateChoice(){
      fillSelect(select,models,data.config.model,'Automático · Ollama local')
      const model=lookup(models,select.value)
      root.querySelector('[data-route]').textContent=model?.provider==='openai'?model.endpoint+' · '+disclosure:
        'Los agentes sin asignación propia usan este modelo. El modo automático elige un modelo local activo instalado.'
    }
    updateChoice()
    select.onchange=async()=>{
      select.disabled=true
      try{
        const model=lookup(models,select.value)
        if(model?.provider==='openai'&&!await ask('¿Usar '+model.name+'?',model.endpoint+' · '+disclosure,'Usar API'))return
        await save({...data.config,model:select.value})
      }finally{
        updateChoice()
        select.disabled=false
      }
    }
    root.querySelector('[data-add]').onclick=()=>editModel(root,snapshot)
    root.querySelectorAll('[data-edit]').forEach(button=>{
      button.onclick=()=>editModel(root,snapshot,models[button.dataset.edit])
    })
    const picker=root.querySelector('input[type=file]')
    root.querySelector('[data-import]').onclick=()=>picker.click()
    picker.onchange=async()=>{
      const file=picker.files[0]
      picker.value=''
      if(!file)return
      try{
        const values=await readDefinition(file)
        if(root.isConnected)editModel(root,snapshot,values,true)
      }catch(error){fail(error)}
    }
    root.querySelector('[data-sample]').onclick=()=>{
      const link=document.createElement('a')
      link.href=URL.createObjectURL(new Blob([JSON.stringify(example,null,2)],{type:'application/json'}))
      link.download='modelo-ollama.json'
      link.click()
      setTimeout(()=>URL.revokeObjectURL(link.href),5000)
    }
  }

  function validateModel(model){
    if(!['ollama','openai'].includes(model.provider))throw Error('El proveedor debe ser ollama u openai.')
    if(!model.name.trim()||model.name.length>120||!model.model.trim()||model.model.length>180)
      throw Error('Revisa el nombre y el identificador del modelo.')
    if(/(^[./~]|\\|\.\.|:\/|^file:|\s)/i.test(model.model))throw Error('Usa un identificador de modelo, sin rutas de archivos, espacios ni URL.')
    if(model.provider==='ollama'){
      if(model.endpoint)throw Error('Deja endpoint vacío para usar Ollama local.')
    }else{
      let url
      try{url=new URL(model.endpoint)}catch{throw Error('Indica una URL válida para la API.')}
      const loopback=['localhost','127.0.0.1','[::1]'].includes(url.hostname)
      if((url.protocol!=='https:'&&!(loopback&&url.protocol==='http:'))||
         url.username||url.password||/[?#\\\s]/.test(model.endpoint)||!/(\/v1|\/chat\/completions)\/?$/.test(url.pathname))
        throw Error('Usa HTTPS o HTTP local, sin credenciales ni parámetros. La URL debe terminar en /v1 o /chat/completions.')
    }
    if(!Number.isInteger(model.context)||model.context<512||model.context>131072)
      throw Error('El contexto debe ser un entero entre 512 y 131072.')
    if(!Number.isInteger(model.max_tokens)||model.max_tokens<1||model.max_tokens>Math.min(model.context,32768))
      throw Error('La respuesta debe tener de 1 a 32768 tokens y caber en el contexto.')
    if(!Number.isFinite(model.temperature)||model.temperature<0||model.temperature>2)
      throw Error('La temperatura debe estar entre 0 y 2.')
  }

  async function readDefinition(file){
    if(!/^[^/\\\x00-\x1f]+\.json$/i.test(file.name)||file.size>65536)throw Error('Elige un archivo .json de hasta 64 KiB.')
    let definition
    try{
      const content=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer())
      definition=JSON.parse(content)
    }catch{throw Error('El archivo debe contener JSON válido en UTF-8.')}
    if(!definition||Array.isArray(definition)||typeof definition!=='object')throw Error('Importa un solo objeto JSON.')
    for(const [name,value] of Object.entries(definition)){
      if(!Object.hasOwn(example,name))throw Error('El JSON incluye campos no permitidos. Usa el ejemplo sin claves ni identificadores internos.')
      if(typeof value!==typeof example[name]||typeof value==='string'&&/[\u0000-\u001f\u007f]/.test(value))
        throw Error('Revisa el campo '+name+' del JSON.')
    }
    for(const key of ['name','model','provider']){
      if(!Object.hasOwn(definition,key))throw Error('Falta el campo '+key+' en el JSON.')
    }
    const model={...defaults,...definition}
    validateModel(model)
    return model
  }

  // El formulario de importación se revisa igual que uno manual, pero no puede enviar secretos ni identificadores.
  function editor(root,snapshot,kind,id,heading,labels,action,read,onSaved){
    const dialog=document.createElement('dialog')
    dialog.className='cat-dialog'
    dialog.setAttribute('aria-labelledby','cat-heading')
    dialog.innerHTML='<form autocomplete="off"><div class="cat-row"><h2 class="cat-grow" id="cat-heading">'+heading+
      '</h2><button type="button" aria-label="Cerrar" data-cancel>'+icon('x')+'</button></div>'+
      labels+'<div class="cat-error" role="alert" hidden></div><div class="row cat-actions">'+
      '<button type="button" data-cancel>Cancelar</button><button type="submit" class="primary">'+action+'</button></div></form>'
    root.append(dialog)
    const form=dialog.querySelector('form')
    const submit=form.querySelector('[type=submit]')
    const error=form.querySelector('.cat-error')
    const field=key=>form.elements.namedItem(key)
    dialog.onclose=()=>onSaved?root.remove():dialog.remove()
    dialog.oncancel=e=>{if(submit.disabled)e.preventDefault()}
    dialog.querySelectorAll('[data-cancel]').forEach(b=>{b.onclick=()=>{if(!submit.disabled)dialog.close()}})
    form.onsubmit=async e=>{
      e.preventDefault()
      if(submit.disabled)return
      submit.disabled=true
      error.hidden=true
      try{
        const payload=read(field)
        if(id)payload.id=id
        const next=await api('catalog/'+kind,{...payload,revision:snapshot.revision})
        dialog.close()
        if(onSaved){
          const created=next.agents.find(a=>a.name===payload.name)
          Promise.resolve().then(()=>onSaved(created.id,next)).catch(fail)
        }else if(root.isConnected)(kind==='agent'?agents:catalog)(root,next)
        toast(kind==='agent'?'Agente guardado':'Modelo guardado')
        refreshSystem().catch(fail)
      }catch(err){
        error.textContent=err instanceof TypeError?'No puedo conectar con Mark. Comprueba la terminal.':err.message
        error.hidden=false
        error.scrollIntoView({block:'nearest'})
        submit.disabled=false
      }
    }
    dialog.showModal()
    return field
  }

  function editAgent(root,snapshot,agent={},onSaved){
    const fields='<label>Nombre<input name="name" required maxlength="32" placeholder="Nora" value="'+esc(agent.name||'')+'"></label>'+
      '<small>Empieza por una letra. Puedes usar números, guiones y guiones bajos.</small>'+
      '<label>Descripción breve<input name="role" required maxlength="120" placeholder="Planificación semanal" value="'+esc(agent.role||'')+'"></label>'+
      '<label>Rol e instrucciones del sistema<textarea name="description" rows="4" required maxlength="2000" placeholder="Organiza mis tareas por prioridad y sugiere bloques de tiempo.">'+esc(agent.description||'')+'</textarea></label>'+
      '<label>Modelo<select name="model"></select></label><small data-disclosure></small>'
    const heading=agent.restore?'Restaurar agente':agent.id?'Editar agente':'Crear agente'
    const field=editor(root,snapshot,'agent',agent.id,heading,fields,'Guardar agente',get=>{
      const name=get('name').value.trim()
      if(!/^\p{L}[\p{L}\p{N}_-]{0,31}$/u.test(name))throw Error('Revisa el nombre del agente. Usa una sola palabra de hasta 32 caracteres.')
      const payload={name,role:get('role').value.trim(),description:get('description').value.trim(),model:get('model').value}
      if(agent.restore)payload.restore=agent.restore
      return payload
    },onSaved)
    const select=field('model')
    fillSelect(select,snapshot.models,agent.model,'Usar el modelo general')
    select.onchange=()=>{
      const m=lookup(snapshot.models,select.value||data.config.model)
      root.querySelector('[data-disclosure]').textContent=m?.provider==='openai'?m.endpoint+' · '+disclosure:'Gestiona los modelos en Ajustes.'
    }
    select.onchange()
  }

  function editModel(root,snapshot,model=defaults,imported=false){
    const heading=imported?'Revisar modelo importado':model.id?'Editar modelo':'Añadir modelo'
    const fields=(imported?'<small>Comprueba el proveedor y el destino. Esta configuración se añadirá al guardar. Puedes escribir la clave después, en Editar modelo.</small>':'')+
      '<div class="cat-columns"><label>Nombre<input name="name" required maxlength="120" placeholder="Mi modelo" value="'+esc(model.name||'')+'"></label>'+
      '<label>Proveedor<select name="provider"><option value="ollama">Ollama local</option><option value="openai">API compatible con OpenAI</option></select></label></div>'+
      '<label>Identificador del modelo<input name="model" required maxlength="180" placeholder="qwen3:4b" value="'+esc(model.model||'')+'"></label>'+
      '<small data-local>Ollama en 127.0.0.1:11434. Necesitas tener instalado el modelo en este equipo.</small>'+
      '<div class="cat-api"><label>URL de la API<input name="endpoint" required type="url" placeholder="https://ejemplo.com/v1" value="'+esc(model.endpoint)+'"></label>'+
      '<small>'+disclosure+'</small>'+
      (imported?'':'<label>Clave de API opcional<input name="token" type="password" autocomplete="new-password" placeholder="'+(model.has_token?'Deja en blanco para conservar la clave':'Solo si tu proveedor la solicita')+'"></label>'+
        (model.has_token?'<label class="cat-check"><input name="clear_token" type="checkbox">Eliminar clave guardada</label>':''))+'</div>'+
      (model.has_token?'<small>Al cambiar la URL o el proveedor se elimina la clave anterior.</small>':'')+
      '<div class="cat-columns cat-params"><label>Contexto<input name="context" type="number" min="512" max="131072" required value="'+esc(model.context)+'"></label>'+
      '<label>Máx. respuesta<input name="max_tokens" type="number" min="1" max="32768" required value="'+esc(model.max_tokens)+'"></label>'+
      '<label>Temperatura<input name="temperature" type="number" min="0" max="2" step="any" required value="'+esc(model.temperature)+'"></label></div>'+
      '<small>Contexto y respuesta en tokens. Una temperatura baja reduce la variación.</small>'+
      '<div class="cat-columns"><label class="cat-check"><input type="checkbox" name="active" '+(model.active?'checked':'')+'>Modelo activo</label>'+
      '<label class="cat-check"><input type="checkbox" name="vision" '+(model.vision?'checked':'')+'>Admite imágenes</label></div>'
    const field=editor(root,snapshot,'model',model.id,heading,fields,'Guardar modelo',get=>{
      const local=get('provider').value==='ollama'
      const values={name:get('name').value.trim(),provider:get('provider').value,model:get('model').value.trim(),
        endpoint:local?'':get('endpoint').value.trim(),active:get('active').checked,vision:get('vision').checked,
        context:get('context').valueAsNumber,temperature:get('temperature').valueAsNumber,max_tokens:get('max_tokens').valueAsNumber}
      validateModel(values)
      if(imported)values.imported=true
      else if(!local){
        if(get('clear_token')?.checked)values.clear_token=true
        else if(get('token').value.trim())values.token=get('token').value.trim()
      }
      return values
    })
    const provider=field('provider')
    provider.value=model.provider
    provider.onchange=()=>{
      const local=provider.value==='ollama'
      root.querySelector('[data-local]').hidden=!local
      root.querySelector('.cat-api').hidden=local
      field('endpoint').disabled=local
      if(local&&field('token'))field('token').value=''
    }
    provider.onchange()
    if(field('clear_token'))field('clear_token').onchange=()=>{
      field('token').value=''
      field('token').disabled=field('clear_token').checked
    }
  }

  async function mount(container,render){
    // Al terminar una descarga se actualiza el catálogo. Conserva cualquier edición en curso.
    const modal=container.querySelector('.cat-dialog[open]')
    if(modal){
      modal.addEventListener('close',()=>{if(container.isConnected)mount(container,render)},{once:true})
      return
    }
    const root=document.createElement('section')
    root.className='catalog'
    root.innerHTML='<p role="status">Cargando…</p>'
    container.replaceChildren(root)
    try{
      const snapshot=await api('catalog')
      if(root.isConnected)render(root,snapshot)
    }catch(error){
      if(!root.isConnected)return
      root.innerHTML='<p>No pude cargar la configuración.</p><button class="secondary">Reintentar</button>'
      root.querySelector('button').onclick=()=>mount(container,render)
      fail(error)
    }
  }
  window.renderAgents=container=>mount(container,agents)
  window.renderCatalog=container=>mount(container,catalog)
  window.Catalog={
    async createAgent(suggestion,onSaved=()=>{}){
      const {name,role,description}=suggestion||{}
      const snapshot=await api('catalog')
      if(document.querySelector('.cat-dialog[open]'))return
      const root=document.createElement('section')
      root.className='catalog'
      document.body.append(root)
      editAgent(root,snapshot,{name,role,description},onSaved)
    }
  }
})()
