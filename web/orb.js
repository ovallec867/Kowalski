// Un objeto de luz compuesto por cintas que se cruzan dentro de una esfera.
(() => {
  const canvas = document.querySelector('canvas'), c = canvas.getContext('2d')
  const reduce = matchMedia('(prefers-reduced-motion: reduce)')
  let last = -100
  const {sin, cos, PI} = Math
  function draw(ms) {
    requestAnimationFrame(draw)
    if (!canvas.offsetWidth || document.hidden || ms-last < 55 || (reduce.matches && last >= 0)) return
    last = ms
    const t = ms * .0006, listening = document.body.classList.contains('recording')
    c.setTransform(1,0,0,1,0,0)
    c.clearRect(0,0,560,560)
    c.translate(280,280)
    const size = 246 + 2*sin(t*2) + (listening ? 12*sin(12*t):0)
    c.scale(size,size)
    c.save()
    c.beginPath(); c.arc(0,0,1,0,2*PI); c.clip()
    function glow(x,y,r,...palette) {
      const g = c.createRadialGradient(x,y,0,x,y,r)
      palette.forEach((color,i) => g.addColorStop(i/(palette.length-1),color))
      c.fillStyle = g
      c.fillRect(-1,-1,2,2)
    }
    glow(.05,-.12,1.26,'#fffaff','#e0e4ff','#a6aaff','#7548f4','#b0abff')
    glow(-.76,-.46,1.4,'#a6feff','#61c8ffbb','#6a9dff00')
    glow(.78,-.34,1.3,'#f5a4ff','#d6a0ffb0','#9b56fb00')
    glow(.04,.8,1.1,'#6442eb','#683ffe88','#7b4aff00')
    for(let band=0;band<4;band++){
      c.save()
      c.rotate([-.38,.48,-.75,.14][band]+.24*sin(t+band))
      const g = c.createLinearGradient(-1,0,1,0)
      const colors = [
        ['#23c0ff','#8961ff','#fdacef'],['#98ffff','#fafaff','#e2cdff'],
        ['#453aff','#9546ff','#ffc9fb'],['#73c7ff','#ffffff','#f9d9ff']
      ][band]
      colors.forEach((col,i)=>g.addColorStop(i/2,col))
      c.strokeStyle=g
      for(let j=0;j<68;j++){
        const k=j/67, a=k*PI
        c.lineWidth=.0026+.002*sin(a)
        c.globalAlpha=(band===2?.62:.45)*(.4+.6*sin(a))
        c.beginPath()
        for(let i=0;i<=90;i++){
          const x=i/45-1, r=Math.sqrt(1-x*x)
          const y=r*(.45*sin(x*3.2+band*1.74+t*.8+a*.93)+.38*cos(a+band*.33)+.12*sin(x*5+t))
          c.lineTo(x,y)
        }
        c.stroke()
      }
      c.restore()
    }
    glow(-.29,-.76,.71,'#ffffffdb','#d5fcff66','#fff0')
    glow(.49,.37,.73,'#ffb7f97f','#ef94ff00')
    glow(0,0,1,'#fff0','#fff0','#fff0','#fff0','#fff0','#fff0','#f5f4ff35','#ffffffac')
    c.restore()
  }
  requestAnimationFrame(draw)
})()
