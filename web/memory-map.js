'use strict'
const MemoryMap = (() => {
  const fold = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
  const control = (id,title,svg) =>
    '<button type="button" data-map="'+id+'" title="'+title+'" aria-label="'+title+'">'+svg+'</button>'
  const summary = (n, singular, plural) => n+' '+(n===1?singular:plural)

  function render(root){
    const vault = data.config.vault
    root.innerHTML='<div class="mm-intro">'+
      '<i class="lilac">'+icon('brain')+'</i><div><b>Mapa de memoria</b>'+
      '<small>Al abrirlo, Mark lee las notas Markdown de tu bóveda en este equipo para encontrar sus enlaces.</small></div>'+
      '<button class="secondary">Ver mapa '+icon('arrow-right')+'</button></div>'
    root.querySelector('button').onclick=()=>load(root,vault)
  }

  async function load(root,vault){
    root.innerHTML='<div class="mm-empty" role="status">'+icon('brain')+' Leyendo enlaces de Obsidian…</div>'
    try{
      const result = await api('memory/map',{vault})
      if(!root.isConnected||view!=='memory')return
      if(vault!==data.config.vault)return render(root)
      show(root,vault,result)
    }catch(e){
      if(root.isConnected){render(root);fail(e)}
    }
  }

  function show(root,vault,{notes,links,skipped,partial}){
    const find = selector => root.querySelector(selector)
    const button = id => find('[data-map="'+id+'"]')
    const nodes = notes.map((path,id)=>({id,path,label:path.split('/').pop().slice(0,-3),
      key:fold(path),incoming:[],outgoing:[],neighbors:new Set()}))
    for(const [a,b] of links){
      nodes[a].outgoing.push(nodes[b])
      nodes[b].incoming.push(nodes[a])
      nodes[a].neighbors.add(nodes[b])
      nodes[b].neighbors.add(nodes[a])
    }
    const order = nodes.slice().sort((a,b)=>b.neighbors.size-a.neighbors.size)
    root.innerHTML='<div class="mm-head"><div><b>Mapa de memoria</b><small>'+
      summary(nodes.length,'nota','notas')+' · '+summary(links.length,'enlace','enlaces')+'</small></div>'+
      (nodes.length?'<div class="mm-search">'+icon('search')+
        '<input type="search" aria-label="Buscar nota" placeholder="Buscar nota" autocomplete="off">'+
        '<div class="mm-results" hidden></div></div>':'')+
      control('refresh','Actualizar mapa',icon('refresh-cw'))+control('close','Cerrar mapa',icon('x'))+'</div>'+
      (partial||skipped?'<small class="mm-warning" role="status">'+
        (partial?'Vista parcial por tamaño o tiempo de lectura. ':'')+
        (skipped?summary(skipped,'entrada omitida.','entradas omitidas.'):'')+'</small>':'')
    button('close').onclick=()=>{render(root);find('button').focus()}
    button('refresh').onclick=()=>load(root,vault)
    if(!nodes.length){
      root.insertAdjacentHTML('beforeend','<div class="mm-empty">'+icon('sticky-note')+
        '<b>Aún no hay notas en el mapa</b><small>Guarda un recuerdo o elige otra bóveda en Ajustes. '+
        'En Obsidian, conecta dos notas con <code>[[Título de la otra nota]]</code>.</small></div>')
      return
    }
    root.insertAdjacentHTML('beforeend','<div class="mm-stage">'+
      '<canvas aria-label="Grafo de Obsidian. Busca una nota para explorar sus conexiones."></canvas>'+
      '<div class="mm-tools">'+control('in','Acercar',icon('plus'))+
        control('out','Alejar','<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14"/></svg>')+
        control('fit','Ver todo el mapa',icon('target'))+'</div></div>'+
      '<div class="mm-detail" aria-live="polite"></div>')
    const detail = find('.mm-detail')
    const input = find('input'), results = find('.mm-results')
    const canvas = find('canvas')
    const ctx = canvas.getContext('2d')
    const edges = links.map(([a,b])=>[nodes[a],nodes[b]])
    let selected, hover, drag, width, height, scale, cx, cy, stretch
    let labels=[], pending=false
    const choice = n => '<button data-note="'+n.id+'" title="'+esc(n.path)+'">'+esc(n.label)+'</button>'

    function details(){
      if(!selected){
        detail.innerHTML='<small>'+(links.length?
          'Elige una nota para ver sus enlaces. Arrastra el mapa para desplazarte.':
          'Las notas están sueltas. En Obsidian, escribe [[Título de otra nota]] para conectarlas y actualiza el mapa.')+'</small>'
        return
      }
      const uri = 'obsidian://open?vault='+encodeURIComponent(vault.split(/[/\\]/).pop())+
                  '&file='+encodeURIComponent(selected.path)
      const group = (name,list) => list.length?'<div class="mm-neighbors"><small>'+name+' · '+list.length+
        '</small><div>'+list.map(choice).join('')+'</div></div>':''
      detail.innerHTML='<div class="mm-note"><div><b>'+esc(selected.label)+'</b><small>'+
        esc(selected.path)+'</small></div><a href="'+esc(uri)+'">Abrir en Obsidian '+icon('arrow-up-right')+'</a>'+
        control('clear','Quitar selección',icon('x'))+'</div>'+
        (selected.neighbors.size?group('Enlaza a',selected.outgoing)+group('Mencionada en',selected.incoming):
          '<small>Esta nota aún no tiene enlaces con otras notas del mapa.</small>')
      button('clear').onclick=()=>select(null,true)
    }
    function select(node,center){
      selected=node;hover=null;results.hidden=true;input.value=''
      if(center)fit(node?[node,...node.neighbors]:order)
      details();redraw()
    }
    function search(){
      const key=fold(input.value.trim())
      const found=order.filter(n=>n.key.includes(key)).slice(0,20)
      results.innerHTML=found.map(n=>'<button data-note="'+n.id+'">'+icon('file-text')+
        '<span>'+esc(n.label)+'<small>'+esc(n.path)+'</small></span></button>').join('')||
        '<small>Sin coincidencias</small>'
      results.hidden=false
    }
    find('.mm-search').onfocusout=e=>{
      if(!e.currentTarget.contains(e.relatedTarget))results.hidden=true
    }
    input.oninput=input.onfocus=input.onclick=search
    find('.mm-search').onkeydown=e=>{
      if(e.key==='Escape'){input.focus();results.hidden=true}
      if(e.key==='Enter' && e.target===input && !results.hidden)results.querySelector('button')?.click()
      if(e.key==='ArrowDown'){
        e.preventDefault()
        if(e.target===input){search();results.querySelector('button')?.focus()}
        else e.target.nextElementSibling?.focus()
      }
      if(e.key==='ArrowUp'){e.preventDefault();(e.target.previousElementSibling||input).focus()}
    }
    results.onmousedown=e=>e.preventDefault()
    results.onclick=detail.onclick=e=>{
      const item=e.target.closest('[data-note]')
      if(item)select(nodes[+item.dataset.note],true)
    }

    function fit(list){
      const xs=list.map(n=>n.x),ys=list.map(n=>n.y)
      const left=Math.min(...xs),right=Math.max(...xs),top=Math.min(...ys),bottom=Math.max(...ys)
      cx=(left+right)/2;cy=(top+bottom)/2
      stretch=Math.max(.9,Math.min(1.65,width/height))
      scale=Math.min(1.65,Math.max(100,width-122)/((right-left||1)*stretch),(height-95)/(bottom-top||1))
    }
    function zoom(factor,x=width/2,y=height/2){
      const next=Math.min(6,Math.max(.02,scale*factor))
      cx+=(x-width/2)*(1/scale-1/next)/stretch
      cy+=(y-height/2)*(1/scale-1/next)
      scale=next;redraw()
    }
    button('in').onclick=()=>zoom(1.35)
    button('out').onclick=()=>zoom(1/1.35)
    button('fit').onclick=()=>select(null,true)
    function hit(x,y){
      let near,nearest=Infinity
      for(const n of nodes){
        const distance=(n.sx-x)**2+(n.sy-y)**2
        if(distance<Math.max(10,n.r+4)**2&&distance<nearest){nearest=distance;near=n}
      }
      return near||labels.find(l=>l.left<=x&&x<=l.right&&l.top<=y&&y<=l.bottom)?.node
    }
    canvas.onpointerdown=e=>{
      if(!e.isPrimary||e.button!==0)return
      input.blur()
      canvas.setPointerCapture(e.pointerId)
      drag={x:e.clientX,y:e.clientY,cx,cy}
    }
    canvas.onpointermove=e=>{
      if(!e.isPrimary)return
      if(drag){
        const dx=e.clientX-drag.x,dy=e.clientY-drag.y
        if(!drag.moved&&Math.hypot(dx,dy)<4)return
        drag.moved=true;cx=drag.cx-dx/(scale*stretch);cy=drag.cy-dy/scale
        hover=null;redraw()
      }else{
        const n=hit(e.offsetX,e.offsetY)
        if(n===hover)return
        hover=n;canvas.title=n?.path||'';canvas.style.cursor=n?'pointer':'grab';redraw()
      }
    }
    canvas.onpointerup=e=>{
      if(!drag||!e.isPrimary)return
      if(!drag.moved)select(hit(e.offsetX,e.offsetY),false)
      drag=null
    }
    canvas.onpointercancel=()=>{drag=null}
    canvas.onpointerleave=()=>{hover=null;redraw()}
    canvas.onwheel=e=>{
      if(e.ctrlKey||e.metaKey)return
      e.preventDefault()
      zoom(e.deltaY<0?1.15:1/1.15,e.offsetX,e.offsetY)
    }
    function redraw(){
      if(!pending){pending=true;requestAnimationFrame(draw)}
    }
    function draw(){
      pending=false
      if(!canvas.isConnected)return
      const style=getComputedStyle(root)
      const color=k=>style.getPropertyValue('--'+k).trim()
      const purple=color('purple'),blue=color('blue'),muted=color('muted')
      const active=hover||selected,related=n=>!active||n===active||active.neighbors.has(n)
      ctx.clearRect(0,0,width,height)
      for(const n of nodes){
        n.sx=width/2+(n.x-cx)*scale*stretch
        n.sy=height/2+(n.y-cy)*scale
        n.r=Math.max(2,Math.min(13,(4+Math.sqrt(n.neighbors.size)*1.6)*Math.sqrt(scale)))
      }
      for(const [a,b] of edges){
        const lit=a===active||b===active
        ctx.strokeStyle=lit?purple:muted
        ctx.globalAlpha=lit ? .77 : active ? .10 : .34
        ctx.beginPath();ctx.moveTo(a.sx,a.sy);ctx.lineTo(b.sx,b.sy);ctx.stroke()
      }
      const dot=(n,r)=>{ctx.beginPath();ctx.arc(n.sx,n.sy,r,0,2*Math.PI);ctx.fill()}
      for(const n of order){
        ctx.fillStyle=n===active||n.neighbors.size>1?purple:blue
        if(n===active){ctx.globalAlpha=.18;dot(n,n.r+8)}
        ctx.globalAlpha=related(n)?1:.32;dot(n,n.r)
      }
      labels=[]
      ctx.globalAlpha=1
      ctx.strokeStyle=color('subtle');ctx.lineWidth=4;ctx.lineJoin='round'
      ctx.font='500 12px Inter, sans-serif';ctx.textAlign='center'
      let attempts=0
      for(const n of active?[active,...active.neighbors]:order){
        if(n.sx<0||n.sx>width||n.sy<0||n.sy>height)continue
        if(++attempts>100||labels.length>=70)break
        const label=n.label.length>24?n.label.slice(0,23)+'…':n.label
        const half=ctx.measureText(label).width/2+5
        const x=Math.max(half,Math.min(n.sx,width-half))
        const y=[n.sy+n.r+17,n.sy-n.r-9].find(y=>
          y>14&&y<height-6&&(n===active||(
            !labels.some(l=>l.left<x+half&&x-half<l.right&&l.top<y+6&&y-14<l.bottom)&&
            !nodes.some(other=>Math.abs(other.sx-x)<half+other.r&&Math.abs(other.sy-y+4)<other.r+10))))
        if(!y)continue
        labels.push({node:n,left:x-half,right:x+half,top:y-14,bottom:y+6})
        ctx.fillStyle=n===active?purple:color('ink')
        ctx.strokeText(label,x,y);ctx.fillText(label,x,y)
      }
      ctx.lineWidth=1
    }
    function size(){
      if(!canvas.isConnected){observer.disconnect();return}
      if(!canvas.clientWidth)return
      const ratio=Math.min(2,window.devicePixelRatio||1)
      width=canvas.clientWidth;height=canvas.clientHeight
      canvas.width=width*ratio;canvas.height=height*ratio
      ctx.setTransform(ratio,0,0,ratio,0,0)
      fit(order);redraw()
    }
    const observer=new ResizeObserver(size)
    order.forEach((n,i)=>{
      n.x=76*Math.sqrt(i)*Math.cos(i*2.4)
      n.y=66*Math.sqrt(i)*Math.sin(i*2.4)
    })
    details();size();observer.observe(canvas)
    // Relaja el grafo en tandas cortas. Se detiene al empezar a explorarlo.
    let steps=nodes.length>300?24:60
    function layout(){
      if(!canvas.isConnected||selected||drag||hover||!steps)return
      const end=performance.now()+6
      do{relax(nodes,edges);steps--}while(steps&&performance.now()<end)
      fit(order);redraw()
      if(steps)requestAnimationFrame(layout)
    }
    layout()
  }

  // Los resortes acercan vecinos. Una cuadrícula limita la repulsión a puntos próximos.
  function relax(nodes,edges){
    const cells=new Map()
    for(const a of nodes){
      a.dx=-.009*a.x;a.dy=-.009*a.y
      const x=Math.floor(a.x/150),y=Math.floor(a.y/150),key=y*10000+x
      for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
        const near=cells.get(key+i*10000+j)
        if(!near)continue
        for(const b of near){
          const dx=a.x-b.x,dy=a.y-b.y,d=Math.hypot(dx,dy)||1
          if(d<150){
            const f=.09*(150-d)/d
            a.dx+=dx*f;a.dy+=dy*f;b.dx-=dx*f;b.dy-=dy*f
          }
        }
      }
      if(!cells.has(key))cells.set(key,[])
      cells.get(key).push(a)
    }
    for(const [a,b] of edges){
      const dx=a.x-b.x,dy=a.y-b.y
      const f=.09*(1-100/(Math.hypot(dx,dy)||1))
      a.dx-=dx*f;a.dy-=dy*f;b.dx+=dx*f;b.dy+=dy*f
    }
    for(const n of nodes){
      const speed=16/Math.max(16,Math.hypot(n.dx,n.dy))
      n.x+=n.dx*speed;n.y+=n.dy*speed
    }
  }
  return {render}
})()
