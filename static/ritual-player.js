(() => {
  const byId = id => document.getElementById(id);
  const body = document.body, canvas = document.querySelector('canvas'), ctx = canvas.getContext('2d');
  const name = byId('name'), reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  // Небо (сияние, звёзды) рисуется на отдельном холсте позади текста; передний холст — звёзды-ноты и финал.
  const back=document.createElement('canvas');back.className='sky-back';back.setAttribute('aria-hidden','true');
  document.body.insertBefore(back,document.body.firstChild);
  const bctx=back.getContext('2d');
  const AB=document.createElement('canvas'),actx=AB.getContext('2d');   // сияние в 1/8 разрешения: растянутое, оно само мягко размывается
  const rnd=Math.random;
  const TINTS=['235,240,255','190,214,255','255,226,188'];
  function sprite(rgb){
    const c=document.createElement('canvas');c.width=c.height=64;
    const g=c.getContext('2d'),r=g.createRadialGradient(32,32,0,32,32,32);
    r.addColorStop(0,'rgba(255,255,255,1)');r.addColorStop(.1,'rgba('+rgb+',.85)');r.addColorStop(.32,'rgba('+rgb+',.22)');r.addColorStop(1,'rgba('+rgb+',0)');
    g.fillStyle=r;g.fillRect(0,0,64,64);return c;
  }
  const GLOW=TINTS.map(sprite);
  const stars=Array.from({length:Math.round(150+Math.min(innerWidth*innerHeight/9000,170))},()=>{
    const big=rnd()<.1,t=rnd()<.22?2:rnd()<.45?1:0;
    return {x:rnd(),y:rnd(),r:big?.9+rnd()*1.1:.3+rnd()*.75,a:big?.75+rnd()*.25:.22+rnd()*.5,sp:.0005+rnd()*.0024,ph:rnd()*6.3,t,big};
  });
  // A slanting band of distant stars keeps the foreground lettering legible.
  const dust = Array.from({length:550}, () => {
    const x=Math.random(), spread=(Math.random()+Math.random()+Math.random()-1.5)*.16;
    return [x,.70-x*.51+spread,Math.random()*.85+.15,Math.random()*.35+.08];
  });
  const rays = Array.from({length:22},()=>[Math.random()*Math.PI*2,Math.random(),Math.random()]);
  let sounded=false;
  let particles=[], origin, elapsed=-1, epoch=0, width,height,scale, latest, audio=window.ritualAudio;
  const clamp = v => Math.max(0,Math.min(1,v));
  const ease = v => { v=clamp(v); return v*v*(3-2*v) };
  function resize(){
    width=innerWidth;height=innerHeight;scale=Math.min(devicePixelRatio,2);
    canvas.width=width*scale;canvas.height=height*scale;ctx.setTransform(scale,0,0,scale,0,0);
    back.width=width*scale;back.height=height*scale;bctx.setTransform(scale,0,0,scale,0,0);
    AB.width=Math.max(40,Math.ceil(width/8));AB.height=Math.max(30,Math.ceil(height/8));
  }
  resize();addEventListener('resize',resize);
  // Тихий режим: звук идёт только с телевизора (решает Мастер; приходит с сервера и может поменяться на ходу).
  let quiet=body.dataset.quiet==='1';
  // Экран планшета не гаснет, пока идёт сбор: иначе опрос сервера остановится и финал можно проспать.
  let wake=null;
  function keepAwake(){
    if(wake||document.hidden||!('wakeLock' in navigator))return;
    navigator.wakeLock.request('screen').then(lock=>{wake=lock;lock.addEventListener('release',()=>{wake=null})}).catch(()=>{});
  }
  keepAwake();
  document.addEventListener('visibilitychange',keepAwake);
  document.addEventListener('pointerdown',keepAwake);
  function tone(notes){
    if(quiet)return;
    try{
      audio ||= new AudioContext();
      audio.resume().then(()=>notes.forEach(([hz,delay,duration])=>{
        const osc=audio.createOscillator(),gain=audio.createGain(),t=audio.currentTime+delay;
        osc.frequency.value=hz;gain.gain.setValueAtTime(.001,t);
        gain.gain.exponentialRampToValueAtTime(.208,t+.025);
        gain.gain.exponentialRampToValueAtTime(.001,t+duration);
        osc.connect(gain).connect(audio.destination);osc.start(t);osc.stop(t+duration);
      })).catch(()=>{});
    }catch{}
  }
  const arrivalKey='ritual-arrival-'+body.dataset.run+'-'+body.dataset.user;
  if(!sessionStorage.getItem(arrivalKey)&&body.dataset.phase==='gather'){
    tone([[440,0,.35],[660,.11,.65],[990,.24,.65]]);sessionStorage.setItem(arrivalKey,'1');
  }
  function ignition(t){
    origin=name.getBoundingClientRect();
    const mask=document.createElement('canvas');
    mask.width=Math.ceil(origin.width);mask.height=Math.ceil(origin.height);
    const ink=mask.getContext('2d'),style=getComputedStyle(name);
    ink.font=style.fontWeight+' '+style.fontSize+' '+style.fontFamily;
    ink.textAlign='center';ink.textBaseline='middle';
    ink.fillText(name.textContent,mask.width/2,mask.height/2,mask.width);
    const data=ink.getImageData(0,0,mask.width,mask.height).data;
    for(let y=0;y<mask.height;y+=2)for(let x=0;x<mask.width;x+=2){
      if(data[(y*mask.width+x)*4+3]>70)particles.push([x-mask.width/2,y-mask.height/2,Math.random()]);
    }
    epoch=performance.now()-t*1000;elapsed=t;body.classList.add('ending');
    if(t<1)tone([[392,0,.8],[494,.17,.8],[587,.34,1],[196,.55,1.6]]);
  }
  function next(){
    byId('welcome').hidden=true;byId('next').hidden=false;
    byId('learn').hidden=latest?.phase!=='learn';
    byId('hold').hidden=!byId('learn').hidden;
  }
  // Формы уходят на сервер без перезагрузки, чтобы показать отказ прямо у поля: refusal(ответ) → [поле, текст]
  function send(form,refusal){
    const button=form.querySelector('button:not([type=button])');
    form.addEventListener('submit',async e=>{
      e.preventDefault();
      button.disabled=true;
      try{
        const response=await fetch(location.href,{method:'POST',body:new FormData(form)});
        if(response.status===400){const [field,text]=await refusal(response);field.setCustomValidity(text);field.reportValidity();return}
        location.replace(response.ok?response.url:'/ritual');
      }catch{location.reload()}finally{button.disabled=false}
    });
    // исправляют любое поле — отказ снимается со всех: «пароли не совпадают» чинится с обеих сторон
    form.addEventListener('input',()=>[...form.elements].forEach(field=>field.setCustomValidity('')));
  }
  const fields=byId('password').elements;
  send(byId('learn'),async response=>[byId('learn').elements.name,await response.text()]);      // «Как к вам обращаться?»
  send(byId('password'),async response=>{const {field,error}=await response.json();return [fields[field],error]});

  /* ---------- Небо ожидания: северное сияние, живые звёзды и звёзды-ноты ----------
     Сияние — светящиеся ленты-занавесы, которые медленно колышутся; от касания они вспыхивают, вытягиваются и сдвигаются
     волной (по мотивам Aurora Background из каталога ui-motion-prompts.pages.dev). Звёзды мерцают, изредка падает звезда.
     Девять ярких звёзд-нот сложены в два созвездия: тронь звезду — прозвучит нота; веди пальцем по звёздам или нажимай
     одну за другой — между ними протянется золотая нить, а через мгновение по нитям пробежит свет и сыграется мелодия. */
  const NOTE_HZ=[261.63,293.66,329.63,392,440,523.25,587.33,659.25,784];
  const NOTE_TINT=['150,200,255','165,205,255','185,212,255','205,218,250','225,222,235','245,225,210','255,222,180','255,214,160','255,205,140'];
  const notes=[[.12,.24],[.27,.12],[.44,.21],[.62,.11],[.79,.2],[.91,.34],[.16,.8],[.47,.9],[.83,.8]].map((p,i)=>({
    x:p[0],y:p[1],hz:NOTE_HZ[i],phase:i*1.3,pulse:0,rgb:NOTE_TINT[i],spr:sprite(NOTE_TINT[i])
  }));
  const GUIDE=[[0,1],[1,2],[2,3],[3,4],[4,5],[6,7],[7,8]];        // контуры созвездий — еле заметный пунктир
  const links=[], ripples=[], flows=[];
  let chain={idx:[],last:0,timer:0}, melody=null, down=false, ambientAt=performance.now()+3500, ambientStep=-1;
  let surge=0, push=0, pushV=0;
  const sx=n=>n.x*width, sy=n=>n.y*height;
  function nearest(px,py,r){
    let best=-1,bd=r*r;
    notes.forEach((n,i)=>{const d=(sx(n)-px)**2+(sy(n)-py)**2;if(d<bd){bd=d;best=i}});
    return best;
  }
  function sing(i){
    notes[i].pulse=1;
    tone([[notes[i].hz,0,1.1],[notes[i].hz*2,0.01,.5]]);
    if(navigator.vibrate)try{navigator.vibrate(8)}catch{}
  }
  function touchStar(i,now){
    if(now-chain.last>2600){chain.idx=[]}
    const prev=chain.idx[chain.idx.length-1];
    if(prev===i)return;
    sing(i);
    if(prev!==undefined)links.push({a:prev,b:i,born:now});
    chain.idx.push(i);chain.last=now;
    clearTimeout(chain.timer);
    if(chain.idx.length>=3)chain.timer=setTimeout(()=>{
      melody={seq:chain.idx.slice(),t0:performance.now(),step:-1};chain.idx=[];
    },1400);
  }
  function interactive(el){return el&&el.closest&&el.closest('button,input,summary,a,label,form,details,select,textarea')}
  document.addEventListener('pointerdown',e=>{
    if(elapsed>=0||interactive(e.target))return;
    down=true;const now=performance.now(),i=nearest(e.clientX,e.clientY,46);
    ripples.push({x:e.clientX,y:e.clientY,t0:now,big:i<0?.6:1,rgb:i<0?'200,230,255':notes[i].rgb});
    surge=Math.min(1.6,surge+(i<0?.8:1));pushV+=(e.clientX<width/2?1:-1)*.05;
    if(i>=0)touchStar(i,now);
  });
  document.addEventListener('pointermove',e=>{
    if(!down||elapsed>=0)return;
    const i=nearest(e.clientX,e.clientY,34);
    if(i>=0&&chain.idx[chain.idx.length-1]!==i)touchStar(i,performance.now());
  });
  ['pointerup','pointercancel'].forEach(t=>document.addEventListener(t,()=>{down=false}));

  /* сияние: каждая лента — ряд вертикальных «занавесов» с ярким нижним краем */
  const BANDS=[
    {rgb:[64,236,186],y:.26,amp:.05,h:.24,k:1.4,sp:.00012,ph:0,str:.78},
    {rgb:[78,168,255],y:.37,amp:.06,h:.3,k:1.9,sp:-.00009,ph:2.1,str:.66},
    {rgb:[150,104,255],y:.47,amp:.07,h:.26,k:1.15,sp:.00007,ph:4.2,str:.55},
    {rgb:[70,226,160],y:.16,amp:.035,h:.15,k:2.6,sp:.00016,ph:1.3,str:.4}
  ];
  BANDS.forEach(b=>{
    const c=document.createElement('canvas');c.width=1;c.height=64;
    const g=c.getContext('2d'),l=g.createLinearGradient(0,0,0,64),rgb=b.rgb.join(',');
    l.addColorStop(0,'rgba('+rgb+',0)');l.addColorStop(.45,'rgba('+rgb+',.12)');l.addColorStop(.7,'rgba('+rgb+',.5)');
    l.addColorStop(.8,'rgba('+rgb+',.95)');l.addColorStop(.84,'rgba(225,255,245,.8)');l.addColorStop(.9,'rgba('+rgb+',.35)');l.addColorStop(1,'rgba('+rgb+',0)');
    g.fillStyle=l;g.fillRect(0,0,1,64);b.spr=c;
  });
  function drawAurora(now,alpha){
    if(alpha<=0)return;
    const W=AB.width,H=AB.height,t=reduced?0:now;
    surge*=.976;push+=pushV;pushV*=.94;
    actx.clearRect(0,0,W,H);actx.globalCompositeOperation='lighter';
    for(const b of BANDS){
      const wv=1+surge*.9;
      for(let x=0;x<W;x++){
        const u=x/W;
        const yc=(b.y+b.amp*wv*Math.sin(u*6.283*b.k+t*b.sp*6+b.ph+push)+b.amp*.45*Math.sin(u*6.283*b.k*2.3-t*b.sp*9+b.ph))*H;
        const hh=b.h*H*(1+surge*.6)*(.75+.25*Math.sin(u*9+t*.0004+b.ph));
        const streak=.18+.82*Math.pow(.5+.5*Math.sin(u*47+t*.0011*(b.sp>0?1:-1)+b.ph*3),2);
        actx.globalAlpha=Math.min(1,b.str*streak*(.5+.55*surge))*alpha;
        actx.drawImage(b.spr,x,yc-hh*.85,1.4,hh);
      }
    }
    actx.globalCompositeOperation='source-over';actx.globalAlpha=1;
    bctx.save();bctx.globalCompositeOperation='lighter';bctx.imageSmoothingEnabled=true;bctx.imageSmoothingQuality='high';
    bctx.drawImage(AB,0,0,width,height);bctx.restore();
  }

  /* звёздное небо и падающие звёзды */
  let shoot=null, shootAt=performance.now()+5000;
  function drawSky(now){
    for(const [x,y,r,a] of dust){bctx.fillStyle='rgba(163,185,229,'+a*.75+')';bctx.fillRect(x*width,y*height,r,r)}
    for(const s of stars){
      const tw=reduced?.8:.5+.5*Math.sin(now*s.sp+s.ph),x=s.x*width,y=s.y*height;
      if(s.big){const R=s.r*6*(.75+.45*tw);bctx.globalAlpha=s.a*(.45+.55*tw);bctx.drawImage(GLOW[s.t],x-R,y-R,R*2,R*2);bctx.globalAlpha=1}
      else{bctx.fillStyle='rgba('+TINTS[s.t]+','+s.a*(.35+.65*tw)+')';bctx.beginPath();bctx.arc(x,y,s.r,0,6.283);bctx.fill()}
    }
    if(reduced)return;
    if(!shoot&&now>shootAt){const a=.3+rnd()*.35,dir=rnd()<.5;shoot={x:width*(dir?.1+rnd()*.5:.4+rnd()*.5),y:height*rnd()*.4,a:dir?a:Math.PI-a,t0:now,len:90+rnd()*120}}
    if(shoot){
      const k=(now-shoot.t0)/950;
      if(k>=1){shoot=null;shootAt=now+7000+rnd()*10000;return}
      const d=k*Math.min(width,900)*.45,hx=shoot.x+Math.cos(shoot.a)*d,hy=shoot.y+Math.sin(shoot.a)*d;
      const tx=hx-Math.cos(shoot.a)*shoot.len*Math.min(1,k*3),ty=hy-Math.sin(shoot.a)*shoot.len*Math.min(1,k*3),o=Math.sin(k*Math.PI);
      const g=bctx.createLinearGradient(hx,hy,tx,ty);g.addColorStop(0,'rgba(255,250,235,'+o+')');g.addColorStop(1,'rgba(160,200,255,0)');
      bctx.strokeStyle=g;bctx.lineWidth=1.7;bctx.lineCap='round';bctx.beginPath();bctx.moveTo(hx,hy);bctx.lineTo(tx,ty);bctx.stroke();
      bctx.globalAlpha=o;bctx.drawImage(GLOW[0],hx-7,hy-7,14,14);bctx.globalAlpha=1;
    }
  }

  /* звезда-нота: мягкое свечение, тонкие лучи-дифракции, яркое ядро */
  function drawStar(n,x,y,now){
    const tw=reduced?.5:.5+.5*Math.sin(now*.0019+n.phase),p=n.pulse,R=24+8*tw+p*42;
    ctx.globalAlpha=.95;ctx.drawImage(n.spr,x-R,y-R,R*2,R*2);ctx.globalAlpha=1;
    const L=17+9*tw+p*36;
    ctx.save();ctx.translate(x,y);ctx.rotate(reduced?0:Math.sin(now*.00035+n.phase)*.09);
    for(let k=0;k<8;k++){
      const len=k%2?L*.4:L;
      const g=ctx.createLinearGradient(0,0,0,-len);
      g.addColorStop(0,'rgba(255,253,240,.95)');g.addColorStop(.35,'rgba('+n.rgb+',.5)');g.addColorStop(1,'rgba('+n.rgb+',0)');
      ctx.fillStyle=g;ctx.beginPath();ctx.moveTo(-1.25,0);ctx.lineTo(0,-len);ctx.lineTo(1.25,0);ctx.closePath();ctx.fill();
      ctx.rotate(Math.PI/4);
    }
    ctx.restore();
    ctx.fillStyle='#fffdf2';ctx.beginPath();ctx.arc(x,y,2.1+p*2.4+tw*.5,0,6.283);ctx.fill();
  }
  function seg(a,b,from,to){            // отрезок между звёздами, укороченный у самих звёзд
    const ax=sx(a),ay=sy(a),bx=sx(b),by=sy(b),d=Math.hypot(bx-ax,by-ay)||1,ux=(bx-ax)/d,uy=(by-ay)/d,gap=Math.min(18,d/3);
    const s=gap+(d-2*gap)*from,e=gap+(d-2*gap)*to;
    return [ax+ux*s,ay+uy*s,ax+ux*e,ay+uy*e];
  }
  function drawNotes(now){
    // «волна приглашения»: пока небо никто не трогает, звёзды по очереди вспыхивают сами
    if(!reduced&&now>ambientAt&&now-chain.last>4000){
      if(ambientStep<0)ambientStep=0;
      const due=ambientAt+ambientStep*140;
      if(now>=due){notes[ambientStep].pulse=Math.max(notes[ambientStep].pulse,.7);ambientStep++}
      if(ambientStep>=notes.length){ambientStep=-1;ambientAt=now+9000}
    }
    if(melody){
      const step=Math.floor((now-melody.t0)/300);
      if(step!==melody.step&&step<melody.seq.length){
        if(step>0)flows.push({a:melody.seq[step-1],b:melody.seq[step],born:now});
        melody.step=step;sing(melody.seq[step]);
      }
      if(step>=melody.seq.length+1)melody=null;
    }
    ctx.save();ctx.globalCompositeOperation='lighter';ctx.lineCap='round';
    // контуры созвездий
    ctx.setLineDash([2,7]);ctx.strokeStyle='rgba(200,216,255,.16)';ctx.lineWidth=1;
    for(const [a,b] of GUIDE){const [x1,y1,x2,y2]=seg(notes[a],notes[b],0,1);ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke()}
    ctx.setLineDash([]);
    // нити, протянутые игроком: рисуются от звезды к звезде, потом медленно гаснут
    for(let k=links.length-1;k>=0;k--){
      const l=links[k],age=now-l.born,life=1-age/9000;
      if(life<=0){links.splice(k,1);continue}
      const grow=ease(age/260),[x1,y1,x2,y2]=seg(notes[l.a],notes[l.b],0,grow);
      ctx.strokeStyle='rgba(255,214,140,'+.2*life+')';ctx.lineWidth=7;ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke();
      ctx.strokeStyle='rgba(255,244,214,'+.8*life+')';ctx.lineWidth=1.6;ctx.stroke();
      if(grow<1){ctx.drawImage(notes[l.b].spr,x2-10,y2-10,20,20)}
    }
    // во время мелодии по нитям бежит свет
    for(let k=flows.length-1;k>=0;k--){
      const f=flows[k],t=(now-f.born)/280;
      if(t>=1){flows.splice(k,1);continue}
      const [,,x,y]=seg(notes[f.a],notes[f.b],0,ease(t));
      ctx.globalAlpha=1-t*.3;ctx.drawImage(notes[f.b].spr,x-16,y-16,32,32);ctx.globalAlpha=1;
    }
    // круги от касаний
    for(let k=ripples.length-1;k>=0;k--){
      const r=ripples[k],t=(now-r.t0)/1500;
      if(t>=1){ripples.splice(k,1);continue}
      const e=1-Math.pow(1-t,3);
      ctx.strokeStyle='rgba('+r.rgb+','+(1-t)*.55*r.big+')';ctx.lineWidth=1.6;ctx.beginPath();ctx.arc(r.x,r.y,8+e*95*r.big,0,6.283);ctx.stroke();
      if(t>.12){const t2=(t-.12)/.88,e2=1-Math.pow(1-t2,3);ctx.strokeStyle='rgba('+r.rgb+','+(1-t2)*.3*r.big+')';ctx.lineWidth=1;ctx.beginPath();ctx.arc(r.x,r.y,6+e2*60*r.big,0,6.283);ctx.stroke()}
    }
    notes.forEach((n,i)=>{
      n.pulse=Math.max(0,n.pulse-.016);
      const x=sx(n),y=sy(n);
      // мягкий ореол-приглашение: звёзды по очереди «дышат» кольцом — их хочется тронуть
      if(!reduced){const c=((now+i*640)%5600)/1700;if(c<1){ctx.strokeStyle='rgba('+n.rgb+','+(.38*(1-c))+')';ctx.lineWidth=1.2;ctx.beginPath();ctx.arc(x,y,10+c*34,0,6.283);ctx.stroke()}}
      drawStar(n,x,y,now);
    });
    ctx.restore();
  }
  function frame(now){
    ctx.clearRect(0,0,width,height);bctx.clearRect(0,0,width,height);
    drawAurora(now,elapsed<0?1:Math.max(0,1-(now-epoch)/1000/1.2));
    drawSky(now);
    if(elapsed<0)drawNotes(now);
    if(elapsed>=0){
      const t=(now-epoch)/1000, cx=width/2,cy=height/2;
      if(t>=1.1)body.classList.add('shed');
      if(!reduced && t<5){
        const move=ease(t/2),fold=ease((t-2)/2.5),ox=origin.left+origin.width/2,oy=origin.top+origin.height/2;
        for(const [x,y,seed] of particles){
          const angle=fold*(2+seed*3),k=(1+.45*move)*(1-fold);
          ctx.fillStyle=seed>.5?'#ffe7a8':'#edbd61';
          ctx.fillRect(ox+(cx-ox)*move+(x*Math.cos(angle)-y*Math.sin(angle))*k,oy+(cy-oy)*move+(x*Math.sin(angle)+y*Math.cos(angle))*k,2,2);
        }
      }
      if(t>3.4 && t<8.8&&!reduced){
        const power=ease((t-3.4)/4),r=4+power*(31+6*Math.sin(t*t));
        ctx.save();ctx.translate(cx,cy);ctx.rotate(t*.3);
        const glow=ctx.createRadialGradient(0,0,0,0,0,r*4);
        glow.addColorStop(0,'#fff7c9');glow.addColorStop(.14,'#f7cf80');glow.addColorStop(1,'transparent');
        ctx.fillStyle=glow;ctx.fillRect(-4*r,-4*r,8*r,8*r);
        ctx.fillStyle='#fff8d7';ctx.beginPath();
        for(let i=0;i<16;i++){const a=i*Math.PI/8,len=i%2?r*.16:i%4?r*.65:r*1.7;ctx.lineTo(Math.cos(a)*len,Math.sin(a)*len)}
        ctx.closePath();ctx.fill();
        // Thin diffraction spikes with a warm core and cool outer light.
        for(let i=0;i<4;i++){
          ctx.rotate(Math.PI/2);
          const beam=ctx.createLinearGradient(0,0,0,-r*5);
          beam.addColorStop(0,'rgba(255,252,224,.85)');
          beam.addColorStop(.4,'rgba(255,216,151,.35)');
          beam.addColorStop(1,'rgba(164,198,255,0)');
          ctx.fillStyle=beam;ctx.beginPath();ctx.moveTo(-r*.085,0);
          ctx.quadraticCurveTo(-1,-r,0,-r*5);ctx.quadraticCurveTo(1,-r,r*.085,0);ctx.fill();
        }
        for(const [angle,offset,size] of rays){let k=(t*.95+offset)%1;ctx.strokeStyle='rgba(255,218,142,'+Math.sin(k*Math.PI)*power+')';ctx.beginPath();const d=r+k*k*width*.4;ctx.moveTo(Math.cos(angle)*d,Math.sin(angle)*d);ctx.lineTo(Math.cos(angle)*(d+size*r),Math.sin(angle)*(d+size*r));ctx.stroke()}
        ctx.restore();
      }
      if(t>=8){
        if(!sounded && t<8.3){sounded=true;tone([[130.81,0,1.3],[392,.04,1.1],[784,.09,1.4]])}
        const radius=Math.max(1,Math.hypot(width,height)*ease((t-8)/.85));
        if(t>=8.85){byId('welcome').hidden=true;byId('next').hidden=false;}
        // при «меньше движения» — мягкое высветление вместо белой вспышки на весь экран
        ctx.globalAlpha=(1-ease((t-8.85)/1.15))*(reduced?.3:1);
        const wave=ctx.createRadialGradient(cx,cy,0,cx,cy,radius);
        wave.addColorStop(0,'#fffdf9');wave.addColorStop(.84,'#fffdf9');
        wave.addColorStop(.94,'#fff0c8');wave.addColorStop(1,'rgba(255,211,144,0)');
        ctx.fillStyle=wave;ctx.fillRect(0,0,width,height);ctx.globalAlpha=1;
        if(t>=10)elapsed=-2;
      }
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  function display(d){
    latest=d;
    if(typeof d.quiet==='boolean')quiet=d.quiet;
    const me=d.players?.find(player=>player.id===body.dataset.user);
    if(me && !body.classList.contains('ending')) name.textContent=me.name+'!';
    if(me) byId('my-name').textContent=me.name;
    // сколько уже собралось — без имён тех, кто ещё в пути
    if(d.players&&byId('count')){
      const here=d.players.filter(p=>p.joined).length,all=d.players.length;
      byId('count').textContent=here>=all?'Все в сборе':'Собралось '+here+' из '+all;
    }
    // подсказки Мастера внизу экрана: общая по порядку входа и личная; Мастер может поправить их на ходу
    if(Array.isArray(d.hints)){
      const box=byId('hint'),text=d.hints.join('\n');
      if(box.dataset.text!==text){
        const first=box.dataset.text===undefined;
        box.dataset.text=text;box.replaceChildren(...d.hints.map(h=>{const p=document.createElement('p');p.textContent=h;return p}));
        box.hidden=!d.hints.length||d.phase!=='gather'&&d.phase!=='finale';
        if(!first&&d.hints.length){box.classList.remove('fresh');void box.offsetWidth;box.classList.add('fresh')}
      }
      if(d.phase!=='gather'&&d.phase!=='finale')box.hidden=true;
    }
    // сбор окончен (или репетиция вернулась к подготовке) — туда, куда ведёт сайт: «Отряд» идущей кампании или «Кампании»
    if(d.phase==='done'||d.phase==='draft'){location.replace(d.go||'/');return}
    if(['password','ready','away'].includes(d.stage)){
      byId('welcome').hidden=byId('next').hidden=true;
      byId('password').hidden=d.stage!=='password';byId('ready').hidden=d.stage==='password';return;
    }
    if(d.phase==='finale'&&d.elapsed>=0&&d.elapsed<10&&elapsed===-1)ignition(d.elapsed);
    if((d.phase==='learn'||d.phase==='finale'&&d.elapsed>=10)&&elapsed<0)next();
  }
  async function poll(){
    try{
      const response=await fetch('/ritual/state');
      // сбор вернули к началу или вход устарел — сервер отправляет на страницу входа
      if(response.redirected&&new URL(response.url).pathname==='/login'){location.replace('/login');return}
      if(response.ok)display(await response.json());
    }finally{setTimeout(poll,850)}
  }
  poll();
})();
