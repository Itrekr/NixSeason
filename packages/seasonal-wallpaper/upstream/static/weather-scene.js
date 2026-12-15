/* Weather geometry is procedural, not a reconstruction of actual cloud positions.
 * All paths share a 580 x 240 coordinate system and are scaled uniformly.
 * Model quantities are independent: cover, liquid/snow rate and wind. */
(function(root){
  'use strict';
  const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
  const number=(n,fallback=0)=>typeof n==='number'&&Number.isFinite(n)?n:fallback;
  const frac=n=>n-Math.floor(n);
  const fairPaths=["M52 165 C31 152 42 115 70 107 C92 99 104 104 116 110 C115 80 144 52 177 59 C193 31 249 34 271 71 C300 51 353 59 374 97 C405 70 457 82 465 119 C497 108 529 125 529 151 C536 177 509 195 481 190 L107 194 C82 195 60 188 52 165 Z","M49 160 C32 139 48 119 73 117 C89 83 119 75 143 91 C162 53 213 53 235 88 C269 41 328 54 344 95 C381 82 420 102 426 119 C458 105 506 122 515 154 C521 181 496 190 468 191 L108 191 C83 195 57 183 49 160 Z","M55 166 C34 153 42 123 68 116 C80 102 101 95 121 103 C139 68 172 65 194 84 C213 45 277 43 298 86 C325 65 363 69 385 101 C411 92 445 104 458 127 C491 117 527 134 525 161 C520 187 488 192 463 190 L105 191 C82 193 61 184 55 166 Z","M44 167 C30 149 42 124 71 119 C89 89 127 76 155 99 C183 64 233 65 251 96 C275 49 325 43 352 88 C389 67 432 90 444 116 C492 110 534 132 525 166 C516 189 488 196 457 193 L101 191 C72 190 52 185 44 167 Z","M60 165 C46 142 59 117 88 117 C102 88 139 83 161 101 C182 54 245 47 274 82 C307 47 363 55 378 102 C418 91 459 103 476 126 C507 124 531 143 520 171 C509 189 487 193 463 191 L107 194 C84 193 69 183 60 165 Z"];
  const rainPaths=[
    'M43 171 C26 153 38 127 64 116 C72 92 94 82 118 88 C127 61 153 47 181 59 C193 30 242 26 269 56 C295 47 329 61 343 86 C374 66 410 81 427 106 C466 94 516 113 530 141 C545 166 526 191 493 193 L87 193 C63 193 48 185 43 171 Z',
    'M40 166 C28 142 47 118 75 110 C92 83 126 80 150 94 C158 66 189 55 215 68 C235 30 287 30 313 65 C342 46 385 65 397 96 C431 82 468 102 481 117 C511 109 540 139 530 164 C524 185 506 193 478 193 L88 193 C62 193 43 184 40 166 Z',
    'M48 174 C33 153 43 124 72 117 C86 91 113 85 138 96 C153 67 183 59 207 71 C229 44 260 40 285 57 C309 27 359 39 378 78 C409 68 445 88 455 111 C495 102 529 126 530 152 C534 177 512 192 482 194 L94 194 C70 194 51 185 48 174 Z'
  ];
  function weatherModel(data={}){
    const condition=['clear','partly-cloudy','cloudy','fog','rain','storm','snow'].includes(data.condition)?data.condition:'clear';
    const fallback={clear:0,'partly-cloudy':40,cloudy:95,fog:60,rain:80,storm:90,snow:80};
    const rate=clamp(number(data.precipitation_rate_mmh,number(data.precipitation_mm)*4),0,100);
    const rain=clamp(number(data.rain_rate_mmh,condition==='snow'?0:rate),0,100);
    const snow=clamp(number(data.snow_rate_mmh,condition==='snow'?rate:0),0,100);
    const wet=rain>0||snow>0;
    const cover=clamp(number(data.cloud_cover,fallback[condition]),wet?5:0,100);
    return {condition,cover,rain,snow,wind:clamp(number(data.wind_ms,number(data.wind_kmh)/3.6),0,60),
      showers:number(data.showers_rate_mmh)>0||[80,81,82,85,86].includes(data.weather_code),wet};
  }
  function particleDensity(rate,snow=false){
    return rate<=0?0:Math.min(snow?120:260,Math.max(1,Math.round((snow?120:260)*Math.pow(rate/20,.78))));
  }
  function cloudSpeed(wind){return .004+.0018*wind+.00012*wind*wind;}
  function cloudLayout(model){
    const f=model.cover/100;if(!f)return [];
    const count=Math.max(1,Math.ceil(f*12));
    // Steady precipitation and dense overcast are coherent cloud fields.
    // In a broken sky only some clouds need emit, but they share the same light.
    const local=model.cover<70&&(model.showers||model.condition==='storm'||model.cover<45);
    const emitters=model.wet?Math.max(1,local?Math.ceil(count*(.50+.35*Math.min(1,(model.rain+model.snow)/8))):count):0;
    return Array.from({length:count},(_,i)=>{
      const r=frac(i*.618033+.21);
      const emit=model.wet&&Math.floor((i+1)*emitters/count)>Math.floor(i*emitters/count);
      return {id:i,emit,variant:emit?i%rainPaths.length:i%fairPaths.length,
        scale:.86+r*.28,depth:[.84,1,1.16][i%3],
        slot:(i+.5)/count,altitude:.025+frac(i*.417+.05)*.115,travel:0};
    });
  }
  // Wrap the centre, not the whole bounding box. Draw matching edge copies;
  // an emitting cloud is never entirely absent from the visible periodic field.
  function cloudGeometry(c,model,W,H){
    const f=model.cover/100;
    const width=Math.min(W*(.17+.28*Math.pow(f,.75))*c.scale,H*.97*c.scale);
    const scale=width/580,height=240*scale;
    const center=frac(c.slot+c.travel)*W;
    const x=center-width*.5;
    const y=H*(c.altitude-(c.emit?.035:0))-height*.20;
    return [-W,0,W].map(offset=>({x:x+offset,y,width,height,scale}))
      .filter(g=>g.x+g.width>0&&g.x<W);
  }
  function visibleEmission(clouds,model,W,H,points){
    return clouds.filter(c=>c.emit).flatMap(c=>cloudGeometry(c,model,W,H)
      .flatMap(g=>points[c.variant].map(([px,py])=>({x:g.x+px*g.scale,y:g.y+py*g.scale}))
      .filter(p=>p.x>=0&&p.x<W&&p.y>=0&&p.y<H)));
  }
  function cloudLighting(model,phase,flash=false){
    // Weather, daylight and optical thickness determine cloud colour.
    // Seasonal UI hues never enter the cloud lighting calculation.
    const bright={day:[238,241,245],dawn:[160,164,174],dusk:[163,162,171],night:[89,98,114]}[phase]||[238,241,245];
    if(flash)return {upper:[213,218,225],lower:[144,152,164]};
    const dark={day:[142,151,164],dawn:[113,121,135],dusk:[111,119,132],night:[67,77,92]}[phase]||[142,151,164];
    const storm=model.condition==='storm';
    const load=Math.min(1,(model.rain+model.snow)/8);
    const cover=model.cover/100;
    const shade=clamp(.06+.44*cover+(model.wet?.17+.22*load:0)+(storm?.16:0),0,.94);
    const upper=bright.map((v,i)=>Math.round(v+(dark[i]-v)*shade));
    const lower=upper.map((v,i)=>Math.round(v*(phase==='day'?.79:.76)+(i===2?3:0)));
    return {upper,lower};
  }
  function colour(rgb,factor){return 'rgb('+rgb.map(v=>Math.round(clamp(v*factor,0,255))).join(',')+')';}
  const exports={weatherModel,particleDensity,cloudSpeed,cloudLayout,cloudGeometry,visibleEmission,cloudLighting,fairPaths,rainPaths};
  if(typeof module!=='undefined'&&module.exports)module.exports=exports;
  root.NixSeasonWeatherModel=exports;
  if(typeof document==='undefined')return;
  class WeatherScene{
    constructor(canvas){
      this.canvas=canvas;this.ctx=canvas.getContext('2d');this.model=weatherModel();
      this.clouds=[];this.drops=[];this.sprites=new Map();this.frame=0;this.last=0;this.wind=0;this.paused=false;
      this.budget=[0,0];this.W=0;this.H=0;this.dpr=1;this.ready=false;
      this.reduced=matchMedia('(prefers-reduced-motion: reduce)');
      this.paths={fair:fairPaths.map(p=>new Path2D(p)),rain:rainPaths.map(p=>new Path2D(p))};
      this.probe=document.createElement('canvas').getContext('2d');
      this.emission=this.paths.rain.map(path=>{
        const pts=[];
        for(let x=120;x<=460;x+=10){
          for(let y=190;y>=100;y-=2){
            if(this.probe.isPointInPath(path,x,y-8)){pts.push([x,y-8]);break;}
          }
        }
        return pts;
      });
      this.resize=()=>{this.W=canvas.clientWidth;this.H=canvas.clientHeight;this.dpr=Math.min(2,window.devicePixelRatio||1);
        canvas.width=Math.max(1,Math.round(this.W*this.dpr));canvas.height=Math.max(1,Math.round(this.H*this.dpr));this.draw();};
      this.observer=new ResizeObserver(this.resize);this.observer.observe(canvas);
      this.reduced.addEventListener('change',()=>this.sync());
      document.addEventListener('visibilitychange',()=>this.sync());
      window.addEventListener('pagehide',()=>{cancelAnimationFrame(this.frame);this.frame=0;this.last=0;});
      window.addEventListener('pageshow',()=>this.sync());this.resize();
    }
    setWeather(data){
      const next=weatherModel(data);
      const old=this.model;
      const key=m=>[Math.ceil(m.cover/100*12),m.wet,m.condition,m.showers,m.cover].join(':');
      if(!this.ready||key(old)!==key(next)){
        const previous=this.clouds;
        this.clouds=cloudLayout(next);
        for(const c of this.clouds)if(previous[c.id])c.travel=previous[c.id].travel;
      }
      if(next.rain===0)this.drops=this.drops.filter(d=>d.snow);
      if(next.snow===0)this.drops=this.drops.filter(d=>!d.snow);
      const wasWet=this.ready&&old.wet;
      this.model=next;if(!this.ready)this.wind=next.wind;
      if(next.rain===0)this.budget[0]=0;
      if(next.snow===0)this.budget[1]=0;
      this.ready=true;
      // Establish falling precipitation immediately instead of waiting for an empty scene to fill.
      if(next.wet&&!wasWet&&this.W&&this.H){
        const duration=next.snow>0?7:1.35;
        for(let elapsed=0;elapsed<duration;elapsed+=.04)this.advance(.04);
      }
      this.draw();this.sync();
    }
    setPaused(paused){this.paused=Boolean(paused);this.sync();}
    sync(){
      if(this.paused||this.reduced.matches||document.hidden||!this.ready){
        if(this.frame)cancelAnimationFrame(this.frame);
        this.frame=0;this.last=0;this.draw();return;
      }
      if(!this.frame)this.frame=requestAnimationFrame(now=>this.tick(now));
    }
    tick(now){
      this.frame=0;if(this.paused||this.reduced.matches||document.hidden)return;
      if(this.last)this.advance(Math.min(.05,(now-this.last)/1000));
      this.last=now;this.draw();this.frame=requestAnimationFrame(n=>this.tick(n));
    }
    geometry(c){return cloudGeometry(c,this.model,this.W,this.H);}
    spawn(snow,points){
      if(this.drops.length>=380||!points.length)return;
      const {x,y}=points[Math.floor(Math.random()*points.length)];
      this.drops.push({x:x/this.W,y:y/this.H,snow,age:0,vy:snow?.07+Math.random()*.05:.65+Math.random()*.36,seed:Math.random()*10});
    }
    advance(dt){
      this.wind+=(this.model.wind-this.wind)*(1-Math.exp(-dt*3));
      for(const c of this.clouds)c.travel+=cloudSpeed(this.wind)*c.depth*dt;
      let points=null;
      for(let i=0;i<2;i++){
        const snow=i===1,rate=snow?this.model.snow:this.model.rain;
        this.budget[i]+=particleDensity(rate,snow)*dt/(snow?7:1.05);
        while(this.budget[i]>=1){if(!points)points=this.W&&this.H?visibleEmission(this.clouds,this.model,this.W,this.H,this.emission):[];this.spawn(snow,points);this.budget[i]--;}
      }
      for(const p of this.drops){p.age+=dt;p.y+=p.vy*dt;
        p.x+=(.005+this.wind*(p.snow?.009:.013))*dt;
        if(p.snow)p.x+=Math.sin(p.age*2+p.seed)*.013*dt;}
      this.drops=this.drops.filter(p=>p.y<1.08&&p.x<1.1&&p.age<18);
    }
    sprite(c,lighting){
      const key=[c.emit,c.variant,lighting.upper.join(','),lighting.lower.join(',')].join(':');
      if(this.sprites.has(key))return this.sprites.get(key);
      if(this.sprites.size>64)this.sprites.clear();
      const image=document.createElement('canvas');image.width=620;image.height=280;
      const g=image.getContext('2d');g.translate(20,20);
      const path=(c.emit?this.paths.rain:this.paths.fair)[c.variant];
      // A shared cloud-lighting field: only optical thickness and local shape
      // vary slightly. No independent white/grey or seasonal hue assignments.
      const factor=c.emit?.97:1;
      const gradient=g.createLinearGradient(0,38,0,195);
      gradient.addColorStop(0,colour(lighting.upper,factor));
      gradient.addColorStop(.52,colour(lighting.upper,factor*.96));
      gradient.addColorStop(1,colour(lighting.lower,factor));
      g.fillStyle=gradient;g.filter='blur(4px)';g.fill(path);
      g.save();g.clip(path);g.filter='none';
      // Subtle volumetric lobes, all illuminated from the upper left.
      for(let i=0;i<5;i++){
        const x=95+i*96+frac((i+1)*(c.variant+1)*.618)*36;
        const y=82+frac((i+2)*(c.variant+2)*.417)*47;
        const highlight=g.createRadialGradient(x-12,y-17,4,x,y,76);
        highlight.addColorStop(0,'rgba(255,255,255,.10)');
        highlight.addColorStop(.58,'rgba(255,255,255,.035)');
        highlight.addColorStop(1,'rgba(255,255,255,0)');
        g.fillStyle=highlight;g.fillRect(x-80,y-80,160,160);
      }
      const shadow=g.createLinearGradient(0,114,0,196);
      shadow.addColorStop(0,'rgba(0,0,0,0)');shadow.addColorStop(1,'rgba(0,0,0,.08)');
      g.fillStyle=shadow;g.fillRect(0,110,580,90);
      g.restore();
      this.sprites.set(key,image);return image;
    }
    draw(){
      if(!this.ctx||!this.W||!this.H)return;
      const ctx=this.ctx,W=this.W,H=this.H,m=this.model;
      ctx.setTransform(this.dpr,0,0,this.dpr,0,0);ctx.clearRect(0,0,W,H);
      const body=document.body,flash=body.classList.contains('lightning-flash'),day=body.dataset.phase==='day'||flash;
      const lighting=cloudLighting(m,body.dataset.phase,flash);
      // The diffuse deck has the same illumination as all its constituent clouds.
      if(m.cover>=85){
        const g=ctx.createLinearGradient(0,0,0,H*.28),rgb=lighting.upper;
        g.addColorStop(0,'rgba('+rgb.join(',')+','+(.38+(m.cover-85)/38)+')');
        g.addColorStop(.6,'rgba('+rgb.join(',')+',.25)');
        g.addColorStop(1,'rgba('+rgb.join(',')+',0)');ctx.fillStyle=g;ctx.fillRect(0,0,W,H*.28);
      }
      for(const p of this.drops){
        const x=p.x*W,y=p.y*H;ctx.globalAlpha=Math.min(1,p.age*(p.snow?3:12))*(.45+p.seed*.025);
        if(p.snow){ctx.fillStyle='#eceff4';ctx.beginPath();ctx.arc(x,y,1+p.seed*.14,0,Math.PI*2);ctx.fill();}
        else{
          const length=H*(.012+Math.min(m.rain/20,1)*.025);
          const dx=(.005+this.wind*.013)*W*length/(p.vy*H);
          ctx.strokeStyle=day&&m.cover<65?'#738ba3':'#d0e0ec';ctx.lineWidth=.85+Math.min(m.rain/20,1)*.4;
          ctx.beginPath();ctx.moveTo(x-dx,y-length);ctx.lineTo(x,y);ctx.stroke();
        }
      }
      ctx.globalAlpha=1;
      for(const c of this.clouds){
        const image=this.sprite(c,lighting);
        ctx.globalAlpha=.94;
        for(const g of this.geometry(c))ctx.drawImage(image,g.x-20*g.scale,g.y-20*g.scale,620*g.scale,280*g.scale);
      }
      ctx.globalAlpha=1;
    }
  }
  root.NixSeasonWeatherScene=WeatherScene;
})(typeof globalThis!=='undefined'?globalThis:this);
