/* Consumer view: interactive 3D model of the roof, the panels and the sun (three.js).
   Coordinates are metres: x = east, y = up, z = south. Rows and panels come straight from the design. */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

window.__az3dStarted = true;
const D = window.AZ_DESIGN || window.AZ_SAMPLE;
const DEG = Math.PI / 180;

const host = document.getElementById('cv3d');
const canvas = document.getElementById('cvCanvas');
const hud = document.getElementById('cvHud');
const daySel = document.getElementById('cvDay');
const hourIn = document.getElementById('cvHour');
const hourOut = document.getElementById('cvHourOut');
const playBtn = document.getElementById('cvPlay');
const resetBtn = document.getElementById('cvReset');

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
} catch (e) {
  document.getElementById('cvFail').style.display = 'flex';
  hud.style.display = 'none';
  throw e;
}
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

// ---------- Geometry from the design ----------
const roof = D.site.roof, L = D.layout, P = D.panel;
const EW = roof.width_ew_m, NS = roof.length_ns_m, SB = roof.setback_m;
const storeys = Math.max(1, Math.round(D.inputs.storeys || 2));
const HB = storeys * 3.5;                                   // building height (m)
const tilt = L.tilt * DEG;
const foot = P.length_m * Math.cos(tilt);                   // floor depth of one tilted row
const RACK = 0.35;                                          // panel front edge above the roof
const span = Math.max(EW, NS);
// Real outline from the map (roof polygon, panels and neighbouring buildings in metres: x east, y north)
const polyXY = D.site.roof_polygon_xy || null;
const panelsXY = D.layout.panels_xy || null;
const context = D.site.context_xy || [];
const origin = D.site.origin || null;
const toZ = (yNorth) => -yNorth;                            // three.js z points south

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(40, 16 / 9, 0.5, span * 40);

// Ground and building
const ground = new THREE.Mesh(new THREE.PlaneGeometry(span * 12, span * 12),
  new THREE.MeshStandardMaterial({ color: 0x3d4a3a, roughness: 1 }));
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

const wallMat = new THREE.MeshStandardMaterial({ color: 0xb9b2a6, roughness: 0.9 });

// Extrude a footprint polygon [[x east, y north], ...] straight up to height h.
function extrude(xy, h, material) {
  const shape = new THREE.Shape(xy.map(([x, y]) => new THREE.Vector2(x, y)));
  const geo = new THREE.ExtrudeGeometry(shape, { depth: h, bevelEnabled: false });
  geo.rotateX(-Math.PI / 2);                                // shape y (north) -> -z, extrusion -> up
  const m = new THREE.Mesh(geo, material);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
}

if (polyXY) {
  scene.add(extrude(polyXY, HB, wallMat));
  // Roof edge outline
  const edge = polyXY.concat([polyXY[0]]).map(([x, y]) => new THREE.Vector3(x, HB + 0.05, toZ(y)));
  scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(edge), new THREE.LineBasicMaterial({ color: 0xf5a524 })));
  // Neighbouring buildings: they can shade the roof, so they are part of the model
  const ctxMat = new THREE.MeshStandardMaterial({ color: 0x8c939c, roughness: 0.95 });
  context.forEach((b) => { if (b.polygon_xy.length >= 3) scene.add(extrude(b.polygon_xy, Math.max(3, b.height_m), ctxMat)); });
} else {
  const building = new THREE.Mesh(new THREE.BoxGeometry(EW, HB, NS), wallMat);
  building.position.y = HB / 2;
  building.castShadow = true;
  building.receiveShadow = true;
  scene.add(building);

  // Low parapet around the roof edge
  const parapetMat = new THREE.MeshStandardMaterial({ color: 0xa39c90, roughness: 0.9 });
  [[EW, 0.15, 0, -NS / 2], [EW, 0.15, 0, NS / 2], [0.15, NS, -EW / 2, 0], [0.15, NS, EW / 2, 0]].forEach(([w, d, x, z]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, 0.45, d), parapetMat);
    m.position.set(x, HB + 0.225, z);
    m.castShadow = true;
    scene.add(m);
  });

  // Setback outline (fire-access strip)
  const sbPts = [[-EW / 2 + SB, -NS / 2 + SB], [EW / 2 - SB, -NS / 2 + SB], [EW / 2 - SB, NS / 2 - SB], [-EW / 2 + SB, NS / 2 - SB], [-EW / 2 + SB, -NS / 2 + SB]]
    .map(([x, z]) => new THREE.Vector3(x, HB + 0.02, z));
  const sbLine = new THREE.Line(new THREE.BufferGeometry().setFromPoints(sbPts),
    new THREE.LineDashedMaterial({ color: 0xf5a524, dashSize: 0.6, gapSize: 0.4 }));
  sbLine.computeLineDistances();
  scene.add(sbLine);
}

