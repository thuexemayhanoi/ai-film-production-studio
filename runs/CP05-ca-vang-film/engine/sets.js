// sets.js — CP05 · bối cảnh: chòi, nhà ngói, dinh thự, cung điện, bãi biển, biển (three.js r170)
import * as THREE from 'three';

const TAU = Math.PI * 2;
function rand(seed) { let a = (seed >>> 0) || 1; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function hashStr(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
const h3 = (x, y, z) => { const s = Math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453; return s - Math.floor(s); };
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const col = h => new THREE.Color(h);
const face = (from, to) => Math.atan2(to[0] - from[0], to[2] - from[2]);      // người: +Z -> hướng tới
const faceX = (from, to) => Math.atan2(-(to[2] - from[2]), to[0] - from[0]);  // cá: +X -> hướng tới

// ---------- tiện ích hình học / vật liệu ----------
const M = (c, r = 0.8, m = 0, o = {}) => new THREE.MeshStandardMaterial(Object.assign({ color: c, roughness: r, metalness: m }, o));
const MP = (c, r = 0.8, m = 0, o = {}) => new THREE.MeshPhysicalMaterial(Object.assign({ color: c, roughness: r, metalness: m }, o));
function mk(geo, mat, p = [0, 0, 0], r = [0, 0, 0], par = null, cast = true) {
  const m = new THREE.Mesh(geo, mat); m.position.set(p[0], p[1], p[2]); m.rotation.set(r[0], r[1], r[2]);
  m.castShadow = cast; m.receiveShadow = true; if (par) par.add(m); return m;
}
function jitter(geo, amt, sy = 1, seed = 0) {
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const qx = Math.round(x * 40) / 40 + seed, qy = Math.round(y * 40) / 40, qz = Math.round(z * 40) / 40;
    p.setXYZ(i, x + (h3(qx, qy, qz) - 0.5) * amt, y + (h3(qy, qz, qx) - 0.5) * amt * sy, z + (h3(qz, qx, qy) - 0.5) * amt);
  }
  geo.computeVertexNormals(); return geo;
}
const lathe = (pts, s = 20) => new THREE.LatheGeometry(pts.map(p => new THREE.Vector2(p[0], p[1])), s);
const box = (w, h, d, sx = 1, sy = 1, sz = 1) => new THREE.BoxGeometry(w, h, d, sx, sy, sz);
const cyl = (r1, r2, h, s = 10) => new THREE.CylinderGeometry(r1, r2, h, s);

function ctex(w, h, draw, rx = 1, ry = 1) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d'); draw(g, w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry); t.anisotropy = 4; return t;
}
function speckle(g, n, r, amp) {
  for (let i = 0; i < n * n * 0.6; i++) {
    g.fillStyle = r() < 0.5 ? `rgba(0,0,0,${amp * r()})` : `rgba(255,255,255,${amp * r()})`;
    g.fillRect(r() * n, r() * n, 1 + r() * 2, 1 + r() * 2);
  }
}
const noiseTex = (seed, base, amp, rx = 1, ry = 1) => ctex(128, 128, (g) => { g.fillStyle = base; g.fillRect(0, 0, 128, 128); speckle(g, 128, rand(seed), amp); }, rx, ry);
const thatchTex = () => ctex(128, 128, (g) => {
  const r = rand(11); g.fillStyle = '#8a7046'; g.fillRect(0, 0, 128, 128);
  for (let i = 0; i < 700; i++) { const x = r() * 128, y = r() * 128; g.strokeStyle = `rgba(${40 + r() * 90 | 0},${30 + r() * 60 | 0},${10 + r() * 30 | 0},${0.3 + r() * 0.5})`; g.lineWidth = 0.6 + r(); g.beginPath(); g.moveTo(x, y); g.lineTo(x + (r() - 0.5) * 6, y + 14 + r() * 20); g.stroke(); }
}, 3, 2);
const tileTex = (base) => ctex(64, 64, (g) => {
  g.fillStyle = base; g.fillRect(0, 0, 64, 64);
  for (let x = 0; x < 64; x += 16) { const gr = g.createLinearGradient(x, 0, x + 16, 0); gr.addColorStop(0, 'rgba(0,0,0,.5)'); gr.addColorStop(.5, 'rgba(255,255,255,.14)'); gr.addColorStop(1, 'rgba(0,0,0,.5)'); g.fillStyle = gr; g.fillRect(x, 0, 16, 64); }
  for (let y = 0; y < 64; y += 16) { g.fillStyle = 'rgba(0,0,0,.35)'; g.fillRect(0, y, 64, 2); }
  speckle(g, 64, rand(5), 0.12);
});
const brickTex = (rx, ry) => ctex(128, 128, (g) => {
  const r = rand(21); g.fillStyle = '#6e4a3a'; g.fillRect(0, 0, 128, 128);
  for (let y = 0; y < 8; y++) for (let x = -1; x < 5; x++) { const o = (y % 2) * 16; g.fillStyle = `hsl(${8 + r() * 8},${45 + r() * 15}%,${34 + r() * 10}%)`; g.fillRect(x * 32 + o + 1, y * 16 + 1, 30, 14); }
  speckle(g, 128, r, 0.15);
}, rx, ry);
const stoneTex = (rx, ry) => ctex(128, 128, (g) => {
  const r = rand(31); g.fillStyle = '#4b4b48'; g.fillRect(0, 0, 128, 128);
  for (let y = 0; y < 4; y++) for (let x = -1; x < 3; x++) { const o = (y % 2) * 24; const v = 105 + r() * 35 | 0; g.fillStyle = `rgb(${v},${v - 3},${v - 8})`; g.fillRect(x * 48 + o + 1, y * 32 + 1, 46, 30); }
  speckle(g, 128, r, 0.18);
}, rx, ry);
const netTex = () => ctex(64, 64, (g) => { g.clearRect(0, 0, 64, 64); g.strokeStyle = 'rgba(60,45,30,0.95)'; g.lineWidth = 1.5; for (let i = 0; i <= 64; i += 8) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, 64); g.stroke(); g.beginPath(); g.moveTo(0, i); g.lineTo(64, i); g.stroke(); } }, 8, 4);
const weaveTex = (rx, ry) => ctex(64, 64, (g) => { g.fillStyle = '#2a2018'; g.fillRect(0, 0, 64, 64); for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) { g.fillStyle = ((x + y) % 2) ? '#4a3a28' : '#3a2d20'; g.fillRect(x * 8 + 1, y * 8 + 1, 6, 6); } }, rx, ry);
const cloudTex = () => ctex(128, 128, (g) => {
  const r = rand(41);
  for (let i = 0; i < 14; i++) { const x = 30 + r() * 68, y = 50 + r() * 34, rad = 14 + r() * 26; const gr = g.createRadialGradient(x, y, 0, x, y, rad); gr.addColorStop(0, 'rgba(255,255,255,0.55)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, 128, 128); }
});
const glowTex = () => ctex(64, 64, (g) => { const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, 'rgba(255,240,200,1)'); gr.addColorStop(0.25, 'rgba(255,170,60,0.8)'); gr.addColorStop(1, 'rgba(255,120,30,0)'); g.fillStyle = gr; g.fillRect(0, 0, 64, 64); });

// ---------- mái cong (mái chái, góc đao vểnh) ----------
function hipRoof(w, d, h, up, mat) {
  const NS = 14, NV = 10, Mn = NS * 4, pos = [], uv = [], idx = [];
  const ax0 = Math.max(0.15, w / 2 - d / 2), sl = Math.hypot(d / 2, h);
  for (let i = 0; i <= NV; i++) {
    const v = i / NV, ax = ax0 + (w / 2 - ax0) * v, az = Math.max(0.001, d / 2 * v);
    let acc = 0, px = 0, pz = 0;
    for (let j = 0; j <= Mn; j++) {
      const jj = j % Mn, s = Math.floor(jj / NS), f = jj / NS - s;
      let x, z;
      if (s === 0) { x = -ax + 2 * ax * f; z = az; } else if (s === 1) { x = ax; z = az - 2 * az * f; }
      else if (s === 2) { x = ax - 2 * ax * f; z = -az; } else { x = -ax; z = -az + 2 * az * f; }
      const cf = Math.pow(Math.abs(x) / ax, 10) * Math.pow(Math.abs(z) / az, 10);
      const y = h * Math.pow(1 - v, 1.35) + up * cf * Math.pow(v, 2.5);
      x *= 1 + 0.05 * cf * v; z *= 1 + 0.05 * cf * v;
      if (j > 0) acc += Math.hypot(x - px, z - pz); px = x; pz = z;
      pos.push(x, y, z); uv.push(acc, v * sl);
    }
  }
  for (let i = 0; i < NV; i++) for (let j = 0; j < Mn; j++) {
    const a = i * (Mn + 1) + j, b = a + 1, c = a + Mn + 1, e = c + 1; idx.push(a, c, b, b, c, e);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx); g.computeVertexNormals();
  const grp = new THREE.Group(); mk(g, mat, [0, 0, 0], [0, 0, 0], grp);
  const ridgeM = M('#3a2a22', 0.7);
  mk(cyl(0.13, 0.13, ax0 * 2 + 0.3, 8), ridgeM, [0, h + 0.05, 0], [0, 0, Math.PI / 2], grp);
  if (up > 0.3) for (const sx of [-1, 1]) {
    mk(new THREE.ConeGeometry(0.1, up * 0.9, 6), ridgeM, [sx * (ax0 + 0.15), h + 0.35, 0], [0, 0, -sx * 0.4], grp);
    for (const sz of [-1, 1]) mk(new THREE.ConeGeometry(0.09, up * 1.1, 6), ridgeM, [sx * w / 2 * 1.05, up + 0.25, sz * d / 2 * 1.05], [sz * 0.5, 0, -sx * 0.5], grp);
  }
  return grp;
}
class Helix extends THREE.Curve {
  constructor(r, h, n) { super(); this.r = r; this.h = h; this.n = n; }
  getPoint(t, o = new THREE.Vector3()) { const a = t * this.n * TAU; return o.set(Math.cos(a) * this.r, t * this.h, Math.sin(a) * this.r); }
}

// ---------- địa hình ----------
function groundH(x, z) {
  let h = z < -4 ? -0.1 * Math.pow(-4 - z, 1.15) : 0;
  const far = sstep(14, 40, Math.hypot(x, z * 1.2));
  h += far * (0.6 * Math.sin(x * 0.11 + z * 0.07) + 0.4 * Math.sin(x * 0.23 - z * 0.19)) * (z > -6 ? 1 : 0.2);
  h += 0.03 * Math.sin(x * 1.3) * Math.sin(z * 1.1) + sstep(30, 70, z) * 3;
  return h;
}
function buildTerrain(ctx, sl) {
  const g = new THREE.PlaneGeometry(260, 170, 130, 85); g.rotateX(-Math.PI / 2); g.translate(0, 0, 25);
  const p = g.attributes.position, c = [], dry = col('#d6c099'), wet = col('#9a8460'), deep = col('#5f5a48'), t = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), z = p.getZ(i), h = groundH(x, z); p.setY(i, h);
    t.copy(dry).lerp(wet, sstep(sl + 0.5, sl + 0.05, h)); if (h < sl) t.lerp(deep, clamp((sl - h) * 2, 0, 1));
    const n = 0.92 + 0.16 * h3(x * 0.7, z * 0.7, 1); c.push(t.r * n, t.g * n, t.b * n);
  }
  g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3)); g.computeVertexNormals();
  const m = mk(g, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.95, map: noiseTex(3, '#e6e6e6', 0.25, 60, 40) }), [0, 0, 0], [0, 0, 0], ctx.root, false);
  const fz = -4 - Math.pow((-sl) / 0.1, 1 / 1.15);
  const fm = new THREE.MeshBasicMaterial({ map: ctex(256, 32, (gg) => { const r = rand(9); for (let i = 0; i < 260; i++) { gg.fillStyle = `rgba(255,255,255,${0.2 + r() * 0.5})`; gg.fillRect(r() * 256, 10 + r() * 14, 4 + r() * 18, 1 + r() * 3); } }, 12, 1), transparent: true, depthWrite: false, opacity: 0.5 });
  const foam = mk(new THREE.PlaneGeometry(260, 2.2), fm, [0, sl + 0.03, fz], [-Math.PI / 2, 0, 0], ctx.root, false);
  const fa = 0.25 + 0.3 * MOOD.foam[ctx.mood];
  ctx.upd.push(t => { foam.position.z = fz + 0.35 * Math.sin(t * 0.7); fm.opacity = fa * (0.7 + 0.3 * Math.sin(t * 0.7 + 1)); });
  const hm = M('#3d4a55', 1);
  mk(new THREE.SphereGeometry(1, 16, 8), hm, [-130, -3, -240], [0, 0, 0], ctx.root, false).scale.set(90, 16, 30);
  mk(new THREE.SphereGeometry(1, 16, 8), hm, [150, -3, -270], [0, 0, 0], ctx.root, false).scale.set(80, 11, 30);
  return m;
}

