"use strict";
const $=(id)=>document.getElementById(id);
let ZONE='Europe/Amsterdam';
const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;};
const jsonGet=async(url)=>{const r=await fetch(url,{cache:'no-store'});if(!r.ok)throw Error(url+' HTTP '+r.status);return r.json();};
const formatTime=(iso)=>new Intl.DateTimeFormat('en-GB',{hour:'2-digit',minute:'2-digit',timeZone:ZONE}).format(new Date(iso));
const formatShortDate=(s)=>new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',timeZone:'UTC'}).format(new Date(`${s}T12:00:00Z`));
const capitalise=(s)=>s?s.charAt(0).toUpperCase()+s.slice(1):'';
let lastWeather='';
function renderWeek(cycle){
  const count=cycle.week_total||12;
  $('week-label').textContent=cycle.free_week?`Free week before ${capitalise(cycle.planning_season)}`:`Week ${cycle.week} / ${count} of ${cycle.planning_season}`;
  $('week-dates').textContent=`${formatShortDate(cycle.week_start)} – ${formatShortDate(cycle.week_end)}`;
  const track=$('week-track');track.replaceChildren();
  for(let i=1;i<=count;i++){const step=el('span','week-segment');
    if(!cycle.free_week&&i<cycle.week)step.classList.add('completed');
    if(!cycle.free_week&&i===cycle.week)step.classList.add('current');track.append(step);}
}
function moonTerminatorPath(fraction, waxing) {
  const f=Math.max(0,Math.min(1,Number(fraction)||0));
  if (f<=0.001) return '';
  const samples=64, pts=[];
  const half = (y)=>Math.sqrt(Math.max(0,1-y*y));
  // Lit area between the visible outer limb and the light/dark terminator.
  for(let i=0;i<=samples;i++) {
    const y=-1+2*i/samples;
    const edge=(waxing?1:-1)*half(y);
    pts.push([50+edge*49,50+y*49]);
  }
  for(let i=samples;i>=0;i--) {
    const y=-1+2*i/samples;
    const terminator=(waxing?1:-1)*(1-2*f)*half(y);
    pts.push([50+terminator*49,50+y*49]);
  }
  return pts.map((p,i)=>(i?'L':'M')+p[0].toFixed(2)+','+p[1].toFixed(2)).join(' ')+' Z';
}
// v23: A fixed decorative position in the corridor between the quotation
// and the weather temperature. Do not suppress the moon because its real
// astronomical altitude is negative: this is a visual clock, not a sky map.
// One orb only, with the phase determining which disc is rendered.
function renderSky(sky, phase) {
  const holder = $('celestial');
  const sun = $('sun-disc');
  const moonDisc = $('moon-disc');
  const isDay = phase === 'day';
  const isTwilight = phase === 'dawn' || phase === 'dusk';
  holder.hidden = false;
  holder.dataset.orb = isDay ? 'sun' : 'moon';
  // SVGElement.hidden is not reliably reflected into the HTML hidden
  // attribute. Toggle the attribute directly to avoid an invisible moon.
  sun.toggleAttribute('hidden', !isDay);
  moonDisc.toggleAttribute('hidden', isDay);
  // CSS owns the exact 50% twilight opacity. Weather never hides the orb.
  holder.dataset.twilight = isTwilight ? 'true' : 'false';
  const moon = sky?.moon;
  const illumination = Number.isFinite(moon?.illumination) ? moon.illumination : 0.7;
  const waxing = typeof moon?.waxing === 'boolean' ? moon.waxing : true;
  $('moon-lit').setAttribute('d', moonTerminatorPath(illumination, waxing));
}