// Panels: one instanced mesh (fast even for thousands of panels). Each panel is tilted towards the south.
const panelGeo = new THREE.BoxGeometry(P.width_m, 0.04, P.length_m);
// Cell pattern drawn once on a small canvas: 6 × 12 cells and a silver aluminium frame, like a 72-cell module.
function cellTexture() {
  const c = document.createElement('canvas');
  c.width = 96; c.height = 192;
  const g = c.getContext('2d');
  g.fillStyle = '#10295a'; g.fillRect(0, 0, 96, 192);
  g.strokeStyle = '#3f63a3'; g.lineWidth = 1.2;
  for (let i = 1; i < 6; i++) { g.beginPath(); g.moveTo(i * 16, 0); g.lineTo(i * 16, 192); g.stroke(); }
  for (let j = 1; j < 12; j++) { g.beginPath(); g.moveTo(0, j * 16); g.lineTo(96, j * 16); g.stroke(); }
  g.strokeStyle = '#c9d3e0'; g.lineWidth = 4; g.strokeRect(2, 2, 92, 188);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}
const panelMat = new THREE.MeshStandardMaterial({ map: cellTexture(), metalness: 0.25, roughness: 0.35 });
const count = L.panels_used;
const panels = new THREE.InstancedMesh(panelGeo, panelMat, count);
panels.castShadow = true;
panels.receiveShadow = true;
const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), s1 = new THREE.Vector3(1, 1, 1);
q.setFromEuler(new THREE.Euler(tilt, 0, 0));                // raises the north edge, so the panel faces south
let k = 0;
const panelY = HB + RACK + (P.length_m / 2) * Math.sin(tilt);
if (panelsXY) {
  panelsXY.slice(0, count).forEach(([x, y]) => {
    m4.compose(new THREE.Vector3(x, panelY, toZ(y)), q, s1);
    panels.setMatrixAt(k++, m4);
  });
}
for (let r = 0; r < L.rows && k < count && !panelsXY; r++) {
  for (let c = 0; c < L.per_row && k < count; c++, k++) {
    const x = -EW / 2 + SB + c * (P.width_m + 0.02) + P.width_m / 2;
    const z = -NS / 2 + SB + r * L.pitch_m + foot / 2;
    const y = HB + RACK + (P.length_m / 2) * Math.sin(tilt);
    m4.compose(new THREE.Vector3(x, y, z), q, s1);
    panels.setMatrixAt(k, m4);
  }
}
scene.add(panels);

// Inverter cabinet on the north edge
const inv = new THREE.Mesh(new THREE.BoxGeometry(1.0, 1.2, 0.5), new THREE.MeshStandardMaterial({ color: 0xe6ecf3, roughness: 0.5 }));
if (polyXY) {
  const north = polyXY.reduce((a, b) => (b[1] > a[1] ? b : a));
  inv.position.set(north[0] * 0.85, HB + 0.6, toZ(north[1] * 0.85));
} else {
  inv.position.set(0, HB + 0.6, -NS / 2 + 0.4);
}
inv.castShadow = true;
scene.add(inv);

