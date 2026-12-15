const assert=require('node:assert/strict');
const {weatherModel,particleDensity,cloudSpeed,cloudLayout,cloudGeometry,visibleEmission,atmosphericLighting,cloudLighting,cloudTexture,shadeTexture,fairVariants,rainVariants,TX,TY}=require('./weather-scene.js');
const dry=weatherModel({condition:'storm',cloud_cover:40,precipitation_rate_mmh:0});
assert.equal(dry.wet,false);
assert.equal(cloudLayout(dry).filter(c=>c.emit).length,0);
const isolated=weatherModel({condition:'rain',cloud_cover:30,rain_rate_mmh:.4});
const overcast=weatherModel({condition:'rain',cloud_cover:95,rain_rate_mmh:.4});
assert.equal(isolated.cover,30);
assert.equal(isolated.rain,overcast.rain);
assert.ok(cloudLayout(isolated).length<cloudLayout(overcast).length);
assert.ok(cloudLayout(isolated).some(c=>!c.emit));
assert.ok(cloudLayout(isolated).some(c=>c.emit));
assert.equal(particleDensity(0),0);
assert.ok(particleDensity(.4)<particleDensity(5));
assert.ok(particleDensity(5)<particleDensity(20));
assert.ok(cloudSpeed(24)>cloudSpeed(8)*3);
assert.equal(fairVariants,5);
assert.ok(rainVariants>=3);
assert.equal(weatherModel({cloud_cover:0,rain_rate_mmh:.1}).cover,5);
assert.equal(weatherModel({condition:'snow',precipitation_rate_mmh:.5}).snow,.5);
assert.equal(weatherModel({condition:'snow',precipitation_rate_mmh:.5}).rain,0);
// Sweep a full minute of motion for several coverage levels, aspect ratios,
 // precipitation rates and wind speeds. Every wet frame has a valid source.
 const points=Array.from({length:rainVariants},(_,i)=>{
 const texture=cloudTexture(true,i);
 assert.ok(texture.points.length>=8,'Too few stable emission points');
 for(const [x,y] of texture.points){
   const k=Math.floor(y/240*TY)*TX+Math.floor(x/580*TX);
   for(const frame of texture.frames)assert.ok(frame[k]>.78,'Emitter outside density');
 }
 assert.ok(texture.frames[0].some((v,j)=>Math.abs(v-texture.frames[1][j])>.03),'Morph frames identical');
 return texture.points;
});
 for(const cover of [5,15,30,55,85,100]){
   for(const wind of [0,4,12,24,60]){
     for(const [W,H] of [[1920,1080],[2880,1920],[1080,1920],[5120,1440]]){
       const m=weatherModel({condition:'rain',cloud_cover:cover,rain_rate_mmh:8,wind_ms:wind});
       const clouds=cloudLayout(m);
       for(let t=0;t<=60;t+=.25){
         for(const c of clouds)c.travel=cloudSpeed(wind)*c.depth*t;
         assert.ok(visibleEmission(clouds,m,W,H,points).length>0,'Missing emitter '+[cover,wind,W,H,t]);
         for(const c of clouds)for(const g of cloudGeometry(c,m,W,H))assert.ok(Math.abs(g.width/g.height-580/240)<1e-10);
       }
     }
   }
 }
 for(const phase of ['day','dawn','dusk','night']){
   for(const cover of [0,30,100])for(const rate of [0,1,10]){
     const m=weatherModel({condition:'rain',cloud_cover:cover,rain_rate_mmh:rate});
     const light=cloudLighting(m,phase);
     for(const rgb of [light.upper,light.lower]){
       assert.ok(rgb[1]<=rgb[2]&&rgb[1]-rgb[0]<=15,'unexpected green tint');
       assert.ok(Math.max(...rgb)-Math.min(...rgb)<=32,'excessive saturation');
     }
   }
 }
 console.log('Weather model regression checks passed');

for(const wet of [false,true])for(let i=0;i<(wet?rainVariants:fairVariants);i++){
 const t=cloudTexture(wet,i);
 for(const d of t.frames){
  assert.ok(d.some(v=>v>.85));
  assert.ok(d.some(v=>v===0));
  const rgba=shadeTexture(d,{upper:[230,232,235],lower:[110,120,130]},wet);
  assert.equal(rgba.length,TX*TY*4);
  assert.ok(rgba.some((v,j)=>j%4===3&&v>220));
 }
}
console.log('Density textures, shading and morph checks passed');

 // Verify the sky/terrain lighting coupling over the complete weather range.
 const lighting=(condition,cover,rate=0)=>atmosphericLighting(weatherModel({condition,cloud_cover:cover,rain_rate_mmh:rate}));
 const clearTerrain=lighting('clear',0), drizzle=lighting('rain',95,.4), heavy=lighting('rain',95,10), stormTerrain=lighting('storm',100,10), fogTerrain=lighting('fog',95);
 assert.equal(clearTerrain.skyShade,0);
 assert.equal(clearTerrain.terrainShade,0);
 assert.ok(heavy.skyShade>drizzle.skyShade);
 assert.ok(heavy.terrainShade>drizzle.terrainShade);
 assert.ok(stormTerrain.terrainShade>heavy.terrainShade);
 assert.ok(stormTerrain.farWeight<heavy.farWeight);
 assert.ok(heavy.farWeight<drizzle.farWeight);
 assert.ok(fogTerrain.farWeight<drizzle.farWeight);
 assert.ok(lighting('storm',30,10).skyShade<stormTerrain.skyShade);
 for(const condition of ['clear','cloudy','rain','storm','snow','fog'])for(let cover=0;cover<=100;cover+=5)for(const rate of [0,.1,1,5,20,100]){
   const l=lighting(condition,cover,rate);
   for(const v of Object.values(l))assert.ok(Number.isFinite(v)&&v>=0&&v<=1);
   assert.ok(l.farWeight/.24<=l.nearWeight/.34+1e-10);
 }
 console.log('Atmospheric terrain lighting checks passed');
