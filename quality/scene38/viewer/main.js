import * as T from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import data from "./data.json";
const $ = (id) => document.getElementById(id),
  canvas = document.querySelector("canvas");
const renderer = new T.WebGLRenderer({ canvas, alpha: true, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = T.PCFSoftShadowMap;
const camera = new T.OrthographicCamera(-3, 3, 3, -3, 0.1, 80);
const scene = new T.Scene(),
  group = new T.Group();
scene.add(group);
let mode = "b",
  angle = 0.12,
  tilt = 0.095,
  sx = 0.18,
  sy = 1.63,
  drag = null;
const hemi = new T.HemisphereLight(0xfffaff, 0xe4d7d1, 1.8);
scene.add(hemi);
const sun = new T.DirectionalLight(0xfff6d8, 2.4);
sun.position.set(-3, 6, 5);
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
scene.add(sun);
const rim = new T.DirectionalLight(0x93deff, 2);
rim.position.set(1, 3, -4);
scene.add(rim);
const bulb = new T.PointLight(0xffba36, 1.8, 3);
scene.add(bulb);
function add(geo, color, x, y, z, emissive = false) {
  const mat = new T.MeshStandardMaterial({
    color,
    roughness: 0.82,
    emissive: emissive ? 0xffa62b : 0,
    emissiveIntensity: 1.7,
  });
  const m = new T.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = !emissive;
  m.receiveShadow = true;
  group.add(m);
  return m;
}
function build(which) {
  mode = which;
  const night = mode !== "a";
  canvas.classList.toggle("night", night);
  for (let id of ["a", "b", "c"])
    $(id).setAttribute("aria-pressed", which === id);
  for (let c of group.children) {
    c.geometry.dispose();
    c.material.dispose();
  }
  group.clear();
  const parts = data[mode];
  const get = (id) => parts.find((p) => p[0] === id);
  hemi.intensity = night ? 0.97 : 2;
  sun.intensity = night ? 1.25 : 2.35;
  rim.intensity = night ? 2.2 : 1.3;
  const lamp = get("bulb");
  bulb.intensity = night ? 1.25 : 0;
  if (lamp) bulb.position.set(lamp[3], lamp[4], lamp[5] + 0.28);
  for (let [name, shape, color, x, y, z, w, h, d, deg] of parts) {
    let joint = name === "string" || name === "rightArm" || name === "leftArm";
    let from, to;
    if (joint && $("join").checked) {
      const torso = get("sweater"),
        hand = get(name.startsWith("left") ? "leftHand" : "rightHand");
      from =
        name === "string"
          ? get("handle").slice(3, 6)
          : [
              torso[3] + (name.startsWith("left") ? -1 : 1) * torso[6] * 0.4,
              torso[4] + 0.15,
              torso[5],
            ];
      to = (name === "string" ? get("kite") : hand).slice(3, 6);
      const p = new T.Vector3(...from),
        q = new T.Vector3(...to);
      h = p.distanceTo(q);
      [x, y, z] = p.lerp(q, 0.5).toArray();
    }
    let geom =
      shape === "sphere"
        ? new T.SphereGeometry(0.5, 42, 28)
        : shape === "cylinder"
          ? new T.CylinderGeometry(0.5, 0.5, 1, 36)
          : new RoundedBoxGeometry(1, 1, 1, 4, 0.11);
    const m = add(geom, color, x, y, z, name === "bulb");
    m.scale.set(w, h, d);
    m.rotation.z = (deg * Math.PI) / 180;
    if (from)
      m.quaternion.setFromUnitVectors(
        new T.Vector3(0, 1, 0),
        new T.Vector3(...to).sub(new T.Vector3(...from)).normalize(),
      );
  }
  add(
    new T.CylinderGeometry(1.63, 1.48, 0.25, 96),
    night ? 0x22655b : 0x7fb26a,
    0,
    -0.125,
    0,
  );
  add(new T.CylinderGeometry(1.48, 1.38, 0.14, 96), 0x865441, 0, -0.31, 0);
  for (let i = 0; i < 36; i++) {
    const t = i * 2.4,
      r = 1.12 + 0.4 * Math.sin(i * 241) ** 2;
    let m = add(
      new T.ConeGeometry(0.036, 0.09 + 0.12 * Math.abs(Math.sin(i)), 6),
      night ? 0x2d8575 : 0x477c58,
      r * Math.cos(t),
      0.03,
      r * Math.sin(t),
    );
    m.rotation.z = 0.36 * Math.cos(i);
  }
  sx = night ? 0.08 : 0.72;
  sy = night ? 1.6 : 2.06;
  $("result").textContent = data.titles[mode];
  $("explain").textContent = data.descriptions[mode];
  render();
}
function render() {
  const w = canvas.clientWidth,
    h = canvas.clientHeight,
    range = Math.max(
      mode === "a" ? 5.95 : 4.85,
      ((mode === "a" ? 5.65 : 4.25) * h) / w,
    );
  if (!w || !h) return;
  renderer.setSize(w, h, false);
  camera.top = range * 0.5;
  camera.bottom = -camera.top;
  camera.right = ((range * w) / h) * 0.5;
  camera.left = -camera.right;
  camera.position.set(
    sx + 14 * Math.sin(angle),
    sy + 14 * tilt,
    14 * Math.cos(angle),
  );
  camera.lookAt(sx, sy, 0);
  camera.updateProjectionMatrix();
  renderer.render(scene, camera);
}
for (let id of ["a", "b", "c"]) $(id).onclick = () => build(id);
$("reset").onclick = () => {
  angle = 0.12;
  tilt = 0.095;
  render();
};
$("join").onchange = () => build(mode);
canvas.onpointerdown = (e) => {
  drag = [e.clientX, e.clientY, angle, tilt];
  canvas.setPointerCapture(e.pointerId);
};
canvas.onpointermove = (e) => {
  if (drag) {
    angle = drag[2] - (e.clientX - drag[0]) * 0.009;
    tilt = Math.max(
      -0.1,
      Math.min(0.62, drag[3] + (e.clientY - drag[1]) * 0.006),
    );
    render();
  }
};
canvas.onlostpointercapture = () => (drag = null);
for (let [label, s] of data.times) {
  let row = document.createElement("div");
  row.className = "measure";
  row.textContent = label;
  let value = document.createElement("b");
  value.textContent = s.toFixed(1) + " s";
  row.append(value);
  $("numbers").append(row);
  let bar = document.createElement("div");
  bar.className = "rule";
  let fill = document.createElement("div");
  fill.style.width = (s / Math.max(...data.times.map((x) => x[1]))) * 100 + "%";
  bar.append(fill);
  $("numbers").append(bar);
}
window.onresize = render;
build("b");
