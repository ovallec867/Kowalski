'use strict'
const $=s=>document.querySelector(s)
async function request(path,options){
  const response=await fetch(path,options)
  const body=await response.json()
  if(!response.ok)throw Error(body.error||'Vuelve a abrir el proyecto desde Kowalski.')
  return body
}
function tools(forms){
  if(!forms.length)return
  $('#tools').hidden=false
  const pick=$('select'),fields=$('#fields'),out=$('#output'),run=$('form button')
  for(const f of forms)pick.add(new Option(f.name,f.name))
  pick.onchange=()=>{
    out.hidden=true
    fields.replaceChildren()
    for(const p of forms[pick.selectedIndex].params){
      const label=document.createElement('label')
      label.textContent=p.name
      const input=document.createElement('input')
      input.dataset.param=p.name
      input.maxLength=1000
      input.required=p.type!=='str'
      input.placeholder=({int:'Entero',float:'Decimal',str:'Texto',bool:'Sí o no'})[p.type]
      label.append(input)
      fields.append(label)
    }
  }
  pick.onchange()
  $('form').onsubmit=async e=>{
    e.preventDefault()
    if(run.disabled||!confirm('¿Ejecutar '+pick.value+' en Docker con estos datos? También se ejecutará el código de inicio del archivo.'))return
    const args=Object.fromEntries([...fields.querySelectorAll('input')].map(i=>[i.dataset.param,i.value]))
    run.disabled=pick.disabled=true
    out.hidden=false
    out.textContent='Preparando Docker…'
    try{
      const response=await request('run',{method:'POST',headers:{'Content-Type':'application/json'},
        signal:AbortSignal.timeout(130000),body:JSON.stringify({name:pick.value,args,confirm:true})})
      out.textContent=response.result||'Sin salida'
    }catch(err){out.textContent=err.message}
    finally{run.disabled=pick.disabled=false}
  }
}
async function boot(){
  const {name,paths,forms,outline}=await request('project')
  document.title=name+' · Kowalski'
  $('h1').textContent=name
  $('#summary').textContent=paths.length+' archivos · '+(forms.length?forms.length+' funciones compatibles':'Solo lectura')+'. Los textos del proyecto pertenecen a sus autores. Revisa las instrucciones antes de seguirlas.'
  tools(forms)
  const nav=$('nav'),copy=$('#copy'),text=$('#content')
  let selected=0
  const overview=$('#overview'),index=$('#outline')
  function section(title,entries){
    if(!entries.length)return
    const h=document.createElement('h3')
    h.textContent=title
    index.append(h)
    for(const [i,details] of entries){
      const b=document.createElement('button')
      b.textContent=paths[i]
      if(details.length){
        const description=document.createElement('small')
        description.textContent=details.join(' · ')
        b.append(description)
      }
      b.onclick=()=>{show(Number(i));list()}
      index.append(b)
    }
  }
  overview.onclick=()=>{
    selected=-1
    list()
    $('#path').textContent='Vista general'
    copy.hidden=text.hidden=true
    index.hidden=false
    index.replaceChildren()
    overview.classList.add('active')
    const entries=paths.map((_,i)=>[i,[]])
    section('Documentación y ejemplos',entries.filter(([i])=>/readme|\.md$|example|ejemplo/i.test(paths[i])).slice(0,12))
    section('Aplicaciones y dependencias',entries.filter(([i])=>/(^|\/)(index\.html|main\.py|app\.py|package\.json|requirements\.txt|pyproject\.toml)$/i.test(paths[i])).slice(0,16))
    section('Funciones y clases detectadas',Object.entries(outline))
    if(!index.childElementCount)section('Archivos del proyecto',entries.slice(0,12))
    $('#note').textContent='Índice parcial. Elige una entrada para ver el archivo sin ejecutarlo.'
  }
  function list(){
    const term=$('input[type=search]').value.toLowerCase()
    nav.replaceChildren()
    paths.forEach((path,i)=>{
      if(!(path+' '+(outline[i]||[]).join(' ')).toLowerCase().includes(term))return
      const b=document.createElement('button')
      b.textContent=path
      b.classList.toggle('active',i===selected)
      b.onclick=()=>{
        nav.querySelector('.active')?.classList.remove('active')
        b.classList.add('active')
        show(i)
      }
      nav.append(b)
    })
    if(!nav.childElementCount)nav.textContent='No hay coincidencias.'
  }
  async function show(i){
    selected=i
    overview.classList.remove('active')
    index.hidden=true
    text.hidden=false
    copy.hidden=true
    copy.textContent='Copiar'
    $('#path').textContent=paths[i]
    text.textContent='Cargando…'
    $('#note').textContent=''
    try{
      const body=await request('files/'+i)
      if(i!==selected)return
      text.textContent=body.text
      text.scrollTop=0
      copy.hidden=Boolean(body.binary)
      if(body.truncated)$('#note').textContent='Vista parcial. Se muestran los primeros 180 kB.'
    }catch{if(i===selected)text.textContent='Vuelve a abrir la vista desde Kowalski.'}
  }
  copy.onclick=async()=>{
    try{await navigator.clipboard.writeText(text.textContent);copy.textContent='Copiado'}
    catch{copy.textContent='Selecciona el texto'}
  }
  $('input[type=search]').oninput=list
  list()
  if(/(^|\/)readme(\.|$)/i.test(paths[0]))show(0)
  else overview.click()
}
boot().catch(()=>{$('h1').textContent='Vuelve a abrir el proyecto desde Kowalski.'})