// ---------- biển Gerstner + sóng chi tiết + phản chiếu trời ----------
const MOOD = {
  deep: ['#06505a', '#0a4a5c', '#0e3c56', '#3a3628', '#06080a', '#070c10'],
  shallow: ['#25ac9f', '#2a9ea4', '#3a8c9c', '#6e6650', '#1a2024', '#1e2c34'],
  amp: [0.08, 0.18, 0.42, 0.7, 1.0, 1.6], q: [0.25, 0.3, 0.45, 0.45, 0.4, 0.55],
  rough: [0.06, 0.1, 0.16, 0.28, 0.1, 0.2], foam: [0.15, 0.3, 0.85, 0.6, 0.3, 1.0],
  detail: [0.9, 1.1, 1.35, 1.3, 1.1, 1.7],
  foamCol: ['#ffffff', '#f4f6f2', '#f2f4f2', '#bdb19a', '#7a7e80', '#e2eaee'],
  M: [0, 0.08, 0.25, 0.5, 0.78, 0.92],
  sTop: ['#6f8fb0', '#6f8fb0', '#7d8c98', '#5e5a52', '#24272c', '#1a1d22'],
  sHor: ['#a9b0b2', '#a9b0b2', '#a9b0b2', '#7a7060', '#3a3d40', '#2c3136'],
};
function seaGeometry() {
  const g = new THREE.PlaneGeometry(2, 2, 200, 200); g.rotateX(-Math.PI / 2);
  const p = g.attributes.position, f = u => Math.sign(u) * 350 * (0.22 * Math.abs(u) + 0.78 * Math.abs(u) ** 3);
  for (let i = 0; i < p.count; i++) { p.setX(i, f(p.getX(i))); p.setZ(i, f(p.getZ(i))); }
  return g;
}
function buildSea(ctx, sl, calm, shoreZ, skyTop, skyHor) {
  const m = ctx.mood, night = ctx.time === 'night';
  const deep = col(MOOD.deep[m]), shallow = col(MOOD.shallow[m]);
  if (night) { deep.lerp(col('#040a12'), 0.4); shallow.lerp(col('#0c1a28'), 0.45); }
  else if (ctx.time === 'dusk') { deep.lerp(col('#2a2030'), 0.25); shallow.lerp(col('#3a3040'), 0.2); }
  const mat = new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: MOOD.rough[m], metalness: 0.0, envMapIntensity: 0 });
  const U = {
    uTime: { value: 0 }, uAmp: { value: MOOD.amp[m] }, uQ: { value: MOOD.q[m] }, uFoam: { value: MOOD.foam[m] },
    uFoamCol: { value: col(MOOD.foamCol[m]) }, uCalm: { value: new THREE.Vector4(calm[0], calm[1], calm[2], calm[3]) }, uShoreZ: { value: shoreZ },
    uDeep: { value: deep }, uShallow: { value: shallow }, uSkyTop: { value: skyTop }, uSkyHor: { value: skyHor },
    uRefl: { value: night ? 0.75 : 0.9 }, uDetail: { value: MOOD.detail[m] }, uFoamGlow: { value: night ? (m >= 4 ? 0.35 : 0.12) : 0 }, uFlash: { value: 0 },
  };
  mat.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, U);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>
uniform float uTime,uAmp,uQ,uShoreZ; uniform vec4 uCalm; varying float vFoam; varying float vH; varying vec3 vWP; varying vec3 vWN;
vec3 gW(vec2 p,vec2 D,float L,float A,inout vec3 n){float k=6.2832/L;float w=sqrt(9.8*k);float f=k*dot(D,p)-w*uTime;float c=cos(f),s=sin(f);
 n.x-=D.x*k*A*c; n.z-=D.y*k*A*c; n.y-=uQ*k*A*s; return vec3(uQ*A*D.x*c,A*s,uQ*A*D.y*c);}
