// 3D-Globus: Jedes 1°-Krustenstück wird im Vertex-Shader mit der Rotation seiner Platte bewegt.
// Die Heatmap liegt in heutigen Koordinaten (Texturen) und wandert mit der Kruste mit.
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { greenhouse } from "./content.js";

const VERT = /* glsl */ `
in float aPlate;
in float aAge;
in float aOcean;
uniform sampler2D uRot;
uniform float uT;
out vec2 vUv;
out vec3 vN;
out vec3 vViewN;
out float vOcean;
vec3 qrot(vec4 q, vec3 v) {
  vec3 u = q.yzw;
  vec3 t = 2.0 * cross(u, v);
  return v + q.x * t + cross(u, t);
}
void main() {
  if (uT > aAge) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
  vec4 q = texelFetch(uRot, ivec2(int(aPlate + 0.5), 0), 0);
  vec3 p = normalize(qrot(q, position));
  vUv = uv;
  vN = p;
  vViewN = normalize(normalMatrix * p);
  vOcean = aOcean;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
}`;

const FRAG = /* glsl */ `
precision highp float;
in vec2 vUv;
in vec3 vN;
in vec3 vViewN;
in float vOcean;
uniform sampler2D uEarth, uLand, uCont, uRelief, uDeep, uRegion, uPat, uCoef, uCmap;
uniform float uPresentMix, uGreen, uOpacity, uLo, uHi, uLogLo, uLogHi, uHeatOn, uHasRecent, uDim;
out vec4 fragColor;

vec4 cubic(float v) {
  vec4 n = vec4(1.0, 2.0, 3.0, 4.0) - v;
  vec4 s = n * n * n;
  float x = s.x;
  float y = s.y - 4.0 * s.x;
  float z = s.z - 4.0 * s.y + 6.0 * s.x;
  float w = 6.0 - x - y - z;
  return vec4(x, y, z, w) * (1.0 / 6.0);
}
float bicubic(sampler2D tex, vec2 uv) {
  vec2 res = vec2(textureSize(tex, 0));
  vec2 st = uv * res - 0.5;
  vec2 fxy = fract(st);
  st -= fxy;
  vec4 xc = cubic(fxy.x), yc = cubic(fxy.y);
  vec4 c = st.xxyy + vec2(-0.5, 1.5).xyxy;
  vec4 s = vec4(xc.xz + xc.yw, yc.xz + yc.yw);
  vec4 off = (c + vec4(xc.yw, yc.yw) / s) / res.xxyy;
  float s0 = texture(tex, off.xz).r, s1 = texture(tex, off.yz).r, s2 = texture(tex, off.xw).r, s3 = texture(tex, off.yw).r;
  float sx = s.x / (s.x + s.y), sy = s.z / (s.z + s.w);
  return mix(mix(s3, s2, sx), mix(s1, s0, sx), sy);
}
float decodePat(float b) {
  float B = floor(b * 255.0 + 0.5);
  return B < 0.5 ? 0.0 : pow(10.0, uLogLo + (B - 1.0) / 254.0 * (uLogHi - uLogLo));
}

void main() {
  vec3 N = normalize(vN);
  float a = abs(asin(clamp(N.y, -1.0, 1.0))) * 57.29578;
  vec3 present = texture(uEarth, vUv).rgb;

  float cont = texture(uCont, vUv).r;
  float landm = texture(uLand, vUv).r;
  float relief = texture(uRelief, vUv).r;
  vec3 ocean = mix(vec3(0.045, 0.13, 0.24), vec3(0.08, 0.24, 0.36), smoothstep(0.15, 0.6, cont));
  vec3 trop = vec3(0.25, 0.37, 0.19);
  vec3 arid = vec3(0.60, 0.50, 0.33);
  vec3 temp = vec3(0.34, 0.40, 0.25);
  vec3 polar = vec3(0.84, 0.86, 0.88);
  vec3 lc = mix(temp, trop, smoothstep(32.0, 12.0, a));
  lc = mix(lc, arid, 0.7 * exp(-pow((a - 25.0) / 9.0, 2.0)));
  float iceLine = mix(62.0, 86.0, uGreen);
  lc = mix(lc, polar, smoothstep(iceLine - 4.0, iceLine + 6.0, a));
  lc *= 0.9 + 0.2 * relief;
  vec3 paleo = mix(ocean, lc, smoothstep(0.4, 0.6, cont));
  float fw = fwidth(landm) + 1e-4;
  float coast = 1.0 - smoothstep(0.0, 1.6 * fw, abs(landm - 0.5));
  paleo = mix(paleo, vec3(0.92, 0.89, 0.82), coast * 0.28);
  vec3 base = mix(paleo, present, uPresentMix);
  base *= uDim;

  float dl = bicubic(uDeep, vUv);
  float dn = texture(uDeep, vUv).r;
  if (dn < -90.0 || dl < -60.0) dl = dn;
  float val = dl > -90.0 ? pow(10.0, dl) : 0.0;
  if (uHasRecent > 0.5) {
    float r = floor(texture(uRegion, vUv).r * 255.0 + 0.5);
    vec4 cf = texelFetch(uCoef, ivec2(int(r), 0), 0);
    vec4 pp = texture(uPat, vUv);
    val += cf.x * decodePat(pp.x) + cf.y * decodePat(pp.y) + cf.z * decodePat(pp.z) + cf.w * decodePat(pp.w);
  }
  vec3 col = base;
  if (uHeatOn > 0.5 && val > 0.0) {
    float t = (log(val) * 0.4342945 - uLo) / max(uHi - uLo, 1e-3);
    vec3 hc = texture(uCmap, vec2(clamp(t, 0.0, 1.0) * 0.996 + 0.002, 0.5)).rgb;
    float alpha = uOpacity * (t < 0.0 ? 0.32 * smoothstep(-0.8, 0.0, t) : mix(0.32, 1.0, smoothstep(0.0, 0.3, t)));
    col = mix(base, hc, alpha);
  }
  float light = 0.62 + 0.45 * max(dot(normalize(vViewN), normalize(vec3(-0.35, 0.45, 0.85))), 0.0);
  fragColor = vec4(col * light, 1.0);
}`;

