const assert=require('node:assert/strict');
const {weatherModel,particleDensity,cloudSpeed,cloudLayout,cloudGeometry,visibleEmission,cloudLighting,fairPaths,rainPaths}=require('./weather-scene.js');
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
assert.equal(fairPaths.length,5);
assert.ok(rainPaths.length>=3);
assert.equal(weatherModel({cloud_cover:0,rain_rate_mmh:.1}).cover,5);
assert.equal(weatherModel({condition:'snow',precipitation_rate_mmh:.5}).snow,.5);
assert.equal(weatherModel({condition:'snow',precipitation_rate_mmh:.5}).rain,0);
// Sweep a full minute of motion for several coverage levels, aspect ratios,
 // precipitation rates and wind speeds. Every wet frame has a valid source.
 const points=rainPaths.map(()=>Array.from({length:35},(_,i)=>[120+i*10,182]));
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