vec3 gerst(vec2 p,out vec3 n){float fc=mix(uCalm.w,1.,smoothstep(uCalm.z*0.35,uCalm.z,distance(p,uCalm.xy)));
 fc*=1.-smoothstep(uShoreZ-25.,uShoreZ,p.y); float A=uAmp*fc; n=vec3(0.,1.,0.); vec3 d=vec3(0.);
 d+=gW(p,vec2(0.28,0.96),23.,A,n); d+=gW(p,vec2(-0.45,0.89),13.,A*.55,n); d+=gW(p,vec2(0.82,0.57),8.,A*.32,n);
 d+=gW(p,vec2(-0.9,0.42),5.5,A*.18,n); n=normalize(n);
 vFoam=smoothstep(0.55,1.2,d.y/(uAmp+0.001))*fc; return d;}`)
      .replace('#include <beginnormal_vertex>', 'vec3 gN; vec3 gD=gerst(position.xz,gN); vec3 objectNormal=gN; vWN=gN; vH=gD.y/(uAmp+0.001);')
      .replace('#include <begin_vertex>', 'vec3 transformed=position+gD;')
      .replace('#include <project_vertex>', '#include <project_vertex>\n vWP=(modelMatrix*vec4(transformed,1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
uniform float uTime,uFoam,uDetail,uRefl,uFoamGlow,uFlash; uniform vec3 uFoamCol,uDeep,uShallow,uSkyTop,uSkyHor;
varying float vFoam; varying float vH; varying vec3 vWP; varying vec3 vWN;
vec2 dW(vec2 p,vec2 D,float L,float A,float t){float k=6.2832/L;float w=sqrt(9.8*k);return D*(k*A*cos(k*dot(D,p)-w*t));}
vec3 detailN(vec2 p,float t){ vec2 g=vec2(0.);
 g+=dW(p,vec2(0.6,0.8),3.1,0.035,t); g+=dW(p,vec2(-0.7,0.714),2.1,0.022,t); g+=dW(p,vec2(0.954,-0.3),1.3,0.012,t);
 g+=dW(p,vec2(-0.2,-0.98),0.83,0.008,t); g+=dW(p,vec2(0.39,0.92),0.55,0.005,t); g+=dW(p,vec2(-0.93,0.37),0.37,0.0035,t);
 return vec3(-g.x,0.,-g.y);}`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
 float wDist=length(vViewPosition); float dFade=1.-smoothstep(10.,110.,wDist);
 vec3 dn=detailN(vWP.xz,uTime)*uDetail*dFade;
 vec3 nW=normalize(normalize(vWN)+dn);
 normal=normalize(normal+(viewMatrix*vec4(dn,0.)).xyz);
 vec3 Vw=normalize(cameraPosition-vWP); float ndv=clamp(dot(nW,Vw),0.,1.);`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
 float crest=clamp(vH*0.4+0.5,0.,1.);
 vec3 body=mix(uDeep,uShallow,clamp(crest*0.65+(1.-ndv)*0.2,0.,1.));
 float slick=0.5+0.5*sin(vWP.x*0.045+sin(vWP.z*0.06)*2.)*sin(vWP.z*0.05+uTime*0.03);
 body*=0.86+0.26*slick;
 float fn=sin(vWP.x*1.7+uTime*0.6+sin(vWP.z*0.9))*sin(vWP.z*2.1-uTime*0.4+sin(vWP.x*1.3));
 float fine=smoothstep(0.55,0.95,fn)*smoothstep(0.25,0.9,crest)*dFade;
 float fo=clamp(vFoam*uFoam+fine*uFoam*0.6,0.,1.);
 diffuseColor.rgb=mix(body,uFoamCol,fo);
 roughnessFactor=mix(roughnessFactor,0.9,fo);
 totalEmissiveRadiance+=uFoamCol*fo*uFoamGlow;`)
      .replace('#include <opaque_fragment>', `vec3 Rw=reflect(-Vw,nW); float ry=max(Rw.y,0.);
 vec3 skyR=mix(uSkyHor,uSkyTop,pow(ry,0.55))+vec3(0.75,0.8,1.0)*uFlash;
 float fr=0.02+0.98*pow(1.-ndv,5.);
 outgoingLight=mix(outgoingLight,skyR,clamp(fr*uRefl*(1.-fo),0.,1.));
#include <opaque_fragment>`);
  };
  const sea = mk(seaGeometry(), mat, [0, sl, 0], [0, 0, 0], ctx.root, false); sea.frustumCulled = false;
  ctx.upd.push(t => { U.uTime.value = t; });
  ctx.seaU = U;
  return sea;
}