const BG_FRAG = /* glsl */ `
precision highp float;
in vec3 vP;
out vec4 fragColor;
void main() {
  float s = mod(gl_FragCoord.x + gl_FragCoord.y, 10.0);
  vec3 c = s < 3.0 ? vec3(0.10, 0.15, 0.27) : vec3(0.04, 0.075, 0.16);
  fragColor = vec4(c, 1.0);
}`;
const BG_VERT = /* glsl */ `
out vec3 vP;
void main() { vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;

const ATM_VERT = /* glsl */ `
out vec3 vNormal;
out vec3 vView;
void main() {
  vNormal = normalize(normalMatrix * normal);
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  vView = normalize(-mv.xyz);
  gl_Position = projectionMatrix * mv;
}`;
const ATM_FRAG = /* glsl */ `
precision highp float;
in vec3 vNormal;
in vec3 vView;
out vec4 fragColor;
void main() {
  float i = pow(1.0 - abs(dot(vNormal, vView)), 3.0);
  fragColor = vec4(vec3(0.35, 0.55, 0.95) * i, i * 0.9);
}`;

export const CMAP_STOPS = [
  [0.0, "#24164a"], [0.18, "#4b1460"], [0.36, "#8c1d5c"], [0.54, "#c8323b"],
  [0.7, "#ec6a2a"], [0.84, "#f9b14b"], [0.94, "#ffe39a"], [1.0, "#fff8e8"],
];

function cmapData() {
  const d = new Uint8Array(256 * 4);
  const cols = CMAP_STOPS.map(([t, h]) => [t, new THREE.Color(h)]);
  for (let i = 0; i < 256; i++) {
    const t = i / 255;
    let j = 1;
    while (j < cols.length - 1 && cols[j][0] < t) j++;
    const [t0, c0] = cols[j - 1], [t1, c1] = cols[j];
    const f = Math.min(1, Math.max(0, (t - t0) / (t1 - t0)));
    const c = c0.clone().lerp(c1, f);
    d[i * 4] = Math.round(c.r * 255);
    d[i * 4 + 1] = Math.round(c.g * 255);
    d[i * 4 + 2] = Math.round(c.b * 255);
    d[i * 4 + 3] = 255;
  }
  return d;
}

// heutige Koordinaten -> Szene (y = Norden)
export function toVec(lat, lon) {
  const la = (lat * Math.PI) / 180, lo = (lon * Math.PI) / 180;
  return new THREE.Vector3(Math.cos(la) * Math.sin(lo), Math.sin(la), Math.cos(la) * Math.cos(lo));
}
export function toLatLon(v) {
  const lat = (Math.asin(Math.max(-1, Math.min(1, v.y))) * 180) / Math.PI;
  const lon = (Math.atan2(v.x, v.z) * 180) / Math.PI;
  return { lat, lon };
}

export class Globe {
  constructor(el, d) {
    this.el = el;
    this.d = d;
    this.n = d.n;
    this.T = 0;
    this.listeners = {};
    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setClearColor(0x0d1430, 1);
    el.appendChild(this.renderer.domElement);
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(38, 1, 0.01, 200);
    this.camera.position.copy(toVec(22, 18).multiplyScalar(window.innerWidth < 900 ? 5.6 : 4.5));
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.enablePan = false;
    this.controls.minDistance = 1.08;
    this.controls.maxDistance = 7;
    this.controls.zoomSpeed = 0.9;
    this.controls.autoRotate = !matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.controls.autoRotateSpeed = 0.35;
    this.controls.addEventListener("start", () => { this.controls.autoRotate = false; this.flight = null; });

    this._buildTextures();
    this._buildCrust();
    this._buildExtras();
    this._resize();
    window.addEventListener("resize", () => this._resize());
    this._bindPick();
    this.setTime(0);
    this.renderer.setAnimationLoop(() => this._frame());
  }

  on(ev, fn) { (this.listeners[ev] ||= []).push(fn); }
  emit(ev, x) { (this.listeners[ev] || []).forEach((f) => f(x)); }

  _tex(img, { linear = true, srgb = false } = {}) {
    const t = new THREE.Texture(img);
    t.flipY = false;
    t.wrapS = THREE.RepeatWrapping;
    t.wrapT = THREE.ClampToEdgeWrapping;
    t.magFilter = THREE.LinearFilter;
    t.minFilter = linear ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter;
    t.anisotropy = 4;
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.needsUpdate = true;
    return t;
  }

  _buildTextures() {
    const d = this.d;
    this.tEarth = this._tex(d.images.earth, { srgb: true });
    this.tLand = this._tex(d.images.land);
    this.tCont = this._tex(d.images.cont);
    this.tRelief = this._tex(d.images.relief);
    // Tiefenzeit-Feld (log10), 360×180, Halbfloat
    this.deepData = new Uint16Array(this.n).fill(THREE.DataUtils.toHalfFloat(-99));
    this.tDeep = new THREE.DataTexture(this.deepData, 360, 180, THREE.RedFormat, THREE.HalfFloatType);
    this.tDeep.magFilter = this.tDeep.minFilter = THREE.LinearFilter;
    this.tDeep.wrapS = THREE.RepeatWrapping;
    this.tDeep.needsUpdate = true;
    // Muster (0,25°) und Regionen
    this.tPat = new THREE.DataTexture(d.patternsRGBA, 1440, 720, THREE.RGBAFormat, THREE.UnsignedByteType);
    this.tPat.magFilter = this.tPat.minFilter = THREE.LinearFilter;
    this.tPat.wrapS = THREE.RepeatWrapping;
    this.tPat.needsUpdate = true;
    this.tRegion = new THREE.DataTexture(d.regionQ, 1440, 720, THREE.RedFormat, THREE.UnsignedByteType);
    this.tRegion.magFilter = this.tRegion.minFilter = THREE.NearestFilter;
    this.tRegion.needsUpdate = true;
    this.coefData = new Float32Array(14 * 4);
    this.tCoef = new THREE.DataTexture(this.coefData, 14, 1, THREE.RGBAFormat, THREE.FloatType);
    this.tCoef.magFilter = this.tCoef.minFilter = THREE.NearestFilter;
    this.tCoef.needsUpdate = true;
    this.rotData = new Float32Array(d.nPlates * 4);
    this.tRot = new THREE.DataTexture(this.rotData, d.nPlates, 1, THREE.RGBAFormat, THREE.FloatType);
    this.tRot.magFilter = this.tRot.minFilter = THREE.NearestFilter;
    this.tCmap = new THREE.DataTexture(cmapData(), 256, 1, THREE.RGBAFormat, THREE.UnsignedByteType);
    this.tCmap.magFilter = this.tCmap.minFilter = THREE.LinearFilter;
    this.tCmap.colorSpace = THREE.SRGBColorSpace;
    this.tCmap.needsUpdate = true;
  }

  _buildCrust() {
    const n = this.n, d = this.d;
    const pos = new Float32Array(n * 4 * 3), uv = new Float32Array(n * 4 * 2);
    const aPlate = new Float32Array(n * 4), aAge = new Float32Array(n * 4), aOcean = new Float32Array(n * 4);
    const idx = new Uint32Array(n * 6);
    for (let i = 0; i < n; i++) {
      const r = Math.floor(i / 360), c = i % 360;
      const corners = [[90 - r, -180 + c], [90 - r, -179 + c], [89 - r, -179 + c], [89 - r, -180 + c]];
      for (let j = 0; j < 4; j++) {
        const [la, lo] = corners[j];
        const v = toVec(la, lo);
        const o = i * 4 + j;
        pos[o * 3] = v.x; pos[o * 3 + 1] = v.y; pos[o * 3 + 2] = v.z;
        uv[o * 2] = (lo + 180) / 360;
        uv[o * 2 + 1] = (90 - la) / 180;
        aPlate[o] = d.plate[i];
        aAge[o] = d.age[i];
        aOcean[o] = d.oceanic[i];
      }
      const b = i * 4;
      idx.set([b, b + 3, b + 2, b, b + 2, b + 1], i * 6);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
    g.setAttribute("aPlate", new THREE.BufferAttribute(aPlate, 1));
    g.setAttribute("aAge", new THREE.BufferAttribute(aAge, 1));
    g.setAttribute("aOcean", new THREE.BufferAttribute(aOcean, 1));
    g.setIndex(new THREE.BufferAttribute(idx, 1));
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1.01);
    this.uniforms = {
      uRot: { value: this.tRot }, uT: { value: 0 },
      uEarth: { value: this.tEarth }, uLand: { value: this.tLand }, uCont: { value: this.tCont }, uRelief: { value: this.tRelief },
      uDeep: { value: this.tDeep }, uRegion: { value: this.tRegion }, uPat: { value: this.tPat }, uCoef: { value: this.tCoef },
      uCmap: { value: this.tCmap },
      uPresentMix: { value: 1 }, uGreen: { value: 0 }, uOpacity: { value: 0.8 }, uLo: { value: 0 }, uHi: { value: 1 },
      uLogLo: { value: d.patternMeta.logLo }, uLogHi: { value: d.patternMeta.logHi }, uHeatOn: { value: 1 },
      uHasRecent: { value: 0 }, uDim: { value: 1 },
    };
    const m = new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: FRAG, uniforms: this.uniforms });
    this.crust = new THREE.Mesh(g, m);
    this.scene.add(this.crust);
  }

  _buildExtras() {
    const bg = new THREE.Mesh(new THREE.SphereGeometry(0.994, 96, 64),
      new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: BG_VERT, fragmentShader: BG_FRAG }));
    this.scene.add(bg);
    const atm = new THREE.Mesh(new THREE.SphereGeometry(1.075, 96, 64), new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3, vertexShader: ATM_VERT, fragmentShader: ATM_FRAG,
      side: THREE.BackSide, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false,
    }));
    this.scene.add(atm);
    // Sterne (prozedural)
    const N = 3500, sp = new Float32Array(N * 3), sc = new Float32Array(N * 3);
    let seed = 7;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < N; i++) {
      const u = rnd() * 2 - 1, th = rnd() * Math.PI * 2, r = 80;
      const s = Math.sqrt(1 - u * u);
      sp.set([r * s * Math.cos(th), r * u, r * s * Math.sin(th)], i * 3);
      const b = 0.35 + rnd() * 0.65, warm = rnd();
      sc.set([b, b * (0.92 + 0.08 * warm), b * (0.85 + 0.15 * (1 - warm))], i * 3);
    }
    const sg = new THREE.BufferGeometry();
    sg.setAttribute("position", new THREE.BufferAttribute(sp, 3));
    sg.setAttribute("color", new THREE.BufferAttribute(sc, 3));
    this.scene.add(new THREE.Points(sg, new THREE.PointsMaterial({ size: 1.3, sizeAttenuation: false, vertexColors: true, transparent: true, opacity: 0.8 })));
  }

  _resize() {
    const w = this.el.clientWidth || window.innerWidth, h = this.el.clientHeight || window.innerHeight;
    this.renderer.setSize(w, h);
    this.camera.aspect = w / h;
    // auf schmalen Bildschirmen etwas weiter weg
    this.camera.updateProjectionMatrix();
  }

  // ------------------------------------------------------------ Zeit & Rotation
  plateQuat(p, T) {
    const d = this.d, RS = d.rotSteps;
    let kf = Math.min(T, 1000) / 5;
    const k0 = Math.min(Math.floor(kf), RS - 1), k1 = Math.min(k0 + 1, RS - 1);
    const f = kf - k0;
    const o0 = (p * RS + k0) * 4, o1 = (p * RS + k1) * 4;
    let w = d.rot[o0] * (1 - f) + d.rot[o1] * f;
    let x = d.rot[o0 + 1] * (1 - f) + d.rot[o1 + 1] * f;
    let y = d.rot[o0 + 2] * (1 - f) + d.rot[o1 + 2] * f;
    let z = d.rot[o0 + 3] * (1 - f) + d.rot[o1 + 3] * f;
    const nr = Math.hypot(w, x, y, z) || 1;
    // Geo (x,y,z) -> Szene (y,z,x)
    return [w / nr, y / nr, z / nr, x / nr];
  }

  setTime(T) {
    this.T = T;
    const P = this.d.nPlates;
    for (let p = 0; p < P; p++) this.rotData.set(this.plateQuat(p, T), p * 4);
    this.tRot.needsUpdate = true;
    this.uniforms.uT.value = T;
    const pm = T < 0.05 ? 1 : T > 2 ? 0 : 1 - (Math.log10(T) - Math.log10(0.05)) / (Math.log10(2) - Math.log10(0.05));
    this.uniforms.uPresentMix.value = pm;
    this.uniforms.uGreen.value = greenhouse(T);
    this.uniforms.uDim.value = T > 1000 ? 0.55 : 1;
    this._posCache = null;
  }

  setDeep(deepLog) {
    for (let i = 0; i < this.n; i++) this.deepData[i] = THREE.DataUtils.toHalfFloat(Math.max(-99, deepLog[i]));
    this.tDeep.needsUpdate = true;
  }
  setCoef(coef) {
    this.coefData.set(coef);
    this.tCoef.needsUpdate = true;
    this.uniforms.uHasRecent.value = coef.some((x) => x > 0) ? 1 : 0;
  }
  setRange(lo, hi) { this.uniforms.uLo.value = lo; this.uniforms.uHi.value = hi; }
  setOpacity(o) { this.uniforms.uOpacity.value = o; }
  setHeat(on) { this.uniforms.uHeatOn.value = on ? 1 : 0; }

  // ------------------------------------------------------------ Positionen & Picking
  rotateByPlate(v, p, T, inverse = false) {
    const [w, x, y, z] = this.plateQuat(p, T);
    const q = new THREE.Quaternion(x, y, z, w);
    if (inverse) q.invert();
    return v.clone().applyQuaternion(q);
  }
  tracerAt(lat, lon) {
    const r = Math.min(179, Math.max(0, Math.floor(90 - lat)));
    const c = ((Math.floor(lon + 180) % 360) + 360) % 360;
    return r * 360 + c;
  }
  positionOf(lat, lon, T = this.T) {
    const i = this.tracerAt(lat, lon);
    return this.rotateByPlate(toVec(lat, lon), this.d.plate[i], T);
  }
  _positions() {
    if (this._posCache) return this._posCache;
    const n = this.n, out = new Float32Array(n * 3), P = this.d.nPlates;
    const qs = new Array(P);
    for (let p = 0; p < P; p++) qs[p] = this.plateQuat(p, this.T);
    const v = new THREE.Vector3(), q = new THREE.Quaternion();
    for (let i = 0; i < n; i++) {
      const r = Math.floor(i / 360), c = i % 360;
      const la = ((89.5 - r) * Math.PI) / 180, lo = ((-179.5 + c) * Math.PI) / 180;
      v.set(Math.cos(la) * Math.sin(lo), Math.sin(la), Math.cos(la) * Math.cos(lo));
      const [w, x, y, z] = qs[this.d.plate[i]];
      q.set(x, y, z, w);
      v.applyQuaternion(q);
      out[i * 3] = v.x; out[i * 3 + 1] = v.y; out[i * 3 + 2] = v.z;
    }
    this._posCache = out;
    return out;
  }
  pickAt(clientX, clientY) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    const ndc = new THREE.Vector2(((clientX - rect.left) / rect.width) * 2 - 1, -((clientY - rect.top) / rect.height) * 2 + 1);
    const ray = new THREE.Raycaster();
    ray.setFromCamera(ndc, this.camera);
    const o = ray.ray.origin, dir = ray.ray.direction;
    const b = o.dot(dir), c = o.lengthSq() - 1, disc = b * b - c;
    if (disc < 0) return null;
    const t = -b - Math.sqrt(disc);
    const p = o.clone().addScaledVector(dir, t).normalize();
    const pos = this._positions();
    let best = -2, bi = -1;
    for (let i = 0; i < this.n; i++) {
      if (this.T > this.d.age[i]) continue;
      const dd = pos[i * 3] * p.x + pos[i * 3 + 1] * p.y + pos[i * 3 + 2] * p.z;
      if (dd > best) { best = dd; bi = i; }
    }
    if (bi < 0 || best < Math.cos((1.6 * Math.PI) / 180)) return { lost: true, paleo: toLatLon(p) };
    const present = this.rotateByPlate(p, this.d.plate[bi], this.T, true);
    const ll = toLatLon(present);
    return { i: bi, lat: ll.lat, lon: ll.lon, paleo: toLatLon(p) };
  }
  _bindPick() {
    const el = this.renderer.domElement;
    let down = null;
    el.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY, performance.now()]; });
    el.addEventListener("pointerup", (e) => {
      if (!down) return;
      const moved = Math.hypot(e.clientX - down[0], e.clientY - down[1]);
      if (moved < 6 && performance.now() - down[2] < 600) {
        const hit = this.pickAt(e.clientX, e.clientY);
        if (hit) this.emit("pick", hit);
      }
      down = null;
    });
  }

  flyTo(v, dist = null) {
    const target = v.clone().normalize();
    const d0 = this.camera.position.length();
    const d1 = dist ?? Math.min(Math.max(d0, 1.9), 3.2);
    this.controls.autoRotate = false;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
      this.camera.position.copy(target.multiplyScalar(d1));
      return;
    }
    this.flight = { from: this.camera.position.clone().normalize(), to: target, d0, d1, t0: performance.now(), dur: 1400 };
  }

  project(v) {
    const p = v.clone().project(this.camera);
    const rect = this.renderer.domElement.getBoundingClientRect();
    const facing = v.clone().normalize().dot(this.camera.position.clone().normalize()) > 0.18;
    return { x: ((p.x + 1) / 2) * rect.width, y: ((1 - p.y) / 2) * rect.height, facing };
  }

  _frame() {
    if (this.flight) {
      const f = Math.min(1, (performance.now() - this.flight.t0) / this.flight.dur);
      const e = f < 0.5 ? 2 * f * f : 1 - Math.pow(-2 * f + 2, 2) / 2;
      const dir = this.flight.from.clone().lerp(this.flight.to, e).normalize();
      const dist = this.flight.d0 + (this.flight.d1 - this.flight.d0) * e;
      this.camera.position.copy(dir.multiplyScalar(dist));
      if (f >= 1) this.flight = null;
    }
    const dist = this.camera.position.length();
    this.controls.rotateSpeed = Math.min(0.9, 0.12 + 0.45 * (dist - 1));
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
    this.emit("frame");
  }
}
