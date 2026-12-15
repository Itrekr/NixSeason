/* Weather geometry is procedural, not a reconstruction of actual cloud positions.
 * Cached density textures share a 580 x 240 coordinate system, scaled uniformly.
 * Model quantities are independent: cover, liquid/snow rate and wind. */
(function(root){
  'use strict';
  const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
  const number=(n,fallback=0)=>typeof n==='number'&&Number.isFinite(n)?n:fallback;
  const frac=n=>n-Math.floor(n);
  // A small 2-D density-field renderer. Textures are generated once, not
  // per frame. Coordinates retain the original 580:240 world-space ratio.
  const fairVariants=5,rainVariants=3,TX=348,TY=144;
  const lerp=(a,b,t)=>a+(b-a)*t;
  function smooth(a,b,x){const t=clamp((x-a)/(b-a),0,1);return t*t*(3-2*t);}
  function hash(x,y,seed){
    let h=Math.imul(x,374761393)^Math.imul(y,668265263)^Math.imul(seed,1274126177);
    h=Math.imul(h^(h>>>13),1274126177);return ((h^(h>>>16))>>>0)/4294967295;
  }
  function noise(x,y,seed){
    const ix=Math.floor(x),iy=Math.floor(y),fx=smooth(0,1,x-ix),fy=smooth(0,1,y-iy);
    return lerp(lerp(hash(ix,iy,seed),hash(ix+1,iy,seed),fx),
      lerp(hash(ix,iy+1,seed),hash(ix+1,iy+1,seed),fx),fy);
  }
  function fbm(x,y,seed){
    return .57*noise(x,y,seed)+.27*noise(x*2.07,y*2.07,seed+17)
      +.11*noise(x*4.19,y*4.19,seed+39)+.05*noise(x*8.3,y*8.3,seed+71);
  }
  function densityTexture(wet,variant,stage=0){
    const seed=100+variant*37+(wet?700:0),density=new Float32Array(TX*TY);
    // Shared macroscopic envelope; fine detail changes between two stages.
    // Rain banks have lower, broader bodies; fair-weather clouds grow upward.
    const lobes=[];
    for(let i=0;i<7;i++){
      const x=.14+i*.12+(hash(i,2,seed)-.5)*.045;
      const y=(wet?.49:.47)+(hash(i,3,seed)-.5)*(wet?.16:.26);
      const rx=.14+hash(i,4,seed)*.075;
      const ry=(wet?.18:.20)+hash(i,5,seed)*(wet?.09:.18);
      lobes.push([x,y,rx,ry]);
    }
    for(let j=0;j<TY;j++)for(let i=0;i<TX;i++){
      const x=(i+.5)/TX,y=(j+.5)/TY;
      const nx=x+(noise(x*6,y*6,seed+9)-.5)*.052;
      const ny=y+(noise(x*8,y*8,seed+11)-.5)*.075;
      let envelope=0;
      for(const [cx,cy,rx,ry] of lobes){
        const d=((nx-cx)/rx)**2+((ny-cy)/ry)**2;
        envelope=Math.max(envelope,1-Math.sqrt(d));
      }
      // A low continuous base joins the billows without a flat vector edge.
      const base=1-Math.sqrt(((nx-.5)/.43)**2+((ny-(wet?.65:.62))/(wet?.18:.145))**2);
      envelope=Math.max(envelope,base*.89);
      const coarse=fbm(x*10,y*6,seed+stage*5);
      const detail=fbm(x*28,y*17,seed+83+stage*3);
      const d=envelope*.91+(coarse-.48)*.53+(detail-.5)*.17;
      const edge=smooth(.045,.15,x)*smooth(.045,.15,1-x)*smooth(.015,.09,y)*smooth(.04,.13,1-y);
      density[j*TX+i]=clamp(smooth(-.04,.43,d)*edge,0,1);
    }
    return density;
  }
  // Emission points must be inside dense cloud material in both morph stages.
  // Choose the lower third, not an arbitrary geometric baseline.
  function emissionPoints(first,second){
    const points=[];
    for(let i=48;i<TX-48;i+=5){
      for(let j=Math.floor(TY*.82);j>=Math.floor(TY*.40);j--){
        const k=j*TX+i;
        if(first[k]>.78&&second[k]>.78&&first[k-3*TX]>.78&&second[k-3*TX]>.78){
          points.push([(i+.5)/TX*580,(j+.5)/TY*240]);break;
        }
      }
    }
    return points;
  }
  const textures=new Map();
  function cloudTexture(wet,variant){
    const key=Number(wet)+':'+variant;
    if(!textures.has(key)){
      const frames=[densityTexture(wet,variant,0),densityTexture(wet,variant,1)];
      textures.set(key,{frames,points:wet?emissionPoints(...frames):[]});
    }
    return textures.get(key);
  }
  function shadeTexture(density,lighting,wet){
    const rgba=new Uint8ClampedArray(TX*TY*4);
    for(let y=0;y<TY;y++)for(let x=0;x<TX;x++){
      const k=y*TX+x,d=density[k];if(d<.003)continue;
      // Approximate self-shadowing and upper-left illumination by sampling
      // material upstream of the light, then shade by optical thickness.
      const sample=(dx,dy)=>density[clamp(y+dy,0,TY-1)*TX+clamp(x+dx,0,TX-1)];
      const occlusion=(sample(-4,-5)+sample(-9,-12)+sample(-17,-20))/3;
      const normal=(d-sample(-3,-4))*.20;
      const shadow=clamp(.24*occlusion+.28*smooth(.28,.92,y/TY)+.13*d-normal,0,.92);
      for(let c=0;c<3;c++){
        rgba[k*4+c]=clamp(lerp(lighting.upper[c],lighting.lower[c],shadow*1.35)*(wet?.98:1),0,255);
      }
      rgba[k*4+3]=Math.round(255*Math.pow(d,.82));
    }
    return rgba;
  }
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
      return {id:i,emit,variant:emit?i%rainVariants:i%fairVariants,
        scale:.86+r*.28,depth:[.84,1,1.16][i%3],
        slot:(i+.5+(r-.5)*.35)/count,altitude:.018+frac(i*.417+.05)*(model.cover>80?.105:.19),travel:0};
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
  // One atmospheric state for the sky and terrain. Values are visual weights,
  // not measured illuminance or visibility in metres.
  function atmosphericLighting(model){
    const cover=clamp(model.cover/100,0,1);
    const load=clamp(Math.log1p(model.rain+model.snow)/Math.log1p(12),0,1);
    const storm=model.condition==='storm',fog=model.condition==='fog';
    const skyShade=clamp(storm?Math.pow(cover,1.4):
      model.wet?cover*(.30+.24*load):.16*Math.max(0,(cover-.55)/.45),0,1);
    const terrainShade=clamp(skyShade*.65+(model.wet?.14*load:0)+(storm?.12:0),0,.8);
    const haze=clamp(fog?.88:.06*cover+(model.wet?.22+.45*load:0)+(storm?.14*cover:0),0,.92);
    return {skyShade,terrainShade,haze,farWeight:.24*(1-.82*haze),nearWeight:.34*(1-.66*haze)};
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
  const exports={weatherModel,particleDensity,cloudSpeed,cloudLayout,cloudGeometry,visibleEmission,atmosphericLighting,cloudLighting,cloudTexture,shadeTexture,fairVariants,rainVariants,TX,TY};
  if(typeof module!=='undefined'&&module.exports)module.exports=exports;
  root.NixSeasonWeatherModel=exports;
  if(typeof document==='undefined')return;
  class WeatherScene{
    constructor(canvas){
      this.canvas=canvas;this.ctx=canvas.getContext('2d');this.model=weatherModel();
      this.clouds=[];this.drops=[];this.sprites=new Map();this.frame=0;this.last=0;this.wind=0;this.paused=false;
      this.budget=[0,0];this.W=0;this.H=0;this.dpr=1;this.ready=false;
      this.reduced=matchMedia('(prefers-reduced-motion: reduce)');
      this.time=0;
      this.emission=Array.from({length:rainVariants},(_,i)=>cloudTexture(true,i).points);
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
      const key=m=>[m.cover,m.condition,cloudLayout(m).map(c=>Number(c.emit)).join('')].join(':');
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
      this.time+=dt;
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
      const images=cloudTexture(c.emit,c.variant).frames.map(density=>{
        const image=document.createElement('canvas');image.width=TX;image.height=TY;
        const g=image.getContext('2d');
        const pixels=g.createImageData(TX,TY);
        pixels.data.set(shadeTexture(density,lighting,c.emit));g.putImageData(pixels,0,0);
        return image;
      });
      this.sprites.set(key,images);return images;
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
          const length=H*(.009+p.seed*.0015+Math.min(m.rain/20,1)*.012);
          const dx=(.005+this.wind*.013)*W*length/(p.vy*H);
          ctx.strokeStyle=day&&m.cover<65?'#738ba3':'#d0e0ec';ctx.lineWidth=clamp(W/2300,.55,1.35)*(.70+p.seed*.065);
          ctx.beginPath();ctx.moveTo(x-dx,y-length);ctx.lineTo(x,y);ctx.stroke();
        }
      }
      ctx.globalAlpha=1;
      for(const c of this.clouds){
        const images=this.sprite(c,lighting);
        const blend=.5+.5*Math.sin(this.time*(.035+this.wind*.002)+c.id*1.71);
        // The soft density envelope remains shared; turbulence evolves slowly.
        // Drawing both layers is much cheaper than recomputing a noise field.
        for(const g of this.geometry(c)){
          ctx.globalAlpha=.96;
          ctx.drawImage(images[0],g.x,g.y,g.width,g.height);
          ctx.globalAlpha=blend*.66;
          ctx.drawImage(images[1],g.x,g.y,g.width,g.height);
        }
      }
      ctx.globalAlpha=1;
    }
  }
  root.NixSeasonWeatherScene=WeatherScene;
})(typeof globalThis!=='undefined'?globalThis:this);
