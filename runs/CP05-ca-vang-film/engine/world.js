// Ghép các module do Claude viết (people/sets/camera) thành một shot. Viết tay, giữ ổn định hợp đồng.
import * as THREE from 'three';
import { makePerson, makeFish } from './people.js';
import { buildSet } from './sets.js';
import { makeCamera } from './camera.js';

let S = null;
const V = (a) => new THREE.Vector3(a[0], a[1], a[2]);
const words = (s) => s.trim().split(/\s+/).length;

export async function setup(shot, film) {
  const scene = new THREE.Scene();
  const set = buildSet(scene, shot);
  const A = set.anchors || {};
  const cast = {};
  for (const who of ['fisherman', 'wife']) {
    if (!(shot.actors || []).includes(who) || !A[who]) continue;
    const p = makePerson(who, { state: who === 'wife' ? shot.wife_state : 'poor', seed: who === 'wife' ? 2 : 1 });
    p.root.position.copy(V(A[who].pos)); p.root.rotation.y = A[who].rotY || 0;
    scene.add(p.root); cast[who] = p;
  }
  let fish = null;
  if ((shot.actors || []).includes('fish') && A.fish && ['sea', 'shore'].includes(shot.set)) {
    fish = makeFish(); fish.root.position.copy(V(A.fish.pos)); fish.root.rotation.y = A.fish.rotY || 0; scene.add(fish.root);
    const fm = cast.fisherman;
    if (fm && ['kneel', 'pull_net', 'stand', 'bow'].includes((shot.pose || {}).fisherman)) {
      // cá trong tay / ngay trước ngực ông lão để cùng khung hình
      const y = fm.root.rotation.y, kneel = (shot.pose || {}).fisherman === 'kneel';
      fish.root.position.copy(fm.root.position).add(new THREE.Vector3(Math.sin(y) * 0.45, kneel ? 0.75 : 1.05, Math.cos(y) * 0.45));
      fish.root.rotation.y = y + Math.PI / 2;
    }
  }
  const extras = (A.extras || []).slice(0, 14).map((e, i) => {
    const p = makePerson(e.kind, { state: 'poor', seed: 10 + i });
    p.root.position.copy(V(e.pos)); p.root.rotation.y = e.rotY || 0; scene.add(p.root); return p;
  });
  let subj = shot.camera && shot.camera.subject;
  if (!cast[subj] && subj !== 'fish') subj = cast.wife ? 'wife' : cast.fisherman ? 'fisherman' : subj;   // 'set' → khung như S07
  for (const p of Object.values(cast)) { p.pose((shot.pose || {})[Object.keys(cast).find((k) => cast[k] === p)] || 'stand', 0); }
  scene.updateMatrixWorld(true);
  const subject = cast[subj] ? cast[subj].headWorld() : fish && subj === 'fish' ? fish.root.getWorldPosition(new THREE.Vector3()) : null;
  let subjYaw = cast[subj] ? cast[subj].root.rotation.y : cast.fisherman ? cast.fisherman.root.rotation.y : 0;
  let subjPt = subject;
  const heads = Object.values(cast).map((p) => p.headWorld());
  if (!subject && heads.length) {   // subject 'set': nhìn vào trung điểm các nhân vật, hướng trung bình
    subjPt = heads.reduce((a, b) => a.add(b), new THREE.Vector3()).multiplyScalar(1 / heads.length);
    const ys = Object.values(cast).map((p) => p.root.rotation.y);
    subjYaw = Math.atan2(ys.reduce((a, y) => a + Math.sin(y), 0), ys.reduce((a, y) => a + Math.cos(y), 0));
  }
  const others = Object.entries(cast).filter(([k]) => k !== subj).map(([, p]) => p.headWorld());
  const cam = makeCamera(shot, { focus: V(A.focus || [0, 1.2, 0]), subject: subjPt || V(A.focus || [0, 1.2, 0]),
                                 subjectYaw: subjYaw, over: others[0] || null });
  const lines = (shot.lines || []).map((l) => ({ ...l, end: l.at + words(l.text) * 0.32 }));
  S = { scene, set, cast, fish, extras, cam, shot, lines, walk0: Object.fromEntries(Object.entries(cast).map(([k, p]) => [k, p.root.position.clone()])) };
}

export function renderFrame(t) {
  const { scene, set, cast, fish, extras, cam, shot, lines } = S;
  set.update && set.update(t);
  for (const [who, p] of Object.entries(cast)) {
    const pose = (shot.pose || {})[who] || 'stand';
    p.pose(pose, t);
    if (pose === 'walk') {   // đi chậm theo hướng nhìn, giới hạn 3 m để không ra khỏi khung
      const d = new THREE.Vector3(Math.sin(p.root.rotation.y), 0, Math.cos(p.root.rotation.y)).multiplyScalar(Math.min(3, 0.35 * t));
      p.root.position.copy(S.walk0[who]).add(d);
    }
    const speaking = lines.some((l) => l.speaker === who && t >= l.at && t < l.end);
    p.talk(speaking ? 0.25 + 0.75 * Math.abs(Math.sin(t * 17.0)) * (0.6 + 0.4 * Math.sin(t * 5.3)) : 0);
  }
  extras.forEach((p, i) => p.pose(p.root.userData.kneel ? 'kneel' : 'stand', t + i * 0.37));
  if (fish) {
    fish.update(t);
    fish.glow(0.55 + 0.45 * (lines.some((l) => l.speaker === 'fish' && t >= l.at && t < l.end) ? 1 : 0.3));
  }
  cam.update(t);
  window.R.render(scene, cam.camera);
}