// North arrow on the roof
const arrow = new THREE.ArrowHelper(new THREE.Vector3(0, 0, -1), new THREE.Vector3(EW / 2 + 2, HB + 0.1, NS / 2 - 1), Math.min(6, NS / 3), 0xf5a524, 1.2, 0.8);
scene.add(arrow);

// ---------- Satellite ground (Esri World Imagery) under the real site ----------
function tileXY(lat, lon, z) {
  const n = 2 ** z;
  return [(lon + 180) / 360 * n, (1 - Math.log(Math.tan(lat * DEG) + 1 / Math.cos(lat * DEG)) / Math.PI) / 2 * n];
}
function pxToLatLon(px, py, z) {
  const n = 256 * 2 ** z;
  return [Math.atan(Math.sinh(Math.PI * (1 - 2 * py / n))) / DEG, px / n * 360 - 180];
}
function toXY(lat, lon) {                                   // same flat projection as the engine (layout.py)
  return [(lon - origin[1]) * 111320 * Math.cos(origin[0] * DEG), (lat - origin[0]) * 110540];
}
let satellite = false;
if (origin) {
  const z = 19, grid = 5;
  const [tx, ty] = tileXY(origin[0], origin[1], z);
  const x0 = Math.floor(tx) - 2, y0 = Math.floor(ty) - 2;
  const cv = document.createElement('canvas');
  cv.width = cv.height = 256 * grid;
  const g = cv.getContext('2d');
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  const [la1, lo1] = pxToLatLon(x0 * 256, y0 * 256, z);
  const [la2, lo2] = pxToLatLon((x0 + grid) * 256, (y0 + grid) * 256, z);
  const [ax, ay] = toXY(la1, lo1), [bx, by] = toXY(la2, lo2);
  const sat = new THREE.Mesh(new THREE.PlaneGeometry(bx - ax, ay - by), new THREE.MeshStandardMaterial({ map: tex, roughness: 1 }));
  sat.rotation.x = -Math.PI / 2;
  sat.position.set((ax + bx) / 2, 0.02, toZ((ay + by) / 2));
  sat.receiveShadow = true;
  scene.add(sat);
  satellite = true;
  for (let i = 0; i < grid; i++) {
    for (let j = 0; j < grid; j++) {
      const img = new Image();
      img.crossOrigin = 'anonymous';
      img.onload = () => { g.drawImage(img, i * 256, j * 256); tex.needsUpdate = true; };
      img.src = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/' + z + '/' + (y0 + j) + '/' + (x0 + i);
    }
  }
}

// ---------- Sun ----------
const hemi = new THREE.HemisphereLight(0xcfe3ff, 0x3d4a3a, 0.6);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xfff1d6, 2.6);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
const sc = sun.shadow.camera;
sc.left = -span; sc.right = span; sc.top = span; sc.bottom = -span; sc.near = 1; sc.far = span * 8;
sun.shadow.bias = -0.0004;
sun.target.position.set(0, HB, 0);
scene.add(sun, sun.target);
const sunBall = new THREE.Mesh(new THREE.SphereGeometry(span * 0.025, 24, 16), new THREE.MeshBasicMaterial({ color: 0xffd36b }));
scene.add(sunBall);
let pathLine = null;

// Same astronomy as the Site tab: declination + hour angle (solar time). Returns elevation and azimuth (deg from north).
function sunAngles(dayOfYear, hour) {
  const phi = D.site.lat * DEG;
  const dec = 23.44 * DEG * Math.sin(DEG * (360 / 365) * (284 + dayOfYear));
  const H = 15 * (hour - 12) * DEG;
  const sinEl = Math.sin(phi) * Math.sin(dec) + Math.cos(phi) * Math.cos(dec) * Math.cos(H);
  const el = Math.asin(sinEl);
  let cosAz = (Math.sin(dec) - sinEl * Math.sin(phi)) / (Math.cos(el) * Math.cos(phi));
  cosAz = Math.max(-1, Math.min(1, cosAz));
  let az = Math.acos(cosAz) / DEG;
  if (H > 0) az = 360 - az;
  return { el: el / DEG, az };
}

