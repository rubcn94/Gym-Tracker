// Service Worker para GymTracker PWA
const CACHE_NAME = 'gymtracker-v30';
const CHART = 'https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js';
const PAGINA = './index.html';
const PROPIOS = [PAGINA, './widget.html', './manifest.json', './icon-192.png', './icon-512.png'];
const ESPERA = 3000; // lo que se espera a la red si ya hay una copia guardada

// Al instalar se guarda la app entera, pedida al servidor y no a la caché del navegador: nada más actualizar ya abre sin cobertura.
// Si algo de lo propio falla, no se instala y sigue la versión anterior
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE_NAME).then(async cache => {
    await cache.addAll(PROPIOS.map(u => new Request(u, { cache: 'reload' })));
    // La librería de las gráficas no cambia: vale la que ya tuviera la versión anterior. Sin ella la app funciona
    const ya = await caches.match(CHART);
    await (ya ? cache.put(CHART, ya) : cache.add(CHART)).catch(() => {});
  }));
  self.skipWaiting();
});

// En este dominio hay más apps: solo se borran las cachés de esta
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(nombres =>
      Promise.all(nombres.filter(n => n.startsWith('gymtracker-') && n !== CACHE_NAME).map(n => caches.delete(n)))
    )
  );
  self.clients.claim();
});

// Timer de notificación en background (sobrevive pantalla bloqueada)
// event.waitUntil() mantiene el SW vivo hasta que se muestre la notificación
let _notifTimer = null;
let _notifReject = null;

async function fireBeepNotifs(exName) {
  const base = { icon: './icon-192.png', badge: './icon-192.png', tag: 'rest-timer', renotify: true, silent: false };
  // 3 pitidos rápidos reemplazando la misma notificación (tag igual) — suena 3 veces
  await self.registration.showNotification('⏰ Descanso terminado', { ...base, body: exName||'', vibrate: [200] });
  await new Promise(r => setTimeout(r, 280));
  await self.registration.showNotification('⏰ Descanso terminado', { ...base, body: exName||'', vibrate: [200] });
  await new Promise(r => setTimeout(r, 280));
  await self.registration.showNotification('⏰ Descanso terminado', { ...base, body: exName||'', vibrate: [400] });
  // Auto-cerrar tras 2s para que no quede el aviso en pantalla
  await new Promise(r => setTimeout(r, 2000));
  const notifs = await self.registration.getNotifications({ tag: 'rest-timer' });
  notifs.forEach(n => n.close());
}

self.addEventListener('message', event => {
  if (event.data.type === 'SCHEDULE_NOTIFICATION') {
    if (_notifTimer) { clearTimeout(_notifTimer); _notifTimer = null; }
    if (_notifReject) { _notifReject(); _notifReject = null; }
    const delay = Math.max(0, event.data.endTime - Date.now());
    const exName = event.data.exName;
    event.waitUntil(
      new Promise((resolve, reject) => {
        _notifReject = reject;
        _notifTimer = setTimeout(() => {
          _notifTimer = null;
          _notifReject = null;
          resolve(fireBeepNotifs(exName));
        }, delay);
      })
    );
  } else if (event.data.type === 'CANCEL_NOTIFICATION') {
    if (_notifTimer) { clearTimeout(_notifTimer); _notifTimer = null; }
    if (_notifReject) { _notifReject(); _notifReject = null; }
  }
});

self.addEventListener('notificationclick', event => {
  event.notification.close();
  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then(list => {
      const client = list.find(c => c.url.includes('index.html') || c.url.endsWith('/'));
      if (client) { client.focus(); return; }
      clients.openWindow('./index.html');
    })
  );
});

// Las páginas, de la red, para tener siempre la última versión. Si no contesta a tiempo o da error, la guardada;
// la que llegue tarde se guarda igual y sale en la apertura siguiente
async function pagina(event, clave) {
  const cache = await caches.open(CACHE_NAME), guardada = await cache.match(clave);
  const red = fetch(event.request.url, { cache: 'no-cache', redirect: 'manual' }).then(async r => {
    if (r.ok) await cache.put(clave, r.clone()).catch(() => {});
    return r;
  });
  if (!guardada) return red;
  event.waitUntil(red.catch(() => {}));
  const r = await Promise.race([red.catch(() => null), new Promise(listo => setTimeout(listo, ESPERA))]);
  return r && (r.ok || r.type === 'opaqueredirect') ? r : guardada;
}

// Lo demás no cambia dentro de una versión: lo guardado y, si no está, de la red
async function recurso(request) {
  const cache = await caches.open(CACHE_NAME), guardado = await cache.match(request);
  if (guardado) return guardado;
  // Las gráficas pueden faltar; la página, que espera por ellas, no se puede quedar colgada
  const r = await (request.url === CHART ? fetch(CHART, { signal: AbortSignal.timeout(ESPERA) }) : fetch(request));
  if (r.ok) cache.put(request, r.clone()).catch(() => {});
  return r;
}

self.addEventListener('fetch', event => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  if (url.origin !== location.origin && url.href !== CHART) return;
  const raiz = url.pathname.endsWith('/');
  if (event.request.mode === 'navigate' || raiz || url.pathname.endsWith('.html')) {
    event.respondWith(pagina(event, raiz ? PAGINA : url.pathname));
  } else {
    event.respondWith(recurso(event.request));
  }
});