const WIND_LINES_THRESHOLD_MS=8;
const CLOUD_COUNTS={clear:0,'partly-cloudy':3,cloudy:11,fog:7,rain:10,storm:12,snow:9};
let cloudsPrepared=false;
let lightningTimer=null;
let flashTimers=[];
let flashCount=0;
function populateClouds(){
  if(cloudsPrepared)return;
  cloudsPrepared=true;
  const parent=document.querySelector('.landscape');
  const seeds=Array.from(parent.querySelectorAll('svg.cloud'));
  for(let i=0;i<7;i++){
    const clone=seeds[(i+2)%seeds.length].cloneNode(true);
    clone.classList.remove('cloud-a','cloud-b','cloud-c','cloud-d','cloud-e');
    clone.classList.add('cloud-extra','cloud-extra-'+i);
    parent.insertBefore(clone,document.querySelector('.weather-haze'));
  }
  const all=Array.from(document.querySelectorAll('.landscape svg.cloud'));
  all.forEach((node,i)=>{
    node.style.top=(3+(i*19)%61)+'%';
    node.style.width=`clamp(290px,${28+(i*7)%20}vw,740px)`;
    node.style.animationDelay=`${-(i*18+13)}s`;
    node.dataset.active='false';
  });
}
function setClouds(condition,windMs){
 populateClouds();
 const count=CLOUD_COUNTS[condition]??0;
 const all=Array.from(document.querySelectorAll('.landscape svg.cloud'));
 // Animate across viewport: a faster observed wind speed means faster travel.
 // Pixel motion is illustrative; absolute visual speed is not a physical simulation.
 const reference=180/(1+.20*Math.max(0,windMs));
 const order=[1,5,9,2,7,11,0,4,8,3,6,10];
 all.forEach((node,i)=>{
   node.dataset.active=order.indexOf(i)<count?'true':'false';
   node.style.animationDuration=(reference*(.83+(i%5)*.085)).toFixed(2)+'s';
 });
}
function addParticles(season, windMs){
 const parent=$('particles'); parent.replaceChildren();
 const wind=Math.max(0, Number(windMs ?? document.body.dataset.windMs ?? window.demoState?.wind_ms ?? 0));
 // Match the 8 m/s threshold for horizontal wind streaks. Stronger winds
 // switch leaves from gentle falling to fast horizontal flight and tumbling.
 const crosswind=wind>=WIND_LINES_THRESHOLD_MS;
 const num={spring:38,summer:25,autumn:30,winter:0}[season]??0;
 for(let i=0;i<num;i++){
   const p=el('i','particle');
   p.style.setProperty('--x',((i*41+7)%98)+'%');
   p.style.setProperty('--delay',(-((i*3.13)%28))+'s');
   p.style.setProperty('--size',(season==='autumn'?4+(i%6):2+(i%3))+'px');
   if(season==='summer'){
     p.style.setProperty('--duration',(15+(i%9)*2)+'s');
     p.style.top=(104+(i%7)*4)+'%';
   }else if(season==='spring'){
     const drift=24+wind*2.2+(i%6)*6;
     p.style.setProperty('--duration',(Math.max(8,17-wind*0.22)+(i%7)*1.35).toFixed(2)+'s');
     p.style.setProperty('--spring-x0',`${-10-(i%4)*4}px`);
     p.style.setProperty('--spring-x1',`${18+drift}px`);
     p.style.setProperty('--spring-x2',`${70+drift*1.35}px`);
     p.style.setProperty('--spring-y1',`${-8+(i%5)*4}px`);
     p.style.setProperty('--spring-y2',`${-20+(i%6)*3}px`);
     p.style.top=(7+(i*17)%78)+'%';
   }else if(season==='autumn'){
     p.style.setProperty('--leaf-rot1',`${crosswind?570+(i%5)*105:240+(i%4)*55}deg`);
     p.style.setProperty('--leaf-rot2',`${crosswind?1120+(i%7)*155:580+(i%5)*95}deg`);
     p.style.setProperty('--leaf-rot3',`${crosswind?1830+(i%6)*195:990+(i%6)*130}deg`);
     if(crosswind){
       // All leaves begin left of the horizon and sweep beyond the right edge.
       // Their slight descent lessens as the wind strengthens, giving
       // near-horizontal flight in a gale while retaining organic flutter.
       const descent=Math.max(12,40-(wind-8)*1.18)+(i%6)*1.8;
       const distance=135+(i%6)*5;
       const seconds=Math.max(2.8,14.0-(wind-8)*.48)+(i%6)*.30;
       p.style.setProperty('--duration',seconds.toFixed(2)+'s');
       p.style.left=(-22-(i%4)*4)+'%';
       p.style.top=(3+(i*19)%71)+'%';
       p.style.setProperty('--leaf-x0','0vw');
       p.style.setProperty('--leaf-y0','0vh');
       p.style.setProperty('--leaf-x1',`${(distance*.31).toFixed(2)}vw`);
       p.style.setProperty('--leaf-y1',`${(descent*.18-((i%3)*2)).toFixed(2)}vh`);
       p.style.setProperty('--leaf-x2',`${(distance*.69).toFixed(2)}vw`);
       p.style.setProperty('--leaf-y2',`${(descent*.72+((i%4)*2)).toFixed(2)}vh`);
       p.style.setProperty('--leaf-x3',`${distance.toFixed(2)}vw`);
       p.style.setProperty('--leaf-y3',`${descent.toFixed(2)}vh`);
     }else{
       // Calm or light wind: leaves fall diagonally, turning in air.
       const drift=4+wind*2+(i%6)*1.8;
       p.style.setProperty('--duration',(Math.max(9.5,18-wind*.65)+(i%7)*1.05).toFixed(2)+'s');
       p.style.left=((i*41+7)%98)+'%';
       p.style.top='-8%';
       p.style.setProperty('--leaf-x0','0vw');
       p.style.setProperty('--leaf-y0','0vh');
       p.style.setProperty('--leaf-x1',`${(drift*.32).toFixed(2)}vw`);
       p.style.setProperty('--leaf-y1','37vh');
       p.style.setProperty('--leaf-x2',`${(drift*.62).toFixed(2)}vw`);
       p.style.setProperty('--leaf-y2','78vh');
       p.style.setProperty('--leaf-x3',`${drift.toFixed(2)}vw`);
       p.style.setProperty('--leaf-y3','121vh');
     }
   }else{
     p.style.setProperty('--duration',(13+(i%10)*1.7)+'s');
   }
   parent.append(p);
 }
}

