const CACHE='homeex-v73';
// Pictures never change under the same name, so they stay saved when the site is updated
const IMG_CACHE='homeex-img-1';
const LIB_CACHE='homeex-lib-1';
const SHELL=['./','./index.html','./manifest.webmanifest','./img/map.json','./data/exercises.json','./data/settings.json'];
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(SHELL.map(u=>new Request(u,{cache:'reload'})))).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>![CACHE,IMG_CACHE,LIB_CACHE].includes(k)).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
async function cacheFirst(req,name,key){
  const c=await caches.open(name),hit=await c.match(key);
  if(hit)return hit;
  const r=await fetch(req);
  if(r.ok)c.put(key,r.clone()).catch(()=>{});
  return r;
}
// The network first; the saved copy when there is no internet, the server fails, or it takes more than 4 seconds
async function networkFirst(req,key,net){
  const hit=await (await caches.open(CACHE)).match(key);
  if(!hit)return net;
  const slow=new Promise(ok=>setTimeout(()=>ok(hit),4000));
  return Promise.race([net.then(r=>r.status>=500?hit:r).catch(()=>hit),slow]);
}
async function fetchAndSave(req,key){
  const r=await fetch(req);
  if(r.ok){const copy=r.clone();caches.open(CACHE).then(c=>c.put(key,copy)).catch(()=>{});}
  return r;
}
self.addEventListener('fetch',e=>{
  const r=e.request;if(r.method!=='GET')return;
  const u=new URL(r.url),key=u.origin+u.pathname;
  if(u.origin===self.location.origin){
    if(/\/img\/.+\.webp$/.test(u.pathname)){e.respondWith(cacheFirst(r,IMG_CACHE,key));return;}
    const net=fetchAndSave(r,key);
    e.waitUntil(net.catch(()=>{}));
    e.respondWith(networkFirst(r,key,net));
    return;
  }
  // Versioned libraries and fonts. Firestore / Auth calls are left alone.
  const lib=(u.hostname==='www.gstatic.com'&&u.pathname.startsWith('/firebasejs/'))||u.hostname==='cdn.jsdelivr.net'||u.hostname==='fonts.gstatic.com';
  if(lib&&r.mode==='cors')e.respondWith(cacheFirst(r,LIB_CACHE,r.url));
});
