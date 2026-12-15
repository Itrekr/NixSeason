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
    // Increase count before scale. All silhouettes retain their original aspect ratio.
    const count=Math.max(1,Math.ceil(f*12));
    const local=model.showers||model.condition==='storm'||f<.65;
    const emitters=model.wet?Math.max(1,local?Math.ceil(count*.45):count):0;
    return Array.from({length:count},(_,i)=>{
      const r=frac(i*.618033+.21),emit=emitters>0&&(i*5%count<emitters);
      // A stable permutation is not coprime to every count; choose exact emitter count below.
      return {id:i,emit,variant:i%5,scale:.82+r*.36,depth:[.68,1,1.42][i%3],
        slot:(i+.5)/count,altitude:.015+frac(i*.417+.05)*.095,travel:0};
    }).map((c,i)=>({...c,emit:model.wet&&i<emitters,variant:i<emitters&&model.wet?i%rainPaths.length:i%fairPaths.length}));
  }
  function colour(rgb,factor){return 'rgb('+rgb.map(v=>Math.round(clamp(v*factor,0,255))).join(',')+')';}
  const exports={weatherModel,particleDensity,cloudSpeed,cloudLayout,fairPaths,rainPaths};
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
      this.model=next;if(!this.ready)this.wind=next.wind;
      this.ready=true;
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
    geometry(c){
      // Uniform scaling: width / height is always exactly 580 / 240.
      const f=this.model.cover/100;
      const width=Math.min(this.W*(f>.85?.58:.34)*c.scale,this.H*1.04*c.scale);
      const scale=width/580,height=240*scale;
      const span=this.W+width+40;
      const x=frac((c.slot*this.W+c.travel*this.W+width*.5+20)/span)*span-width-20;
      const y=this.H*(c.altitude-(c.emit?.075:0))-height*.20;
      return {x,y,width,height,scale};
    }
    spawn(snow){
      if(this.drops.length>=380||!this.W||!this.H)return;
      const candidates=this.clouds.filter(c=>c.emit).map(c=>({c,g:this.geometry(c)}))
        .filter(({g})=>g.x+g.width*.8>0&&g.x+g.width*.2<this.W);
      if(!candidates.length)return;
      const {c,g}=candidates[Math.floor(Math.random()*candidates.length)];
      const points=this.emission[c.variant];if(!points.length)return;
      const [px,py]=points[Math.floor(Math.random()*points.length)];
      const x=g.x+px*g.scale,y=g.y+py*g.scale;
      if(x<0||x>this.W)return;
      this.drops.push({x:x/this.W,y:y/this.H,snow,age:0,vy:snow?.07+Math.random()*.05:.65+Math.random()*.36,seed:Math.random()*10});
    }
    advance(dt){
      this.wind+=(this.model.wind-this.wind)*(1-Math.exp(-dt*3));
      for(const c of this.clouds)c.travel+=cloudSpeed(this.wind)*c.depth*dt;
      for(let i=0;i<2;i++){
        const snow=i===1,rate=snow?this.model.snow:this.model.rain;
        this.budget[i]+=particleDensity(rate,snow)*dt/(snow?7:1.05);
        while(this.budget[i]>=1){this.spawn(snow);this.budget[i]--;}
      }
      for(const p of this.drops){p.age+=dt;p.y+=p.vy*dt;
        p.x+=(.005+this.wind*(p.snow?.009:.013))*dt;
        if(p.snow)p.x+=Math.sin(p.age*2+p.seed)*.013*dt;}
      this.drops=this.drops.filter(p=>p.y<1.08&&p.x<1.1&&p.age<18);
    }
    sprite(c,rgb,flash){
      const key=[c.emit,c.variant,rgb.join(','),flash].join(':');
      if(this.sprites.has(key))return this.sprites.get(key);
      if(this.sprites.size>64)this.sprites.clear();
      const image=document.createElement('canvas');image.width=620;image.height=280;
      const g=image.getContext('2d');g.translate(20,20);
      const path=(c.emit?this.paths.rain:this.paths.fair)[c.variant];
      // One softly feathered edge plus a crisp, low-contrast shaded interior.
      const gradient=g.createLinearGradient(0,35,0,195);
      gradient.addColorStop(0,colour(rgb,c.emit?1.16:1.05));
      gradient.addColorStop(.58,colour(rgb,c.emit?1:.99));
      gradient.addColorStop(1,colour(rgb,c.emit?.73:.88));
      g.fillStyle=gradient;g.filter='blur(3px)';g.fill(path);
      g.save();g.clip(path);g.globalAlpha=c.emit?.12:.16;
      const highlight=g.createRadialGradient(220,65,10,220,65,190);
      highlight.addColorStop(0,'rgba(255,255,255,.55)');highlight.addColorStop(1,'rgba(255,255,255,0)');
      g.fillStyle=highlight;g.filter='none';g.fillRect(0,0,580,240);g.restore();
      this.sprites.set(key,image);return image;
    }
    draw(){
      if(!this.ctx||!this.W||!this.H)return;
      const ctx=this.ctx,W=this.W,H=this.H,m=this.model;
      ctx.setTransform(this.dpr,0,0,this.dpr,0,0);ctx.clearRect(0,0,W,H);
      const body=document.body,flash=body.classList.contains('lightning-flash'),day=body.dataset.phase==='day'||flash;
      const css=getComputedStyle(this.canvas.parentElement);
      const raw=css.getPropertyValue('--cloud-rgb').trim().split(',').map(Number);
      const seasonalFair={
        spring:day?[238,247,241]:[101,142,132],
        summer:day?[250,241,222]:[149,137,130],
        autumn:day?[242,233,220]:[143,116,120],
        winter:day?[224,233,242]:[130,148,171]
      };
      const fair=seasonalFair[body.dataset.season]||(raw.length===3&&raw.every(Number.isFinite)?raw:day?[224,232,239]:[113,133,154]);
      const wet=flash?[158,169,180]:m.condition==='storm'?[77,91,109]:day?[135,153,172]:[82,100,122];
      // High cover can have a diffuse continuous layer, but isolated showers never do.
      if(m.cover>=85){
        const g=ctx.createLinearGradient(0,0,0,H*.27),rgb=m.wet?wet:fair;
        g.addColorStop(0,'rgba('+rgb.join(',')+','+(.35+(m.cover-85)/40)+')');
        g.addColorStop(1,'rgba('+rgb.join(',')+',0)');ctx.fillStyle=g;ctx.fillRect(0,0,W,H*.27);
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
        const g=this.geometry(c),image=this.sprite(c,c.emit?wet:fair,flash);
        ctx.globalAlpha=c.emit?.94:.87;
        ctx.drawImage(image,g.x-20*g.scale,g.y-20*g.scale,620*g.scale,280*g.scale);
      }
      ctx.globalAlpha=1;
    }
  }
  root.NixSeasonWeatherScene=WeatherScene;
})(typeof globalThis!=='undefined'?globalThis:this);