function addWeatherParticles(condition,windMs){
 const layer=$('weather-particles');layer.replaceChildren();
 const kind=condition==='storm'?'rain':condition==='rain'||condition==='snow'?condition:null;
 const count=condition==='storm'?225:condition==='rain'?105:kind==='snow'?78:0;
 for(let i=0;i<count;i++){
   const p=el('i',`weather-drop ${kind}`);
   p.style.setProperty('--x',((i*53+17)%99)+'%');
   p.style.setProperty('--delay',(-((i*.19)%4))+'s');
   p.style.setProperty('--duration',(kind==='rain'?(condition==='storm'?.72+(i%8)*.075:1.05+(i%8)*.115):8+(i%9)*1.3)+'s');
   p.style.setProperty('--size',(2+(i%4))+'px');
   layer.append(p);
 }
 if(windMs>=WIND_LINES_THRESHOLD_MS){
   const num=windMs>=18?30:windMs>=12?22:14;
   for(let i=0;i<num;i++){
     const p=el('i','weather-drop wind');
     p.style.setProperty('--delay',-((i*.61)%6)+'s');
     p.style.setProperty('--duration',(Math.max(1.4,6-windMs*.14)+(i%5)*.3)+'s');
     p.style.setProperty('--y',((i*29+7)%88)+'%');
     layer.append(p);
   }
 }
}
// NixSeason visibility controller; keep the loaded scene and resume without reload.
let nixseasonPaused = false;
window.nixseasonSetPaused = function(paused) {
  paused = Boolean(paused);
  if (paused === nixseasonPaused) return true;
  nixseasonPaused = paused;
  document.documentElement.classList.toggle('nixseason-paused', paused);
  if (paused) {
    stopLightning();
  } else {
    updateClock();
    scheduleLightning();
    loadAmbient().catch(console.warn);
    loadQuote().catch(console.warn);
    loadWeather().catch(console.warn);
  }
  return true;
};

function stopLightning(){
 if(lightningTimer!==null){clearTimeout(lightningTimer);lightningTimer=null;}
 for(const id of flashTimers)clearTimeout(id);
 flashTimers=[];
 document.body.classList.remove('lightning-flash');
}
function doLightning(){
 if(nixseasonPaused)return;
 if(document.body.dataset.weather!=='storm')return;
 flashCount++;
 for(const id of flashTimers)clearTimeout(id);
 flashTimers=[];
 const change=(on)=>{
   document.body.classList.toggle('lightning-flash',on);
   document.documentElement.style.colorScheme=on?'light':'dark';
 };
 change(true);
 flashTimers.push(setTimeout(()=>change(false),260));
 flashTimers.push(setTimeout(()=>change(true),480));
 flashTimers.push(setTimeout(()=>change(false),760));
}
function scheduleLightning(){
 if(nixseasonPaused)return;
 stopLightning();
 if(document.body.dataset.weather!=='storm')return;
 const allowed=window.demoState?.lightning !== false && !matchMedia('(prefers-reduced-motion: reduce)').matches;
 if(!allowed)return;
 const loop=()=>{
   if(document.body.dataset.weather!=='storm'||window.demoState?.lightning===false)return;
   doLightning();
   lightningTimer=setTimeout(loop,9500+Math.random()*4500);
 };
 lightningTimer=setTimeout(loop,1400);
}
// Simulate a condition in the ordinary browser preview without ever changing
// the actual live wallpaper or what the backend reports. For example:
//   seasonal-wallpaper preview rain
const PREVIEW_WEATHER = new URLSearchParams(window.location.search).get('preview_weather');
const PREVIEW_CONDITIONS = new Set(['clear','partly-cloudy','cloudy','fog','rain','snow','storm']);
async function loadWeather(){
 if(nixseasonPaused)return;
 let data=await jsonGet('/api/weather');
 if(nixseasonPaused)return;
 if(PREVIEW_CONDITIONS.has(PREVIEW_WEATHER)){
   const labels={clear:'Clear','partly-cloudy':'Partly cloudy',cloudy:'Cloudy',
                 fog:'Fog',rain:'Rain',snow:'Snow',storm:'Thunderstorms'};
   data={...data,available:true,condition:PREVIEW_WEATHER,
     description:labels[PREVIEW_WEATHER], temperature_c:Number(data.temperature_c??12),
     wind_kmh:PREVIEW_WEATHER==='storm'?48:PREVIEW_WEATHER==='rain'?15:
              Number(data.wind_kmh??0),location:data.location||'Preview'};
 }
 const condition=data.available&&CLOUD_COUNTS[data.condition]!==undefined?data.condition:'clear';
 // Open-Meteo-backed portal exposes wind_kmh (default API unit).
 // Prefer a future wind_speed_ms field if it is provided by the backend.
 const rawWind = data.wind_speed_ms ?? (Number(data.wind_kmh) / 3.6);
 const windMs = Number.isFinite(Number(rawWind)) ? Math.max(0, Number(rawWind)) : 0;
 const status=`${condition}:${windMs}`;
 const changed=status!==lastWeather;lastWeather=status;
 document.body.dataset.weather=condition;
 document.documentElement.style.colorScheme=condition==='storm'||document.body.dataset.phase!=='day'?'dark':'light';
 document.body.dataset.windy=String(windMs>=WIND_LINES_THRESHOLD_MS);
 document.body.dataset.windMs=windMs.toFixed(1);
 const readout=$('weather-readout');readout.hidden=!data.available;
 if(data.available){
   $('weather-temp').textContent=`${Math.round(data.temperature_c)}°`;
   $('weather-description').textContent=data.description;
   $('weather-source').textContent=`${data.location || "Weather"} · Wind ${windMs.toFixed(1)} m/s`;
 }
 setClouds(condition,windMs);
 if(changed) addParticles(document.body.dataset.season || 'autumn', windMs);
 if(changed){addWeatherParticles(condition,windMs);scheduleLightning();}
 return data.available === true;
}

