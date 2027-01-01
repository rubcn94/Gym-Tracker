// Pruebas en memoria, sin navegador: miles de toques al azar, con dos ventanas abiertas, cierres de golpe, cambios de día y
// almacenamiento lleno. Al final, cada serie tiene que estar como se dejó la última vez y lo de otros días, intacto.
//
//   node --test tests/memoria.test.mjs
//   GYM_INDEX=otro/index.html node --test tests/memoria.test.mjs    otra versión
//   GYM_SEMILLA=1000 node --test tests/memoria.test.mjs             otras partidas
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {webcrypto} from 'node:crypto';
import vm from 'node:vm';

const HTML = readFileSync(process.env.GYM_INDEX || new URL('../index.html', import.meta.url), 'utf8');
const SCRIPTS = [...HTML.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => new vm.Script(m[1]));
const DIA = 86400e3;

class Movil { // lo que comparten las ventanas: el almacenamiento y el reloj
  constructor(datos) {
    this.claves = new Map([['gymtracker_plan_version', /PLAN_VERSION = '([^']+)'/.exec(HTML)[1]], ['gymtracker_dow_migrated_v4', '1'], ['gymtracker_data', JSON.stringify(datos)]]);
    this.ahora = Date.parse('2027-01-15T17:00:00Z'); this.lleno = false; this.ventanas = [];
  }
  get datos() { return JSON.parse(this.claves.get('gymtracker_data')); }
}

class Ventana {
  constructor(movil) {
    this.movil = movil; this.reloj = []; this.oyentes = {}; this.porId = new Map(); this.avisos = [];
    const v = this, sesion = new Map();
    const almacen = (mapa, avisa) => ({
      getItem: k => mapa.has(String(k)) ? mapa.get(String(k)) : null,
      setItem(k, x) {
        if (avisa && movil.lleno && String(x).length > (mapa.get(k) || '').length) throw new Error('QuotaExceededError');
        mapa.set(k, String(x)); if (avisa) movil.ventanas.forEach(o => o !== v && o.dispara('storage', {key: k}));
      },
      removeItem(k) { if (mapa.delete(k) && avisa) movil.ventanas.forEach(o => o !== v && o.dispara('storage', {key: k})); },
    });
    const oye = (tipo, f, captura) => (this.oyentes[tipo] ??= [])[captura === true ? 'unshift' : 'push'](f);
    const suelto = () => new Proxy({}, {get: (_, k) => k === 'getBoundingClientRect' ? () => ({}) : suelto, set: () => true});
    this.document = {
      hidden: false, activeElement: null, addEventListener: oye, body: this.elemento({id: 'body'}),
      getElementById: id => this.porId.get(id) || null, querySelectorAll: s => s === '.nav-btn' ? [0, 1, 2, 3].map(() => this.elemento({})) : [],
      querySelector: s => { const m = /^#maq_(\S+) \[aria-pressed=true\]$/.exec(s); return m && (this.porId.get('maq_' + m[1])?.botones || []).find(b => b.atributos['aria-pressed'] === 'true') || null; },
      createElement: suelto,
    };
    for (const [, id] of HTML.split('<script>')[0].matchAll(/\bid="([^"]+)"/g)) this.porId.set(id, this.elemento({id}));
    class Fecha extends Date { constructor(...a) { a.length ? super(...a) : super(movil.ahora); } static now() { return movil.ahora; } }
    this.ctx = vm.createContext({
      localStorage: almacen(movil.claves, true), sessionStorage: almacen(sesion), document: this.document, Date: Fecha, console: {log() {}, warn() {}, error() {}},
      setTimeout: (f, ms = 0) => { const r = {f, t: movil.ahora + ms}; this.reloj.push(r); return r; }, clearTimeout: r => { this.reloj = this.reloj.filter(x => x !== r); },
      setInterval: () => 0, clearInterval() {}, requestAnimationFrame: () => 1, cancelAnimationFrame() {}, location: {hash: '', pathname: '/', search: ''}, navigator: {onLine: false},
      crypto: webcrypto, TextEncoder, URL, Blob, scrollTo() {}, indexedDB: {open: () => ({})}, addEventListener: oye, innerHeight: 800,
    });
    this.ctx.window = this.ctx;
    SCRIPTS.forEach(s => s.runInContext(this.ctx));
    movil.ventanas.push(this);
  }
  elemento(atributos) {
    const clases = new Set((atributos.class || '').split(/\s+/)), v = this; let dentro = [], html = '';
    return {
      atributos, dataset: {m: atributos['data-m']}, value: atributos.value || '', placeholder: atributos.placeholder || '', validity: {}, style: {}, textContent: '', tagName: '',
      classList: {add: (...c) => c.forEach(x => clases.add(x)), remove: (...c) => c.forEach(x => clases.delete(x)), contains: c => clases.has(c), toggle: (c, si = !clases.has(c)) => { si ? clases.add(c) : clases.delete(c); return si; }},
      getAttribute: k => atributos[k], setAttribute: (k, x) => { atributos[k] = String(x); }, querySelectorAll() { return this.botones || []; }, scrollIntoView() {}, click() {}, addEventListener() {},
      get innerHTML() { return html; },
      set innerHTML(x) { // lo justo: los elementos con id y los botones de elegir máquina
        html = x; dentro.forEach(id => v.porId.delete(id)); dentro = []; let maquinas = null;
        for (const [, resto] of x.matchAll(/<\w+((?:\s+[\w-]+="[^"]*")+)/g)) {
          const a = Object.fromEntries([...resto.matchAll(/([\w-]+)="([^"]*)"/g)].map(m => [m[1], m[2]])), e = v.elemento(a);
          if (a.id) { v.porId.set(a.id, e); dentro.push(a.id); if (a.id.startsWith('maq_')) { maquinas = e; e.botones = []; } }
          if (a['data-m'] && maquinas) { e.parentNode = maquinas; maquinas.botones.push(e); }
        }
      },
    };
  }
  js(codigo) { return vm.runInContext(codigo, this.ctx); }
  dispara(tipo, e = {}) { (this.oyentes[tipo] || []).forEach(f => f(e)); }
  esconde(si = true) { if (this.document.hidden !== si) { this.document.hidden = si; this.dispara('visibilitychange'); } }
  pasa(ms) { this.movil.ahora += ms; for (const v of this.movil.ventanas) { const ya = v.reloj.filter(r => r.t <= this.movil.ahora); v.reloj = v.reloj.filter(r => !ya.includes(r)); ya.forEach(r => r.f()); } }
  muere() { this.movil.ventanas = this.movil.ventanas.filter(x => x !== this); }
  cierra() { this.esconde(); this.dispara('pagehide'); this.muere(); }
}

function azar(semilla) { let s = semilla >>> 0; const r = () => (s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32; return {n: k => Math.floor(r() * k), si: p => r() < p, de: l => l[Math.floor(r() * l.length)]}; }

function pasado(plan) { // diez entrenos de otros días
  return {sessions: Array.from({length: 10}, (_, i) => {
    const dow = [2, 3, 4, 5, 6][i % 5];
    return {date: new Date(Date.parse('2027-01-14') - i * DIA).toISOString().slice(0, 10), time: '19:00', dow, label: plan[dow].label, exercises: plan[dow].exercises.map(e => ({name: e.name, type: e.type, unit: e.unit,
      sets: Array.from({length: e.sets}, (_, s) => e.type === 'core' ? {value: 0, done: true, unit: e.unit} : {kg: 20 + i + s * 2.5, reps: 8 + s, done: true, unit: e.unit})}))};
  }), weights: [], maquinasAntiguas: 2};
}

const PLAN = JSON.parse(/^const DEFAULT_PLAN\s*=\s*(\{[\s\S]*?^\});/m.exec(HTML)[1]);

function partida(semilla, pasos = 120) {
  const r = azar(semilla), inicio = pasado(PLAN), movil = new Movil(inicio), espera = new Map(), cuenta = [];
  let v = new Ventana(movil);
  const hoy = () => new Date(movil.ahora).toISOString().slice(0, 10);
  const pantalla = (w, dow, e, s) => {
    const val = id => parseFloat(w.porId.get(id)?.value) || 0, done = w.porId.get(`done_${dow}_${e}_${s}`).classList.contains('done');
    return PLAN[dow].exercises[e].type === 'core' ? {value: 0, done} : {kg: val(`inp_kg_${dow}_${e}_${s}`), reps: val(`inp_reps_${dow}_${e}_${s}`), done};
  };
  const apunta = (dow, e, s) => espera.set([hoy(), dow, e, s].join('|'), pantalla(v, dow, e, s));
  const abierta = dow => { // que esté a la vista la sesión que se va a tocar
    v.js(`goPage('Hoy');renderHoy(${dow})`);
    return v.porId.has(`done_${dow}_0_0`);
  };
  for (let paso = 0; paso < pasos; paso++) {
    const que = r.n(100), dow = r.de([2, 2, 4, 5]), e = r.n(PLAN[dow].exercises.length), s = r.n(PLAN[dow].exercises[e].sets), core = PLAN[dow].exercises[e].type === 'core';
    cuenta.push(que);
    if (que < 55) {
      if (!abierta(dow)) continue;
      const escribe = !core && r.si(0.5);
      if (escribe) {
        v.porId.get(`inp_kg_${dow}_${e}_${s}`).value = String(r.n(40) * 2.5); v.js(`onSetChange(${dow},${e},${s})`);
        v.porId.get(`inp_reps_${dow}_${e}_${s}`).value = String(r.n(15)); v.js(`onSetChange(${dow},${e},${s})`);
      }
      if (!escribe || r.si(0.7)) v.js(`toggleDone(${dow},${e},${s})`);
      apunta(dow, e, s);
    } else if (que < 65) v.pasa(r.de([100, 600, 2500]));
    else if (que < 72) { // cambia de ventana: en el móvil solo se ve una. Sin espacio no: lo que no se ha podido guardar solo lo sabe la suya
      if (movil.lleno) continue;
      v.esconde(); if (movil.ventanas.length < 2) v = new Ventana(movil); else { v = movil.ventanas.find(x => x !== v); v.esconde(false); }
    } else if (que < 78) { if (!movil.lleno) { r.si(0.5) ? v.cierra() : v.muere(); movil.ventanas.forEach(x => x.muere()); v = new Ventana(movil); } }
    else if (que < 82) { if (abierta(dow)) v.js(`saveSession(${dow})`); }
    else if (que < 92) { // corrige una serie de hoy desde Historial
      v.js(`goPage('Historial')`); const d = movil.datos, mia = d.sessions.find(x => x.date === hoy() && x.dow === dow); if (!mia || movil.lleno || core) continue;
      v.js(`{const s=getData().sessions.find(s=>s.date==='${mia.date}'&&s.dow===${dow});editSession(typeof senala==='function'?senala(s):getData().sessions.indexOf(s))}`);
      if (v.porId.get('modalOverlay').classList.contains('open')) v.porId.get('modalConfirmBtn').onclick();
      const kg = v.porId.get(`edit_kg_${e}_${s}`), x = [mia.date, dow, e, s].join('|'), era = mia.exercises[e].sets[s];
      kg.value = String(100 + r.n(40)); v.js('saveEditedSession()');
      espera.set(x, {kg: +kg.value, reps: era.reps, done: era.done});
    } else if (que < 95) { v.esconde(); v.pasa(DIA * (1 + r.n(2))); movil.lleno = false; v.esconde(false); }
    else if (que < 97) movil.lleno = true;
    else { movil.lleno = false; v.pasa(31000); }
    if (r.si(0.1) && !movil.lleno && abierta(dow)) { // lo que se ve es lo último que se apuntó
      PLAN[dow].exercises.forEach((x, i) => { for (let n = 0; n < x.sets; n++) { const k = espera.get([hoy(), dow, i, n].join('|')); if (k) assert.deepEqual(pantalla(v, dow, i, n), k, `pantalla, semilla ${semilla}, paso ${paso}, ${x.name} ${n}`); } });
    }
  }
  movil.lleno = false; movil.ventanas.forEach(x => x.esconde(true)); v.esconde(false); v.js(`goPage('Hoy')`); v.esconde(true);
  const fin = movil.datos, antes = new Set(inicio.sessions.map(x => JSON.stringify(x)));
  assert.equal(fin.sessions.filter(x => antes.has(JSON.stringify(x))).length, 10, `se ha tocado otro día (semilla ${semilla})`);
  const nuevas = fin.sessions.filter(x => !antes.has(JSON.stringify(x))), dias = nuevas.map(x => x.date + '|' + x.dow);
  assert.equal(new Set(dias).size, dias.length, `sesiones repetidas (semilla ${semilla})`);
  for (const [k, x] of espera) {
    const [date, dow, e, n] = k.split('|'), mia = nuevas.find(y => y.date === date && y.dow === +dow), {unit, ...set} = mia ? mia.exercises[e].sets[n] : {};
    assert.deepEqual(set, x, `semilla ${semilla}: ${k}`);
  }
  return espera.size;
}

test('toques al azar: no se pierde ni se mezcla nada', () => {
  let series = 0;
  const desde = +(process.env.GYM_SEMILLA || 1);
  for (let i = desde; i < desde + 150; i++) series += partida(i);
  console.log(`# ${series} series comprobadas`);
});

test('un ejercicio que sale dos veces el mismo día no se mezcla', () => {
  const movil = new Movil(pasado(PLAN)), v = new Ventana(movil);
  v.js(`PLAN[4].exercises.push({...PLAN[4].exercises[0]});renderHoy(4)`);
  for (const [e, kg] of [[0, 60], [6, 40]]) { v.porId.get(`inp_kg_4_${e}_0`).value = String(kg); v.js(`toggleDone(4,${e},0)`); }
  v.pasa(600);
  const kilos = () => movil.datos.sessions[0].exercises.map(x => x.sets[0].kg);
  assert.deepEqual(kilos(), [60, 0, 0, 0, 0, 0, 40]);
  v.porId.get('inp_kg_4_6_0').value = '42.5'; v.js('onSetChange(4,6,0);doAutoSave();renderHoy(4)');
  assert.deepEqual(kilos(), [60, 0, 0, 0, 0, 0, 42.5]);
  assert.equal(v.porId.get('inp_kg_4_0_0').value, '60');
});

test('la rutina cambia con una sesión a medias: lo pendiente va a su ejercicio, por el nombre', () => {
  const movil = new Movil(pasado(PLAN)), v = new Ventana(movil);
  v.js('renderHoy(4)'); v.porId.get('inp_kg_4_2_1').value = '30'; v.js('toggleDone(4,2,1)'); v.muere();
  const otra = Object.fromEntries(Object.entries(PLAN).map(([k, p]) => [k, p.exercises ? {...p, exercises: [...p.exercises].reverse()} : p]));
  movil.claves.set('gymtracker_plan', JSON.stringify(otra));
  const w = new Ventana(movil), s = movil.datos.sessions[0];
  assert.deepEqual(s.exercises.map(x => x.name), PLAN[4].exercises.map(x => x.name));
  assert.deepEqual(s.exercises[2].sets[1], {kg: 30, reps: 9, done: true, unit: 'kg'});
  assert.equal(w.js('tempSession'), null, 'con otro orden ya no se sigue: saldría en el que no es');
});