function sunVector(el, az) {
  const e = el * DEG, a = az * DEG;
  return new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e));
}

const COMPASS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
const skyDay = new THREE.Color(0x8fc1ea), skyLow = new THREE.Color(0xf0b07a), skyNight = new THREE.Color(0x0b1626);

function drawPath(day) {
  if (pathLine) scene.remove(pathLine);
  const pts = [];
  for (let h = 4; h <= 20; h += 0.25) {
    const a = sunAngles(day, h);
    if (a.el > 0) pts.push(sunVector(a.el, a.az).multiplyScalar(span * 2.2).add(new THREE.Vector3(0, HB, 0)));
  }
  pathLine = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0xf5a524, transparent: true, opacity: 0.5 }));
  scene.add(pathLine);
}

function setSun() {
  const day = +daySel.value, hour = +hourIn.value;
  const a = sunAngles(day, hour);
  const up = a.el > 0;
  const v = sunVector(Math.max(a.el, 0.5), a.az);
  sun.position.copy(v.clone().multiplyScalar(span * 3)).add(sun.target.position);
  sunBall.position.copy(v.clone().multiplyScalar(span * 2.2)).add(new THREE.Vector3(0, HB, 0));
  sun.intensity = up ? 0.6 + 2.4 * Math.min(1, a.el / 35) : 0;
  sunBall.visible = up;
  const t = Math.min(1, Math.max(0, a.el / 25));
  const sky = up ? skyLow.clone().lerp(skyDay, t) : skyNight;
  scene.background = sky;
  hemi.intensity = up ? 0.35 + 0.4 * t : 0.15;
  const hh = Math.floor(hour), mm = Math.round((hour - hh) * 60);
  hourOut.textContent = String(hh).padStart(2, '0') + ':' + String(mm).padStart(2, '0');
  hud.innerHTML = up
    ? 'Sun ' + a.el.toFixed(0) + '° high · from the ' + COMPASS[Math.round(a.az / 45) % 8] + '<br>' +
      L.panels_used + ' panels · ' + L.tilt + '° tilt · rows ' + L.pitch_m.toFixed(2) + ' m apart' +
      (satellite ? '<br>Imagery © Esri' + (context.length ? ' · buildings © OpenStreetMap' : '') : '')
    : 'Sun below the horizon';
}

// ---------- Camera, controls, loop ----------
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI / 2 - 0.05;
controls.minDistance = span * 0.3;
controls.maxDistance = span * 6;
// Don't hijack page scrolling: wheel/pinch zoom only after the user clicks or touches the model.
controls.enableZoom = false;
canvas.addEventListener('pointerdown', () => { controls.enableZoom = true; });
host.addEventListener('pointerleave', () => { controls.enableZoom = false; });

function resetView() {
  camera.position.set(span * 0.9, HB + span * 0.75, span * 1.15);   // from the south-east, above
  controls.target.set(0, HB, 0);
  controls.update();
}

function resize() {
  const w = host.clientWidth, h = host.clientHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}

let playing = false, last = performance.now();
playBtn.addEventListener('click', () => {
  playing = !playing;
  playBtn.textContent = playing ? 'Pause' : 'Play day';
  last = performance.now();
});
resetBtn.addEventListener('click', resetView);
hourIn.addEventListener('input', setSun);
daySel.addEventListener('change', () => { drawPath(+daySel.value); setSun(); });
new ResizeObserver(resize).observe(host);

function loop(now) {
  const dt = Math.min(0.1, (now - last) / 1000);
  last = now;
  if (playing) {
    let h = +hourIn.value + dt * 1.5;                        // 1.5 hours of sun per second
    if (h > 18) h = 6;
    hourIn.value = h.toFixed(2);
    setSun();
  }
  controls.update();
  renderer.render(scene, camera);
  requestAnimationFrame(loop);
}

resize();
resetView();
drawPath(+daySel.value);
setSun();
requestAnimationFrame(loop);