window.forceLightning=doLightning;



let lastSeason='';
async function loadAmbient(){
 if(nixseasonPaused)return;
  const data=await jsonGet('/api/ambient');
 if(nixseasonPaused)return;
  if (data.timezone) ZONE=data.timezone;
  document.body.dataset.season=data.season;
  document.body.dataset.phase=data.phase;
  document.documentElement.dataset.phase=data.phase;
  document.documentElement.dataset.season=data.season;
  document.documentElement.style.colorScheme=data.phase==='day'?'light':'dark';
  renderSky(data.sky,data.phase);
  if(data.twelve_week)renderWeek(data.twelve_week);
  updateClock();
  $('phase-label').textContent=({day:'Daylight',night:'Night',dawn:'Dawn',dusk:'Dusk'})[data.phase]||'Daylight';
  $('sun-times').textContent=`Dawn ${formatTime(data.dawn)} · Dusk ${formatTime(data.dusk)}`;
  if(lastSeason!==data.season){addParticles(data.season);lastSeason=data.season;}
}
function updateClock(){
 if(nixseasonPaused)return;
  const d=new Date();
  $('current-date').textContent=new Intl.DateTimeFormat('en-GB',{weekday:'long',day:'numeric',month:'long',year:'numeric',timeZone:ZONE}).format(d);
}
async function loadQuote(){
 if(nixseasonPaused)return;
  const data=await jsonGet('/api/quotes');
 if(nixseasonPaused)return;
  const block=$('quote-block');
  block.hidden=!data.quote;
  if(!data.quote)return;  // Readwise is optional; don't clutter the desktop with setup messages.
  $('quote-text').textContent='“'+data.quote.text+'”';
  $('quote-attribution').textContent=[data.quote.author,data.quote.source].filter(Boolean).join(' · ')||'Readwise';
  fitQuote();
}
function fitQuote(){
  const el=$('quote-text'); el.style.fontSize='';
  let size=parseFloat(getComputedStyle(el).fontSize)||35;
  const panel=document.querySelector('.season-copy');
  for(let i=0;i<22 && (el.getBoundingClientRect().height>window.innerHeight*.43 || panel.getBoundingClientRect().height>window.innerHeight*.83);i++){
    size=Math.max(16,size-1.5);el.style.fontSize=`${size}px`;
  }
}
async function refreshWeather(){
 if(nixseasonPaused){setTimeout(refreshWeather,30000);return;}
 try{const ready=await loadWeather();setTimeout(refreshWeather,ready?30000:3000);}
 catch(e){console.warn('Weather refresh',e);setTimeout(refreshWeather,3000);}
}
updateClock();
loadAmbient().catch(console.warn);
loadQuote().catch(console.warn);
refreshWeather();
setInterval(updateClock,10000);
setInterval(()=>loadAmbient().catch(console.warn),15000);
setInterval(()=>loadQuote().catch(console.warn),15000);
addEventListener('resize',fitQuote);