// ---------- đồ vật ----------
function lantern(ctx, par, p, light) {
  const g = new THREE.Group(); g.position.set(p[0], p[1], p[2]); par.add(g);
  const em = ctx.time === 'night' ? 2.6 : ctx.time === 'dusk' ? 1.5 : 0.35;
  const m = M('#b02418', 0.6, 0, { emissive: col('#ff4a1c'), emissiveIntensity: em });
  mk(new THREE.SphereGeometry(0.22, 14, 10), m, [0, 0, 0], [0, 0, 0], g, false).scale.set(1, 1.25, 1);
  const gold = M('#c8952e', 0.35, 0.8);
  mk(cyl(0.1, 0.1, 0.06), gold, [0, 0.28, 0], [0, 0, 0], g, false); mk(cyl(0.1, 0.1, 0.06), gold, [0, -0.28, 0], [0, 0, 0], g, false);
  mk(cyl(0.008, 0.008, 0.5, 4), gold, [0, 0.55, 0], [0, 0, 0], g, false); mk(cyl(0.03, 0.05, 0.25, 6), m, [0, -0.43, 0], [0, 0, 0], g, false);
  let L = null; const base = ctx.time === 'night' ? 24 : 10;
  if (light && ctx.night && ctx.lights < 4) { L = new THREE.PointLight('#ff8a4a', base, 12, 2); L.position.y = -0.1; g.add(L); ctx.lights++; }
  const sw = 0.03 + 0.03 * ctx.mood, ph = p[0] * 1.7 + p[2];
  ctx.upd.push(t => { const f = 1 + 0.12 * Math.sin(t * 11 + ph) * Math.sin(t * 7.3 + ph * 2); m.emissiveIntensity = em * f; if (L) L.intensity = base * f; g.rotation.z = sw * Math.sin(t * 1.3 + ph); });
  return g;
}
// đèn dầu treo (chòi): bầu kính vàng + quầng sáng + đèn ấm
function oilLamp(ctx, par, p, inten) {
  const g = new THREE.Group(); g.position.set(p[0], p[1], p[2]); par.add(g);
  const brass = M('#7a5a2a', 0.45, 0.7);
  mk(cyl(0.09, 0.07, 0.08, 10), brass, [0, -0.12, 0], [0, 0, 0], g, false);
  const glass = M('#ffd890', 0.3, 0, { emissive: col('#ffb050'), emissiveIntensity: 2.4, transparent: true, opacity: 0.9 });
  mk(new THREE.SphereGeometry(0.08, 12, 8), glass, [0, 0.0, 0], [0, 0, 0], g, false).scale.set(1, 1.5, 1);
  mk(cyl(0.008, 0.008, 0.3, 4), brass, [0, 0.25, 0], [0, 0, 0], g, false);
  const fl = new THREE.Sprite(new THREE.SpriteMaterial({ map: ctx.glow, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, opacity: 0.75 }));
  fl.scale.set(0.55, 0.55, 1); g.add(fl);
  const L = new THREE.PointLight('#ffa860', inten, 16, 1.6); L.position.y = -0.05; g.add(L); ctx.lights++;
  ctx.upd.push(t => { const f = 1 + 0.07 * Math.sin(t * 13.1) * Math.sin(t * 6.7); L.intensity = inten * f; fl.scale.setScalar(0.55 * f); g.rotation.z = 0.04 * Math.sin(t * 1.1); });
  return g;
}
function brazier(ctx, par, p, light) {
  const g = new THREE.Group(); g.position.set(p[0], p[1], p[2]); par.add(g);
  const bronze = M('#6a4a22', 0.45, 0.8);
  mk(cyl(0.05, 0.09, 0.85, 8), bronze, [0, 0.425, 0], [0, 0, 0], g);
  mk(cyl(0.22, 0.22, 0.05, 12), bronze, [0, 0.025, 0], [0, 0, 0], g);
  mk(lathe([[0, 0], [0.12, 0.01], [0.3, 0.14], [0.34, 0.22], [0.3, 0.22]], 16), bronze, [0, 0.85, 0], [0, 0, 0], g);
  mk(new THREE.SphereGeometry(0.22, 10, 6), M('#ff7a2a', 0.8, 0, { emissive: col('#ff6a1a'), emissiveIntensity: 2.2 }), [0, 1.0, 0], [0, 0, 0], g, false).scale.set(1, 0.4, 1);
  const fl = new THREE.Sprite(new THREE.SpriteMaterial({ map: ctx.glow, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
  fl.position.set(0, 1.3, 0); fl.scale.set(0.6, 0.9, 1); g.add(fl);
  let L = null;
  if (light && ctx.night && ctx.lights < 4) { L = new THREE.PointLight('#ff9a50', 26, 13, 2); L.position.y = 1.4; g.add(L); ctx.lights++; }
  const ph = p[0] * 3.1;
  ctx.upd.push(t => { const f = 1 + 0.15 * Math.sin(t * 12 + ph) * Math.sin(t * 5.3 + ph); fl.scale.set(0.6 * f, 0.9 * f, 1); if (L) L.intensity = 26 * f; });
}
function trough(par, p, ry, cracked) {
  const g = new THREE.Group(); g.position.set(p[0], p[1], p[2]); g.rotation.y = ry; par.add(g);
  const w = cracked ? M('#7a5c40', 0.95, 0, { map: noiseTex(13, '#cfcfcf', 0.4) }) : M('#a5784a', 0.7);
  mk(jitter(box(1.3, 0.32, 0.42, 6, 2, 2), cracked ? 0.03 : 0.005), w, [0, 0.16, 0], [0, 0, 0], g);
  mk(box(1.16, 0.04, 0.3), M('#2a1e14', 1), [0, 0.31, 0], [0, 0, 0], g, false);
  if (cracked) {
    const k = M('#0e0a06', 1); mk(box(1.02, 0.33, 0.016), k, [0.04, 0.16, 0.212], [0, 0, 0.05], g, false); mk(box(0.5, 0.012, 0.43), k, [-0.2, 0.322, 0], [0, 0.08, 0], g, false);
    mk(jitter(box(0.3, 0.06, 0.2, 2, 1, 2), 0.03), w, [0.85, 0.03, 0.25], [0, 0.6, 0.15], g); // mảnh vỡ rơi
  }
}
function pot(par, p, s = 1, c = '#8a4a2e') { return mk(lathe([[0, 0], [0.12 * s, 0.01], [0.2 * s, 0.1 * s], [0.22 * s, 0.2 * s], [0.16 * s, 0.3 * s], [0.12 * s, 0.32 * s], [0.14 * s, 0.36 * s]], 18), M(c, 0.75), p, [0, 0, 0], par); }
function areca(par, p) {
  const g = new THREE.Group(); g.position.set(p[0], p[1], p[2]); par.add(g);
  mk(lathe([[0, 0], [0.18, 0], [0.24, 0.3], [0.27, 0.34], [0, 0.34]], 16), M('#8a4a2e', 0.8), [0, 0, 0], [0, 0, 0], g);
  mk(cyl(0.03, 0.045, 1.3, 7), M('#7a755a', 0.8), [0, 0.99, 0], [0, 0, 0], g);
  const fg = new THREE.PlaneGeometry(0.22, 0.95, 1, 6); fg.translate(0, 0.475, 0);
  const fp = fg.attributes.position; for (let i = 0; i < fp.count; i++) { const y = fp.getY(i); fp.setZ(i, -0.45 * (y / 0.95) ** 2); fp.setX(i, fp.getX(i) * (1 - 0.6 * y / 0.95)); } fg.computeVertexNormals();
  const fm = M('#4c6b2e', 0.7, 0, { side: THREE.DoubleSide });
  for (let k = 0; k < 7; k++) { const pv = new THREE.Group(); pv.position.y = 1.62; pv.rotation.y = k * TAU / 7; g.add(pv); mk(fg, fm, [0, 0, 0], [-0.35 - 0.1 * (k % 2), 0, 0], pv); }
}
function rock(par, p, s, seed, sq = 0.6) {
  const g = jitter(new THREE.IcosahedronGeometry(s, 2), s * 0.45, 1, seed);
  const m = mk(g, M('#2d2b29', 0.7, 0, { map: noiseTex(seed + 50, '#cccccc', 0.35) }), p, [h3(seed, 1, 2), h3(seed, 3, 4) * 3, 0], par);
  m.scale.y = sq; return m;
}
function basketBoat(par, p, s = 1) {
  const g = new THREE.Group(); g.position.set(p[0], p[1], p[2]); par.add(g);
  const m = M('#3a2c20', 0.8, 0, { map: weaveTex(6, 3), side: THREE.DoubleSide });
  mk(new THREE.SphereGeometry(0.95 * s, 22, 8, 0, TAU, 0, Math.PI / 2), m, [0, 0, 0], [0, 0, 0], g).scale.y = 0.5;
  mk(new THREE.TorusGeometry(0.95 * s, 0.04, 6, 28), M('#6b5236', 0.8), [0, 0.01, 0], [Math.PI / 2, 0, 0], g);
  return g;
}
function nanBoat(par, p, ry, deck) {
  const g = new THREE.Group(); g.position.set(p[0], p[1], p[2]); g.rotation.y = ry; par.add(g);
  const m = M('#30241a', 0.75, 0, { map: weaveTex(10, 4), side: THREE.DoubleSide });
  mk(new THREE.SphereGeometry(1, 24, 10, 0, TAU, Math.PI / 2, Math.PI / 2), m, [0, 0, 0], [0, 0, 0], g).scale.set(0.9, 0.55, 2.6);
  const rim = mk(new THREE.TorusGeometry(1, 0.035, 6, 40), M('#7a5c3a', 0.8), [0, 0.01, 0], [Math.PI / 2, 0, 0], g); rim.scale.set(0.9, 2.6, 1);
  for (const z of [-1.5, -0.55, 1.55]) { const hw = 0.9 * Math.sqrt(1 - (z / 2.6) ** 2); mk(cyl(0.025, 0.025, hw * 2, 5), M('#8a6a44', 0.8), [0, 0.0, z], [0, 0, Math.PI / 2], g); }
  if (deck) mk(cyl(1, 1, 0.04, 24), M('#5a4430', 0.9), [0, -0.2, 0], [0, 0, 0], g).scale.set(0.8, 1, 2.35);
  return g;
}
function footprints(ctx, from, to, n) {
  const m = M('#a8916a', 1, 0, { transparent: true, opacity: 0.55, polygonOffset: true, polygonOffsetFactor: -2 });
  const geo = new THREE.CircleGeometry(0.07, 8); geo.rotateX(-Math.PI / 2);
  const ry = Math.atan2(to[0] - from[0], to[1] - from[1]);
  for (let i = 0; i < n; i++) {
    const k = i / (n - 1), side = i % 2 ? 1 : -1;
    const x = from[0] + (to[0] - from[0]) * k + Math.cos(ry) * 0.12 * side, z = from[1] + (to[1] - from[1]) * k - Math.sin(ry) * 0.12 * side;
    const f = mk(geo, m, [x, groundH(x, z) + 0.012, z], [0, ry, 0], ctx.root, false); f.scale.set(1, 1, 1.9);
  }
}
function banner(ctx, par, p, c, i) {
  const g = new THREE.PlaneGeometry(0.7, 3, 2, 10); g.translate(0, -1.5, 0);
  mk(g, MP(c, 0.6, 0, { side: THREE.DoubleSide, sheen: 1, sheenColor: col('#ffd9a0') }), p, [0, 0, 0], par);
  mk(cyl(0.025, 0.025, 0.9, 5), M('#c8952e', 0.35, 0.8), [p[0], p[1], p[2]], [0, 0, Math.PI / 2], par);
  const pa = g.attributes.position, base = pa.array.slice(), w = 0.06 + 0.04 * ctx.mood;
  ctx.upd.push(t => { for (let k = 0; k < pa.count; k++) { const y = base[k * 3 + 1]; pa.setZ(k, Math.sin(y * 1.7 + t * 2.3 + i) * w * (-y / 3)); } pa.needsUpdate = true; g.computeVertexNormals(); });
}

// ---------- các bối cảnh ----------
function buildHut(ctx) {
  // chòi lùi xa về sau-trái: hai diễn viên đứng giữa sân trống, camera không chĩa vào cửa tối
  const A = ctx.A, dark = ctx.night, g = new THREE.Group(); g.position.set(-6.2, 0, -2.2); g.rotation.y = 0.12; ctx.root.add(g);
  const mud = M('#8d6b4a', 0.95, 0, { map: noiseTex(7, '#d0c8bc', 0.45, 2, 2) });
  mk(jitter(box(3.6, 2.0, 2.8, 6, 4, 5), 0.05), mud, [0, 1.0, 0], [0, 0, 0], g);
  // cửa: ban đêm có ánh đèn trong chòi hắt ra
  mk(box(0.85, 1.55, 0.06), dark ? M('#3a2210', 1, 0, { emissive: col('#ff9a40'), emissiveIntensity: ctx.time === 'night' ? 1.1 : 0.6 }) : M('#150e09', 1), [0.3, 0.78, 1.42], [0, 0, 0], g);
  const bam = M('#a88c58', 0.7);
  mk(cyl(0.05, 0.05, 1.15, 6), bam, [0.3, 1.6, 1.46], [0, 0, Math.PI / 2], g);
  for (const x of [-0.15, 0.75]) mk(cyl(0.045, 0.05, 1.6, 6), bam, [x, 0.8, 1.46], [0, 0, 0], g);
  mk(jitter(box(1.2, 0.16, 0.42, 4, 1, 2), 0.03), M('#5a4430', 0.95, 0, { map: noiseTex(8, '#bbbbbb', 0.5) }), [0.3, 0.08, 1.66], [0, 0, 0.03], g);
  const roof = new THREE.Group(); roof.rotation.z = 0.035; g.add(roof);
  const th = M('#8a7246', 1, 0, { map: thatchTex() });
  for (const s of [1, -1]) mk(jitter(box(4.4, 0.22, 2.3, 14, 1, 8), 0.09, 1, s), th, [0, 2.36, 0.93 * s], [0.575 * s, 0, 0], roof);
  mk(jitter(cyl(0.1, 0.1, 4.5, 8), 0.04), th, [0, 2.98, 0], [0, 0, Math.PI / 2], roof);
  const tri = new THREE.Shape([new THREE.Vector2(-1.4, 0), new THREE.Vector2(1.4, 0), new THREE.Vector2(0, 0.95)]);
  mk(new THREE.ShapeGeometry(tri), mud, [1.79, 2.0, 0], [0, Math.PI / 2, 0], g); mk(new THREE.ShapeGeometry(tri), mud, [-1.79, 2.0, 0], [0, -Math.PI / 2, 0], g);
  const st = new THREE.Group(); st.position.set(-9.2, 0, 0.2); ctx.root.add(st);
  mk(new THREE.CircleGeometry(0.55, 16), M('#2a2622', 1), [0, 0.01, 0], [-Math.PI / 2, 0, 0], st, false);
  for (let k = 0; k < 3; k++) { const a = k * TAU / 3; mk(jitter(box(0.16, 0.22, 0.2), 0.03), M('#7a4a32', 0.9), [Math.cos(a) * 0.22, 0.11, Math.sin(a) * 0.22], [0, a, 0], st); }
  pot(st, [0, 0.2, 0], 1, '#3a2a22'); pot(ctx.root, [-9.9, 0, -1.0], 0.9);
  for (const x of [0.8, 4.4]) mk(cyl(0.04, 0.05, 2.0, 6), bam, [x, 1.0, -3.2], [0, 0, 0.03], ctx.root);
  const ng = new THREE.PlaneGeometry(3.6, 1.5, 20, 8); const np = ng.attributes.position;
  for (let i = 0; i < np.count; i++) { const u = (np.getX(i) + 1.8) / 3.6; np.setY(i, np.getY(i) - 0.28 * Math.sin(Math.PI * u)); np.setZ(i, 0.06 * Math.sin(u * 9 + np.getY(i) * 3)); } ng.computeVertexNormals();
  const net = mk(ng, M('#ffffff', 0.9, 0, { map: netTex(), alphaTest: 0.4, side: THREE.DoubleSide }), [2.6, 1.15, -3.2], [0, 0, 0], ctx.root);
  ctx.upd.push(t => { net.rotation.x = 0.04 * (1 + ctx.mood) * Math.sin(t * 1.1); });
  basketBoat(ctx.root, [3.2, groundH(3.2, -6.3) + 0.02, -6.3], 0.9);
  rock(ctx.root, [-8, groundH(-8, -9), -9], 1.2, 3); rock(ctx.root, [-10, groundH(-10, -8) - 0.2, -8], 0.8, 4);
  // diễn viên giữa sân
  const W = [0.4, 0, 2.0], F = [2.8, 0, 4.6];
  A.wife = { pos: W, rotY: 0 }; A.fisherman = { pos: F, rotY: 0 };
  // máng lợn vỡ: cạnh hông bà lão, thấp, lệch khỏi trục nhìn của cả hai
  const dx = F[0] - W[0], dz = F[2] - W[2], dl = Math.hypot(dx, dz), ux = dx / dl, uz = dz / dl;
  trough(ctx.root, [W[0] + uz * 1.6 - ux * 0.5, 0, W[2] - ux * 1.6 - uz * 0.5], Math.atan2(ux, uz) + 0.4, true);
  footprints(ctx, [5, 8], [F[0] + 0.3, F[2] + 0.5], 10);
  if (dark) {
    const night = ctx.time === 'night';
    // cột treo đèn dầu sau lưng bà lão (ngoài vùng phía trước mặt diễn viên)
    const px = W[0] - ux * 1.3 - uz * 0.9, pz = W[2] - uz * 1.3 + ux * 0.9;
    mk(cyl(0.035, 0.045, 2.4, 6), bam, [px, 1.2, pz], [0, 0, 0], ctx.root);
    mk(cyl(0.02, 0.02, 0.5, 5), bam, [px + ux * 0.22, 2.3, pz + uz * 0.22], [0, Math.atan2(ux, uz), Math.PI / 2], ctx.root).rotation.set(Math.PI / 2, 0, 0);
    oilLamp(ctx, ctx.root, [px + ux * 0.4, 2.0, pz + uz * 0.4], night ? 30 : 18);
    // ánh trong chòi hắt ra cửa
    const dL = new THREE.PointLight('#ff9040', night ? 14 : 8, 9, 2); dL.position.set(-5.6, 1.0, 0.4); ctx.root.add(dL); ctx.lights++;
    // ánh trăng / hoàng hôn chiếu chéo phía trước hai người — đọc rõ mặt
    const fill = new THREE.PointLight(night ? '#9fb4ff' : '#ffb27a', night ? 22 : 18, 20, 1.5);
    fill.position.set((W[0] + F[0]) / 2 + 3.5, 3.2, (W[2] + F[2]) / 2 - 1.0); ctx.root.add(fill); ctx.lights++;
    ctx.hutBoost = night ? 0.45 : 0.3;
  }
}
function buildHouse(ctx) {
  const A = ctx.A, g = new THREE.Group(); g.position.set(-4.5, 0, -3.5); ctx.root.add(g);
  mk(box(10.2, 0.3, 5.8), M('#8a8070', 0.9, 0, { map: noiseTex(17, '#cccccc', 0.3, 3, 1) }), [0, 0.15, 0.2], [0, 0, 0], g);
  mk(box(9, 2.4, 4), M('#d6cbb2', 0.9, 0, { map: noiseTex(18, '#dddddd', 0.25, 3, 1) }), [0, 1.5, -0.4], [0, 0, 0], g);
  const wood = M('#8a5a32', 0.6), door = M('#5a3820', 0.7);
  for (const x of [-4.4, -1.5, 1.5, 4.4]) { mk(cyl(0.12, 0.13, 2.4, 12), wood, [x, 1.5, 2.6], [0, 0, 0], g); mk(cyl(0.18, 0.18, 0.12, 12), M('#77726a', 0.8), [x, 0.36, 2.6], [0, 0, 0], g); }
  for (const x of [-3, 0, 3]) { mk(box(1.4, 1.95, 0.08), door, [x, 1.3, 1.62], [0, 0, 0], g); for (let k = -2; k <= 2; k++) mk(box(0.03, 1.8, 0.02), M('#3a2414', 0.8), [x + k * 0.26, 1.3, 1.67], [0, 0, 0], g, false); }
  mk(box(9.6, 0.18, 0.2), wood, [0, 2.7, 2.6], [0, 0, 0], g);
  const roof = hipRoof(11, 6.6, 2.0, 0.3, M('#a8583c', 0.75, 0, { map: tileTex('#a8583c'), side: THREE.DoubleSide })); roof.position.set(0, 2.75, 0.1); g.add(roof);
  mk(new THREE.PlaneGeometry(15, 10), M('#ffffff', 0.85, 0, { map: brickTex(7, 5) }), [-4.5, 0.012, 3.6], [-Math.PI / 2, 0, 0], ctx.root, false);
  const bam = M('#b29660', 0.7);
  for (const x of [2.2, 4.2]) mk(cyl(0.07, 0.08, 2.3, 8), bam, [x, 1.15, 8.2], [0, 0, 0], ctx.root);
  mk(cyl(0.06, 0.06, 2.5, 8), bam, [3.2, 2.2, 8.2], [0, 0, Math.PI / 2], ctx.root);
  for (let k = 0; k < 8; k++) mk(cyl(0.035, 0.035, 1.1, 5), bam, [4.5 + k * 0.25, 0.55, 8.2], [0, 0, 0], ctx.root);
  mk(lathe([[0, 0], [0.3, 0.02], [0.45, 0.35], [0.42, 0.62], [0.3, 0.75], [0.32, 0.8], [0, 0.8]], 22), M('#4a3020', 0.3, 0.05), [-10.4, 0, 1.0], [0, 0, 0], ctx.root);
  // cây cau: dời xa ra hai bên, không nằm sau đầu diễn viên
  areca(ctx.root, [-11.6, 0, -1.6]); areca(ctx.root, [6.4, 0, -0.4]);
  trough(ctx.root, [1.9, 0, 1.4], -0.3, false);
  rock(ctx.root, [9, groundH(9, -10), -10], 1.3, 6);
  basketBoat(ctx.root, [7, groundH(7, -6.5) + 0.02, -6.5], 0.95);
  A.wife = { pos: [-3.2, 0, 2.5], rotY: 0 }; A.fisherman = { pos: [0.8, 0, 5.0], rotY: 0 };
}
function buildMansion(ctx) {
  const A = ctx.A, g = new THREE.Group(); g.position.set(-2, 0, -7); ctx.root.add(g);
  const stone = M('#ffffff', 0.85, 0, { map: stoneTex(5, 2) });
  mk(box(16, 0.6, 8), stone, [0, 0.3, 0], [0, 0, 0], g);
  for (let k = 0; k < 3; k++) mk(box(4.4, 0.2, 0.5), stone, [0, 0.1 + k * 0.2, 4.75 - k * 0.5], [0, 0, 0], g);
  mk(box(14, 3.2, 5), M('#4a2a1a', 0.7), [0, 2.2, -0.8], [0, 0, 0], g);
  const red = M('#8e1b14', 0.4, 0.05), gold = M('#c8952e', 0.35, 0.85);
  for (let k = -2; k <= 2; k++) {
    mk(box(2.0, 2.4, 0.08), M('#6a1810', 0.6), [k * 2.6, 2.0, 1.72], [0, 0, 0], g);
    mk(box(1.6, 0.06, 0.04), gold, [k * 2.6, 2.6, 1.78], [0, 0, 0], g, false); mk(box(1.6, 0.06, 0.04), gold, [k * 2.6, 1.4, 1.78], [0, 0, 0], g, false);
  }
  for (let k = -3; k <= 3; k++) { const x = k * 2.3; mk(cyl(0.18, 0.2, 3.4, 14), red, [x, 2.3, 2.7], [0, 0, 0], g); mk(cyl(0.26, 0.26, 0.18, 14), gold, [x, 0.69, 2.7], [0, 0, 0], g); }
  mk(box(15, 0.25, 0.3), red, [0, 4.0, 2.7], [0, 0, 0], g);
  const roof = hipRoof(17.5, 9, 2.8, 0.9, M('#5c4a42', 0.7, 0, { map: tileTex('#5c4a42'), side: THREE.DoubleSide })); roof.position.set(0, 4.05, 0); g.add(roof);
  for (let k = -2; k <= 2; k++) lantern(ctx, g, [k * 2.3 + 1.15, 3.35, 3.0], Math.abs(k) === 1);
  mk(new THREE.PlaneGeometry(24, 14), M('#ffffff', 0.85, 0, { map: stoneTex(8, 5) }), [-2, 0.012, 2.6], [-Math.PI / 2, 0, 0], ctx.root, false);
  const sc = new THREE.Group(); sc.position.set(7.5, 0, 4); sc.rotation.y = -0.6; ctx.root.add(sc);
  mk(box(3.6, 2.5, 0.45), M('#cfc4ad', 0.9), [0, 1.25, 0], [0, 0, 0], sc); mk(box(2.6, 1.6, 0.05), red, [0, 1.3, 0.25], [0, 0, 0], sc);
  mk(new THREE.TorusGeometry(0.5, 0.07, 8, 28), gold, [0, 1.3, 0.3], [0, 0, 0], sc); mk(new THREE.TubeGeometry(new Helix(0.32, 0.01, 1.6), 40, 0.05, 6), gold, [0, 1.3, 0.32], [Math.PI / 2, 0, 0], sc);
  mk(box(3.9, 0.2, 0.6), M('#5c4a42', 0.7), [0, 2.6, 0], [0, 0, 0], sc);
  const stb = new THREE.Group(); stb.position.set(11, 0, -12); stb.rotation.y = -0.3; ctx.root.add(stb);
  const dw = M('#2e2418', 0.95, 0, { map: noiseTex(33, '#999999', 0.5) });
  for (const x of [-3, 0, 3]) for (const z of [-1.5, 1.5]) mk(cyl(0.1, 0.12, 2.4, 6), dw, [x, 1.2, z], [0, 0, 0], stb);
  mk(box(6.4, 2.2, 0.1), dw, [0, 1.1, -1.55], [0, 0, 0], stb);
  const th = M('#4a3c26', 1, 0, { map: thatchTex() });
  for (const s of [1, -1]) mk(jitter(box(7, 0.2, 2.2, 10, 1, 5), 0.08, 1, s + 9), th, [0, 2.8, 0.9 * s], [0.45 * s, 0, 0], stb);
  mk(jitter(new THREE.SphereGeometry(0.9, 12, 8), 0.3), M('#6b5a30', 1), [1.5, 0.3, -0.6], [0, 0, 0], stb).scale.y = 0.45;
  const chair = new THREE.Group(); chair.position.set(-2, 0.6, -3.75); ctx.root.add(chair);
  const cw = M('#4a2414', 0.45, 0.05);
  mk(box(0.7, 0.08, 0.6), cw, [0, 0.45, 0], [0, 0, 0], chair); mk(box(0.7, 0.9, 0.08), cw, [0, 0.9, -0.28], [0, 0, 0], chair);
  for (const x of [-0.31, 0.31]) for (const z of [-0.26, 0.26]) mk(box(0.06, 0.45, 0.06), cw, [x, 0.22, z], [0, 0, 0], chair);
  mk(new THREE.TorusGeometry(0.2, 0.025, 6, 16, Math.PI), gold, [0, 1.35, -0.28], [0, 0, 0], chair);
  A.wife = { pos: [-2, 0.6, -3.6], rotY: 0 }; A.fisherman = { pos: [-0.8, 0, 2.0], rotY: 0 };
  A.extras = [{ kind: 'servant', pos: [-3.3, 0.6, -3.9], rotY: 0.2 }, { kind: 'servant', pos: [-0.7, 0.6, -3.9], rotY: -0.2 }];
}
function buildPalace(ctx) {
  const A = ctx.A, P0 = 0.45, g = new THREE.Group(); ctx.root.add(g);
  const stone = M('#ffffff', 0.85, 0, { map: stoneTex(6, 6) });
  mk(box(24, P0 + 3, 22), stone, [0, (P0 - 3) / 2, -2], [0, 0, 0], g);
  mk(new THREE.PlaneGeometry(23.8, 21.8), M('#3a2620', 0.4, 0.1), [0, P0 + 0.005, -2], [-Math.PI / 2, 0, 0], g, false);
  for (let k = 0; k < 2; k++) mk(box(8, 0.225, 0.62), stone, [0, P0 - 0.1125 - k * 0.225, 9.3 + k * 0.6], [0, 0, 0], g);
  const carpet = ctex(64, 256, (c) => { c.fillStyle = '#7a1010'; c.fillRect(0, 0, 64, 256); c.fillStyle = '#c8952e'; c.fillRect(3, 0, 4, 256); c.fillRect(57, 0, 4, 256); for (let y = 8; y < 256; y += 24) { c.beginPath(); c.arc(32, y, 6, 0, TAU); c.fill(); } });
  mk(new THREE.PlaneGeometry(3, 15), MP('#ffffff', 0.9, 0, { map: carpet, sheen: 1, sheenColor: col('#ff8080') }), [0, P0 + 0.012, 0.3], [-Math.PI / 2, 0, 0], g, false);
  const red = M('#8e1b14', 0.38, 0.05), gold = M('#d4a64a', 0.3, 0.9);
  for (let k = 0; k < 3; k++) mk(box(7 - k * 1.6, 0.2, 4 - k * 0.8), k === 2 ? gold : red, [0, P0 + 0.1 + k * 0.2, -9.4 - k * 0.3], [0, 0, 0], g);
  const DAIS = P0 + 0.6;
  const th = new THREE.Group(); th.position.set(0, DAIS, -9.75); g.add(th);
  mk(box(1.5, 0.46, 0.7), gold, [0, 0.23, 0], [0, 0, 0], th);
  mk(box(1.7, 1.9, 0.2), gold, [0, 0.95, -0.42], [0, 0, 0], th);
  mk(box(1.1, 1.3, 0.05), red, [0, 1.0, -0.31], [0, 0, 0], th);
  mk(new THREE.TorusGeometry(0.55, 0.07, 8, 20, Math.PI), gold, [0, 1.9, -0.42], [0, 0, 0], th);
  for (const x of [-0.82, 0.82]) { mk(box(0.12, 0.3, 0.7), gold, [x, 0.6, 0], [0, 0, 0], th); mk(new THREE.SphereGeometry(0.08, 10, 8), gold, [x, 0.79, 0.3], [0, 0, 0], th); }
  const scr = ctex(256, 128, (c) => { c.fillStyle = '#6a120e'; c.fillRect(0, 0, 256, 128); c.strokeStyle = '#d4a64a'; c.lineWidth = 3; c.strokeRect(6, 6, 244, 116); c.beginPath(); c.arc(128, 60, 40, 0, TAU); c.stroke(); for (let k = 0; k < 24; k++) { const a = k * TAU / 24; c.beginPath(); c.moveTo(128 + Math.cos(a) * 44, 60 + Math.sin(a) * 44); c.lineTo(128 + Math.cos(a) * 58, 60 + Math.sin(a) * 58); c.stroke(); } c.fillStyle = 'rgba(212,166,74,.8)'; c.beginPath(); c.ellipse(128, 60, 18, 28, 0.4, 0, TAU); c.fill(); });
  mk(box(8, 5.5, 0.3), M('#ffffff', 0.5, 0.2, { map: scr }), [0, P0 + 2.75, -11.8], [0, 0, 0], g);
  const helixG = new THREE.TubeGeometry(new Helix(0.4, 5.6, 2.2), 70, 0.09, 6);
  for (const z of [-10, -6, -2, 2, 6]) for (const sx of [-1, 1]) {
    mk(cyl(0.32, 0.34, 7, 16), red, [sx * 5.2, P0 + 3.5, z], [0, 0, 0], g); mk(cyl(0.45, 0.45, 0.3, 16), gold, [sx * 5.2, P0 + 0.15, z], [0, 0, 0], g);
    mk(helixG, gold, [sx * 5.2, P0 + 0.6, z], [0, 0, 0], g); mk(new THREE.SphereGeometry(0.16, 10, 8), gold, [sx * 5.2 + 0.4, P0 + 6.2, z], [0, 0, 0], g);
    mk(cyl(0.3, 0.3, 7, 12), red, [sx * 10.5, P0 + 3.5, z], [0, 0, 0], g);
  }
  mk(box(24, 0.15, 22), M('#3a1a12', 0.8), [0, P0 + 7.05, -2], [0, 0, 0], g);
  const tm = M('#b88a3a', 0.55, 0.3, { map: tileTex('#c2903c'), side: THREE.DoubleSide });
  const r1 = hipRoof(27, 24, 3.0, 1.3, tm); r1.position.set(0, P0 + 7.1, -2); g.add(r1);
  mk(box(12, 1.8, 9.5), red, [0, P0 + 9.3, -2], [0, 0, 0], g);
  const r2 = hipRoof(17, 13.5, 2.4, 1.1, tm); r2.position.set(0, P0 + 10.2, -2); g.add(r2);
  mk(box(6.5, 1.6, 4.5), red, [0, P0 + 12.2, -2], [0, 0, 0], g);
  const r3 = hipRoof(9.5, 7, 2.1, 0.9, tm); r3.position.set(0, P0 + 13.0, -2); g.add(r3);
  for (let x = -11; x <= 11; x += 1) mk(cyl(0.06, 0.06, 0.9, 6), red, [x, P0 + 0.45, -12.7], [0, 0, 0], g);
  mk(box(22.4, 0.12, 0.16), gold, [0, P0 + 0.95, -12.7], [0, 0, 0], g);
  let bi = 0; for (const z of [-8, -1, 5]) for (const sx of [-1, 1]) banner(ctx, g, [sx * 7.0, P0 + 5.6, z], bi % 2 ? '#c8a02a' : '#a01818', bi++);
  for (const sx of [-1, 1]) {
    const x = sx * 8.3; mk(box(1.2, 0.08, 10), red, [x, P0 + 0.75, 0], [0, 0, 0], g);
    for (const z of [-4.6, 4.6]) for (const dx of [-0.5, 0.5]) mk(box(0.07, 0.72, 0.07), red, [x + dx, P0 + 0.36, z], [0, 0, 0], g);
    for (let z = -4; z <= 4; z += 1.0) { mk(cyl(0.14, 0.09, 0.08, 12), gold, [x - 0.25, P0 + 0.83, z], [0, 0, 0], g, false); mk(cyl(0.1, 0.06, 0.07, 10), M('#e8e2d4', 0.4), [x + 0.25, P0 + 0.83, z + 0.4], [0, 0, 0], g, false); }
  }
  const gong = new THREE.Group(); gong.position.set(8, P0, -9.5); gong.rotation.y = -0.6; g.add(gong);
  for (const x of [-0.9, 0.9]) mk(cyl(0.06, 0.07, 2.2, 8), red, [x, 1.1, 0], [0, 0, 0], gong);
  mk(cyl(0.06, 0.06, 2.0, 8), red, [0, 2.15, 0], [0, 0, Math.PI / 2], gong);
  mk(cyl(0.6, 0.6, 0.06, 32), gold, [0, 1.3, 0], [Math.PI / 2, 0, 0], gong); mk(new THREE.SphereGeometry(0.15, 12, 8), gold, [0, 1.3, 0.05], [0, 0, 0], gong);
  const night = ctx.time === 'night', cI = night ? 34 : ctx.time === 'dusk' ? 22 : 12;
  const cL = new THREE.PointLight('#ffb060', cI, 13, 2); cL.position.set(0, P0 + 2.8, -6.6); g.add(cL); ctx.lights++;
  ctx.upd.push(t => { cL.intensity = cI * (1 + 0.08 * Math.sin(t * 9.1) * Math.sin(t * 4.3)); });
  for (const sx of [-1, 1]) brazier(ctx, g, [sx * 2.7, DAIS, -10.6], true);
  for (const z of [-4, 2]) for (const sx of [-1, 1]) lantern(ctx, g, [sx * 2.2, P0 + 5.6, z], sx > 0 && z === 2);
  A.wife = { pos: [0, DAIS, -9.6], rotY: 0 }; A.fisherman = { pos: [0, P0, 3.5], rotY: Math.PI };
  A.extras = []; for (const z of [-4, -1, 2, 5]) for (const sx of [-1, 1]) A.extras.push({ kind: 'guard', pos: [sx * 3.2, P0, z], rotY: -sx * Math.PI / 2 });
  A.focus = [0, P0 + 1.4, -3];
}
function buildShore(ctx) {
  const A = ctx.A;
  for (let k = 0; k < 6; k++) { const x = -9.5 + (k % 3) * 1.4 + h3(k, 1, 1), z = -8 - (k / 3 | 0) * 1.5; rock(ctx.root, [x, groundH(x, z) - 0.1, z], 0.6 + h3(k, 2, 2) * 0.9, 10 + k); }
  for (let k = 0; k < 5; k++) { const x = 8 + h3(k, 5, 5) * 4, z = -9 - h3(k, 6, 6) * 4; rock(ctx.root, [x, groundH(x, z) - 0.2, z], 0.7 + h3(k, 7, 7) * 1.1, 30 + k); }
  basketBoat(ctx.root, [-3.5, groundH(-3.5, 2.5) + 0.02, 2.5], 1);
  basketBoat(ctx.root, [4.6, groundH(4.6, 3.6) + 0.02, 3.6], 0.85);
  const nb = nanBoat(ctx.root, [5.5, groundH(5.5, -1.5) + 0.38, -1.5], 0.4, false); nb.rotation.z = 0.08;
  const bam = M('#8a7450', 0.8), xs = [-9.2, -7.5, -5.8, -4.2, 4.6, 6.2, 7.8, 9.4];
  xs.forEach((x0, k) => { const x = x0 + (h3(k, 8, 8) - 0.5) * 0.6, z = -9.5 - h3(k, 9, 9) * 3; const hh = 1.8 + h3(k, 3, 9); mk(cyl(0.035, 0.045, hh, 6), bam, [x, groundH(x, z) + hh / 2 - 0.3, z], [(h3(k, 1, 4) - 0.5) * 0.2, 0, (h3(k, 4, 1) - 0.5) * 0.2], ctx.root); });
  const fp = [1.2, -6]; footprints(ctx, [4, 7], [fp[0], fp[1] + 0.5], 16);
  const fish = [-0.4, -0.5, -10.6];
  A.fisherman = { pos: [fp[0], groundH(fp[0], fp[1]), fp[1]], rotY: 0 };
  A.fish = { pos: fish, rotY: 0 };
  A.wife = { pos: [-2.5, groundH(-2.5, -3), -3], rotY: 0 };
  A.focus = [(fp[0] + fish[0]) / 2, 0.6, (fp[1] + fish[2]) / 2];
}
function buildSeaSet(ctx) {
  const A = ctx.A, BY = 0.3, boat = nanBoat(ctx.root, [0, BY, 0], 0, true);
  const roll = 0.01 + 0.01 * ctx.mood;
  ctx.upd.push(t => { boat.rotation.z = roll * Math.sin(t * 0.9); boat.rotation.x = roll * 0.4 * Math.sin(t * 0.7 + 1); });
  mk(new THREE.TorusGeometry(0.25, 0.012, 4, 24), M('#4a3a28', 0.9), [-0.35, -0.16, -1.05], [Math.PI / 2, 0, 0], boat);
  mk(cyl(0.025, 0.03, 2.6, 6), M('#8a7450', 0.8), [-0.55, -0.1, -0.9], [0.2, 0, 1.25], boat);
  if (ctx.night) {
    mk(cyl(0.025, 0.03, 2.1, 6), M('#7a6040', 0.8), [-0.62, 0.87, 1.0], [0, 0, 0], boat);
    mk(cyl(0.015, 0.015, 0.45, 4), M('#7a6040', 0.8), [-0.45, 1.9, 1.0], [0, 0, Math.PI / 2], boat);
    lantern(ctx, boat, [-0.3, 1.5, 1.0], true);
  }
  const mh = M('#34404a', 1);
  mk(new THREE.SphereGeometry(1, 16, 8), mh, [-200, -4, -320], [0, 0, 0], ctx.root, false).scale.set(110, 14, 30);
  A.fisherman = { pos: [0, BY - 0.18, 0.45], rotY: 0 };
  A.fish = { pos: [1.9, -0.06, 1.3], rotY: 0 };
  A.wife = { pos: [0, BY - 0.18, -1.2], rotY: 0 };
  A.focus = [0.95, 0.7, 0.85];
}

// ---------- thời điểm trong ngày ----------
const TOD = {
  dawn: { top: '#5d7fae', hor: '#f2cfa0', bot: '#8fa6a8', sun: '#ffcf96', dir: [0.45, 0.16, -1], key: 2.4, hemi: 0.75, env: 0.5, exp: 1.0, fog: 0.005 },
  day: { top: '#3f7fc4', hor: '#cfe3ea', bot: '#8fb0b0', sun: '#fff1d8', dir: [0.5, 1.2, 0.45], key: 3.0, hemi: 0.8, env: 0.6, exp: 0.95, fog: 0.0032 },
  dusk: { top: '#3b3f6e', hor: '#f09a5c', bot: '#6e5a58', sun: '#ff9a55', dir: [-0.7, 0.16, 0.9], key: 2.2, hemi: 0.55, env: 0.45, exp: 1.02, fog: 0.006 },
  night: { top: '#0b1428', hor: '#2a3a58', bot: '#0d131c', sun: '#b8c8ff', dir: [-0.3, 0.7, -0.6], key: 1.0, hemi: 0.48, env: 0.35, exp: 1.1, fog: 0.008 },
};

export function buildSet(scene, shot = {}) {
  const set = ['hut', 'house', 'mansion', 'palace', 'shore', 'sea'].includes(shot.set) ? shot.set : 'shore';
  const time = TOD[shot.time] ? shot.time : 'day', T = TOD[time];
  const mood = clamp(Math.round(shot.sea_mood ?? 0), 0, 5), Mx = MOOD.M[mood];
  const R = rand(hashStr(set + '|' + time) + mood * 7919);
  const root = new THREE.Group(); root.name = 'set_' + set; scene.add(root);
  const A = { fisherman: { pos: [0, 0, 2], rotY: Math.PI }, wife: { pos: [-2, 0, 0], rotY: 0 }, fish: { pos: [0, -0.5, -10], rotY: 0 }, focus: null, extras: [] };
  const ctx = { root, upd: [], R, A, time, mood, night: time === 'night' || time === 'dusk', lights: 0, glow: glowTex(), seaU: null, hutBoost: 0 };
  const sl = set === 'sea' ? 0 : -0.55;

  // ---- bầu trời ----
  const top = col(T.top).lerp(col(MOOD.sTop[mood]), Mx * (time === 'night' ? 0.3 : 1));
  const hor = col(T.hor).lerp(col(MOOD.sHor[mood]), Mx * (time === 'night' ? 0.35 : 1));
  const bot = col(T.bot).lerp(col('#1e2226'), Mx * 0.8);
  if (set === 'palace' && time !== 'night') hor.lerp(col('#f0b070'), 0.15);
  const dir = new THREE.Vector3(...T.dir).normalize();
  const skyU = { top: { value: top }, hor: { value: hor }, bot: { value: bot }, sunDir: { value: dir.clone() },
    sunCol: { value: col(T.sun).multiplyScalar((1 - 0.92 * Mx) * (time === 'night' ? 0.45 : 1)) }, flash: { value: 0 } };
  const skyMat = new THREE.ShaderMaterial({
    uniforms: skyU, side: THREE.BackSide, depthWrite: false, fog: false,
    vertexShader: 'varying vec3 vD; void main(){ vD=position; vec4 p=projectionMatrix*modelViewMatrix*vec4(position,1.); p.z=p.w*0.99999; gl_Position=p; }',
    fragmentShader: `uniform vec3 top,hor,bot,sunDir,sunCol; uniform float flash; varying vec3 vD;
void main(){ vec3 d=normalize(vD); float h=d.y;
 vec3 c = h>0.0 ? mix(hor,top,pow(clamp(h,0.,1.),0.55)) : mix(hor,bot,clamp(-h*6.,0.,1.));
 float s=max(dot(d,normalize(sunDir)),0.);
 c += sunCol*(pow(s,900.)*6.+pow(s,24.)*0.35+pow(s,4.)*0.12)*step(-0.02,h);
 c += vec3(0.75,0.8,1.0)*flash*(0.6+0.4*clamp(h,0.,1.));
 gl_FragColor=vec4(c,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
}` });
  const skyGeo = new THREE.SphereGeometry(300, 32, 16);
  const sky = new THREE.Mesh(skyGeo, skyMat); sky.frustumCulled = false; sky.renderOrder = -1; root.add(sky);
  scene.fog = new THREE.FogExp2(hor.clone(), T.fog + 0.02 * Math.pow(Mx, 1.5));
  scene.background = null;

  // mây
  const ct = cloudTex(), cTint = col(time === 'dusk' ? '#ffc09a' : time === 'dawn' ? '#ffe4c8' : time === 'night' ? '#46527a' : '#ffffff').lerp(col('#3a3e44'), Mx);
  const clouds = [];
  for (let i = 0; i < 12 + mood * 4; i++) {
    const a = R() < 0.7 ? -Math.PI * (0.1 + R() * 0.8) : R() * TAU, d = 140 + R() * 90, w = 50 + R() * 70;
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: ct, color: cTint.clone().multiplyScalar(0.85 + R() * 0.25), transparent: true, depthWrite: false, fog: false, opacity: 0.55 + 0.4 * Mx }));
    s.scale.set(w, w * (0.3 + 0.2 * R()), 1); s.userData = { a, d, y: (mood >= 4 ? 14 : 26) + R() * 30 * (1 - 0.4 * Mx), sp: (0.0006 + R() * 0.0008) * (1 + mood) };
    root.add(s); clouds.push(s);
  }
  ctx.upd.push(t => { for (const s of clouds) { const u = s.userData, a = u.a + u.sp * t; s.position.set(Math.cos(a) * u.d, u.y, Math.sin(a) * u.d); } });

  // ---- địa hình, bối cảnh, biển ----
  if (set !== 'sea') buildTerrain(ctx, sl);
  ({ hut: buildHut, house: buildHouse, mansion: buildMansion, palace: buildPalace, shore: buildShore, sea: buildSeaSet })[set](ctx);
  if (set !== 'shore' && set !== 'sea' && set !== 'palace') {
    const w = A.wife.pos, f = A.fisherman.pos;
    A.wife.rotY = face(w, f); A.fisherman.rotY = face(f, w);
    A.focus = [(w[0] + f[0]) / 2, Math.max(w[1], f[1]) + 1.25, (w[2] + f[2]) / 2];
  }
  if (set === 'shore' || set === 'sea') { A.fisherman.rotY = face(A.fisherman.pos, A.fish.pos); A.fish.rotY = faceX(A.fish.pos, A.fisherman.pos); A.wife.rotY = face(A.wife.pos, A.fisherman.pos); }
  if (!A.focus) A.focus = [0, 1.2, 0];
  const calm = set === 'sea' ? [0, 0, 8, 0.15] : set === 'shore' ? [A.fish.pos[0], A.fish.pos[2], 4, 0.25] : [0, -500, 1, 1];
  buildSea(ctx, sl, calm, set === 'sea' ? 9999 : -6, top, hor);

  // ---- ánh sáng ----
  const F = new THREE.Vector3(...A.focus);
  const key = new THREE.DirectionalLight(col(T.sun), T.key * (1 - 0.75 * Mx) * (set === 'hut' && ctx.night ? 1.25 : 1));
  key.position.copy(F).addScaledVector(dir, 60); key.target.position.copy(F);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048);
  const ext = set === 'palace' ? 24 : set === 'mansion' ? 20 : 14, sc = key.shadow.camera;
  sc.left = -ext; sc.right = ext; sc.top = ext; sc.bottom = -ext; sc.near = 1; sc.far = 140;
  key.shadow.bias = -0.0004; key.shadow.normalBias = 0.03;
  root.add(key, key.target);
  const hemiBase = T.hemi * (1 - 0.3 * Mx) + (set === 'palace' ? (time === 'night' ? 0.35 : 0.25) : 0) + ctx.hutBoost;
  const hemi = new THREE.HemisphereLight(top.clone().lerp(hor, 0.5), col('#7a6a52'), hemiBase); root.add(hemi);
  const rimI = (time === 'night' ? 0.9 : 0.7) * (1 - 0.3 * Mx) + (mood >= 4 ? 0.6 : 0) + (set === 'hut' && ctx.night ? 0.4 : 0);
  const rim = new THREE.DirectionalLight(col(time === 'night' || mood >= 4 ? '#7f9ad8' : '#a9c4ff'), rimI);
  rim.position.copy(F).add(new THREE.Vector3(-dir.x * 40, 25, -dir.z * 40)); rim.target = key.target; root.add(rim);

  // ---- thời tiết: mưa xiên + chớp định kỳ ----
  if (mood >= 5) {
    const N = 1600, pos = new Float32Array(N * 6), seeds = [], r = rand(77), wind = 1.3;
    for (let i = 0; i < N; i++) seeds.push([r() * 50 - 25, r() * 22, r() * 50 - 25, 0.8 + r() * 0.4]);
    const rg = new THREE.BufferGeometry(); rg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const rain = new THREE.LineSegments(rg, new THREE.LineBasicMaterial({ color: '#aab6bf', transparent: true, opacity: 0.35 })); rain.frustumCulled = false; root.add(rain);
    const dl = 0.9 / Math.hypot(wind * 0.45, 1);
    ctx.upd.push(t => {
      for (let i = 0; i < N; i++) {
        const s = seeds[i], y = (((s[1] - t * 16 * s[3]) % 22) + 22) % 22, x = ((((s[0] + wind * 0.45 * (22 - y)) + 25) % 50) + 50) % 50 - 25;
        const o = i * 6; pos[o] = F.x + x; pos[o + 1] = F.y + y - 6; pos[o + 2] = F.z + s[2];
        pos[o + 3] = pos[o] + wind * 0.45 * dl; pos[o + 4] = pos[o + 1] - dl; pos[o + 5] = pos[o + 2];
      }
      rg.attributes.position.needsUpdate = true;
    });
    const bg = new THREE.BufferGeometry(); bg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(16 * 3), 3));
    const bolt = new THREE.Line(bg, new THREE.LineBasicMaterial({ color: '#eef4ff', fog: false })); bolt.frustumCulled = false; bolt.visible = false; root.add(bolt);
    const fL = new THREE.DirectionalLight('#dfe8ff', 0); fL.position.copy(F).add(new THREE.Vector3(-25, 45, -35)); fL.target = key.target; root.add(fL);
    const PER = 2.2; let lastK = -1;
    ctx.upd.push(t => {
      const k = Math.floor(t / PER), ph = t - k * PER;
      let fl = 0.04;
      if (ph < 0.09) fl = 1; else if (ph > 0.15 && ph < 0.24) fl = 0.7; else if (ph < 0.6) fl = Math.max(0.04, 0.35 * (1 - (ph - 0.24) / 0.36));
      if (k !== lastK) {
        lastK = k; const p = bg.attributes.position, bx = (h3(k, 1, 9) - 0.5) * 240, bz = -150 - h3(k, 2, 8) * 60;
        let x = bx; for (let i = 0; i < 16; i++) { x += (h3(k, i, 5) - 0.5) * 12; p.setXYZ(i, x, 95 - i * 6.5, bz); } p.needsUpdate = true;
      }
      skyU.flash.value = fl * 0.9; hemi.intensity = hemiBase + fl * 2.5; fL.intensity = fl * 4.5; bolt.visible = fl > 0.5;
      if (ctx.seaU) ctx.seaU.uFlash.value = fl * 0.7;
    });
  }

  // ---- môi trường phản xạ (PMREM từ bầu trời) ----
  try {
    const pm = new THREE.PMREMGenerator(window.R), es = new THREE.Scene();
    es.add(new THREE.Mesh(skyGeo, skyMat));
    scene.environment = pm.fromScene(es, 0, 0.1, 1000).texture; pm.dispose();
    scene.environmentIntensity = T.env * (1 - 0.4 * Mx) + (set === 'hut' && ctx.night ? 0.25 : 0);
  } catch (e) { /* không có renderer: bỏ qua phản xạ */ }
  if (window.R) window.R.toneMappingExposure = clamp(T.exp + 0.05 * Mx + (set === 'palace' ? 0.05 : 0) + (set === 'hut' && ctx.night ? 0.06 : 0), 0.85, 1.1);

  return { anchors: A, update(t) { for (const f of ctx.upd) f(t); } };
}
