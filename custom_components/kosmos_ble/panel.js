const version = new URL(import.meta.url).searchParams.get("v");
const panelTag = version ? "kosmos-ble-panel-" + version.replaceAll(".", "-") : "kosmos-ble-panel";
const previewURL = "/kosmos_ble/previews.json" + (version ? "?v=" + encodeURIComponent(version) : "");
const variants = (names) =>
  names.flatMap((name) => ["Green", "Red", "Blue"].map((bg) => name + " · " + bg + " background"));
const rgbModes = [
  "Rainbow",
  "Continuous Color",
  "Color Breathing",
  "Flow",
  "Modified Flow",
  "Alternate Flow",
  "Wave",
  "Flash",
  "Chase",
  "Modified Chase",
  "Twin Meteor",
  "Modified Wave",
  ...variants(["Meteor", "Wave", "Chase", "Modified Chase", "Twin Meteor", "Modified Wave"]),
  "Counterattack",
  "Color Change",
];
const singleModes = [
  "Steady",
  "Breathing",
  "Modified Wave",
  "Twin Meteor",
  "Dark Flow",
  "Meteor MK2",
  "Random Breathing",
  "Random Flash",
  "Counterattack",
  "Meteor",
  "Wave",
  "Chase",
  "Modified Chase",
  "Stacking",
  ...variants(["Meteor", "Wave", "Chase", "Modified Chase"]),
  "Wings of Light",
  "Charge A",
  "Charge B",
  "Emission",
  "Barrage A",
  "Barrage B",
  "Nozzle 1",
  "Nozzle 2",
  "Electromagnetism",
  "Channel Off",
];
const eyeModes = ["Steady", "Breathing", "Eye Startup", "Shooting", "Nozzle 1", "Nozzle 2"];
const channel = () => ({
  single: 0,
  mode: 0,
  mode2: 0,
  speed: 50,
  brightness: 100,
  direction: 0,
  rgb: "#ff0000",
});
const factory = ["Wing Deployment", "Red and Blue Wings", "Blue-Green Gradient", "Red-Purple Gradient"];
const music = ["Spectrum", "Random", "Flash", "Flow", "Scroll", "Meteor"];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const color = (s) => (/^#?[\da-f]{6}$/i.test(s) ? "#" + s.slice(-6) : "#000000");
const rgb = (s) =>
  color(s)
    .slice(1)
    .match(/../g)
    .map((x) => parseInt(x, 16));
const hex = (a) =>
  "#" +
  a
    .map((v) =>
      Math.max(0, Math.min(255, Math.round(v)))
        .toString(16)
        .padStart(2, "0"),
    )
    .join("");
const blend = (a, b, t) => hex(rgb(a).map((v, i) => v + (rgb(b)[i] - v) * t));
const clone = (obj) => JSON.parse(JSON.stringify(obj));
const blank = () => ({ id: 0, records: Array.from({ length: 4 }, channel) });
const zones = () => ({
  palette: Array.from({ length: 8 }, (_, i) => {
    const c = blend("#ad40ff", "#00eeff", i / 7);
    return [c, "#000000", c];
  }),
});
function decode(raw) {
  if (!/^[a-f0-9]+$/i.test(raw)) return;
  if (raw.length === 144)
    return { palette: raw.match(/.{18}/g).map((line) => line.match(/.{6}/g).map(color)) };
  if (raw.length !== 74) return;
  const [id, ...bytes] = raw.match(/../g).map((x) => parseInt(x, 16));
  return {
    id,
    records: [0, 1, 2, 3].map((i) => {
      const [single, mode, direction, speed, brightness, r, g, b, mode2] = bytes.slice(9 * i);
      return { single, mode, direction, speed, brightness, rgb: hex([r, g, b]), mode2 };
    }),
  };
}
function normalized(design) {
  const d = clone(design);
  if (d.records) d.records.forEach((r) => (r.rgb = color(r.rgb)));
  else d.palette = d.palette.map((row) => row.map(color));
  return d;
}
const idOf = (r) => (r.single ? "S" : "R") + ((r.single ? r.mode : r.mode2) + 1);
const titleOf = (id) =>
  ({ R: rgbModes, S: singleModes, E: eyeModes, P: factory, M: music })[id[0]]?.[
    Number(id.slice(1)) - (id[0] === "P" ? 21 : 1)
  ] || id;
const family = (id) => titleOf(id).split(" · ")[0];
const strobe = (id) =>
  ["R8", "R31", "S8", "S7", "S27", "S28", "S29", "S31", "S32", "S34", "S35", "M3"].includes(id);
function choose(row, id) {
  row.single = Number(id[0] === "S");
  row[row.single ? "mode" : "mode2"] = Number(id.slice(1)) - 1;
}
const groups = [];
for (const [k, names] of [
  ["R", rgbModes],
  ["S", singleModes],
]) {
  names.forEach((name, i) => {
    const id = k + (i + 1),
      title = family(id);
    let group = groups.find((g) => g.k === k && g.title === title);
    if (!group) {
      const tag = strobe(id)
        ? "Strobe"
        : /Chase|Meteor/.test(title)
          ? "Chase"
          : /Flow|Wave|Rainbow/.test(title)
            ? "Flow"
            : /Breath/.test(title)
              ? "Pulse"
              : /Steady|Continuous|Color Change/.test(title)
                ? "Calm"
                : "Special";
      groups.push((group = { k, title, tag, ids: [] }));
    }
    group.ids.push(id);
  });
}
function designFor(id, source = blank()) {
  const d = clone(source);
  for (let i of [1, 2]) choose(d.records[i], id);
  return d;
}
const samples = {};
let loading;
function loadSamples() {
  return (loading ??= fetch(previewURL)
    .then((res) => {
      if (!res.ok) throw Error("Preview samples unavailable");
      return res.json();
    })
    .then((data) => {
      for (const [id, value] of Object.entries(data))
        samples[id] = Uint8Array.from(atob(value), (c) => c.charCodeAt(0));
    })
    .catch((e) => {
      loading = null;
      throw e;
    }));
}
// A frame contains two independent eight-zone traces, or one visor level.
function sample(id, t, side, z, row) {
  const a = samples[id],
    n = Number(id.slice(1)),
    single = id.startsWith("S"),
    bg = single && n >= 15 && n <= 26;
  const stride = id[0] === "E" ? 1 : single && !bg ? 16 : 48;
  const frame = a ? Math.floor(t * 20) % (a.length / stride) : 0;
  if (stride === 1) return [255, 184, 78].map((v) => (v * (a?.[frame] ?? 255)) / 255);
  const p = frame * stride + (side * 8 + z) * (stride / 16);
  const base = rgb(row?.rgb || "#33dcca");
  if (!a) return base;
  if (stride === 16) return base.map((v) => (v * a[p]) / 255);
  const c = Array.from(a.subarray(p, p + 3));
  if (bg) {
    const index = [1, 0, 2][(n - 15) % 3];
    const contrast = Math.max(0, c[index] - Math.min(...c));
    return base.map((v, i) => (v * Math.min(...c)) / 255 + (i === index ? contrast : 0));
  }
  return c;
}
function shade(design, t, side, z, level = 1) {
  const r = design?.records?.[side + 1];
  let c;
  if (design?.palette) c = rgb(design.palette[z][side ? 0 : 2]);
  else if (r) {
    c = sample(idOf(r), (t * r.speed) / 55, side, r.direction ? 7 - z : z, r);
    level *= r.brightness / 100;
  } else if (design?.idCode) c = sample(design.idCode, t, side, z);
  else c = [56, 73, 91];
  return hex(c.map((v) => v * level));
}
const rays = [
  [41, 17, 115, 146],
  [52, 10, 198, 103],
  [52, -9, 195, -37],
  [37, -18, 134, -118],
];
// Draw tapered segmented blades from the centre out, mirrored in model coordinates.
function wings(ctx, d, t, level, paint) {
  const { width: w, height: h } = ctx.canvas;
  ctx.clearRect(0, 0, w, h);
  ctx.save();
  ctx.translate(w / 2, h * 0.54);
  ctx.scale(w / 458, -h / 306);
  for (const side of [0, 1]) {
    ctx.save();
    ctx.scale(side ? 1 : -1, 1);
    for (const [x, y, tx, ty] of rays) {
      const length = Math.hypot(tx - x, ty - y);
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(Math.atan2(ty - y, tx - x));
      for (let z = 0; z < 8; z++) {
        const col = shade(d, t, side, z, level);
        const a = (z * length) / 8,
          b = ((z + 1) * length) / 8 - 1;
        const r = (i) => (i === 8 ? 0 : Math.min(9, 6 + i * 2, 12 - i * 1.35));
        ctx.beginPath();
        ctx.moveTo(a, -r(z));
        ctx.lineTo(b, -r(z + 1));
        ctx.lineTo(b, r(z + 1));
        ctx.lineTo(a, r(z));
        ctx.closePath();
        ctx.shadowBlur = paint ? 0 : 24;
        ctx.shadowColor = col;
        ctx.fillStyle = col;
        ctx.fill();
        if (!paint) {
          ctx.save();
          ctx.clip();
          ctx.shadowBlur = 0;
          const line = ctx.createLinearGradient(0, -9, 0, 9);
          line.addColorStop(0, "#00000060");
          line.addColorStop(0.48, "#ffffff34");
          line.addColorStop(0.55, "#ffffff64");
          line.addColorStop(1, "#00000080");
          ctx.fillStyle = line;
          ctx.fillRect(a, -10, b - a, 20);
          ctx.restore();
        }
        ctx.shadowBlur = 0;
        ctx.strokeStyle = paint ? "#b3c9df99" : "#d6eeff32";
        ctx.stroke();
      }
      ctx.restore();
    }
    ctx.strokeStyle = "#768ead";
    ctx.lineWidth = 1.5;
    ctx.fillStyle = "#101c2a";
    ctx.beginPath();
    ctx.moveTo(0, 16);
    ctx.lineTo(15, 9);
    ctx.lineTo(39, 44);
    ctx.lineTo(21, 3);
    ctx.lineTo(13, -18);
    ctx.lineTo(0, -29);
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(0, 14);
    ctx.lineTo(7, 3);
    ctx.lineTo(0, -13);
    ctx.lineTo(0, 14);
    ctx.fillStyle = "#425371";
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(19, -4);
    ctx.lineTo(25, -12);
    ctx.lineTo(10, -24);
    ctx.stroke();
    const eye = d?.records?.[3];
    ctx.fillStyle = eye
      ? hex(sample("E" + (eye.mode + 1), t, 0, 0).map((v) => (v * eye.brightness) / 100))
      : "#7791a9";
    ctx.beginPath();
    ctx.moveTo(3, -1);
    ctx.lineTo(16, 3);
    ctx.lineTo(12, -4);
    ctx.lineTo(4, -6);
    ctx.fill();
    ctx.restore();
  }
  ctx.restore();
}
const icons = {
  power: "M12 2v10 M6 5a9 9 0 1 0 12 0",
  heart: "M12 21 3 12C-3 4 7 0 12 7c5-7 15-3 9 5Z",
  play: "M7 4v16l13-8Z",
  pause: "M8 5v14M16 5v14",
  edit: "M4 20l5-1L21 7l-4-4L5 15Z M14 6l4 4",
  home: "M3 11 12 3l9 8v10h-6v-7H9v7H3Z",
  library: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
  mix: "M3 6h4m4 0h10M3 18h10m4 0h4M7 3v6h4V3zM13 15v6h4v-6z",
  list: "M3 5h17M3 11h11M3 17h8m5-3v7l6-3.5Z",
  music: "M10 17V5l10-2v12M10 9l10-2M10 17a3 3 0 1 1-3-3h3m10 1a3 3 0 1 1-3-3h3",
  menu: "M3 6h18M3 12h18M3 18h18",
  plus: "M12 4v16M4 12h16",
  close: "M6 6l12 12M6 18 18 6",
  up: "M5 15l7-7 7 7",
  down: "M5 9l7 7 7-7",
  stop: "M5 5h14v14H5Z",
};
const icon = (k) =>
  '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' +
  icons[k] +
  '"/></svg>';
const btn = (action, text, value = "", cls = "", label = "") =>
  `<button type="button" class="${cls}" data-act="${action}" data-v="${esc(value)}" ${label ? 'aria-label="' + esc(label) + '" title="' + esc(label) + '"' : ""}>${text}</button>`;
const option = (v, text, selected) =>
  `<option value="${esc(v)}" ${selected === v ? "selected" : ""}>${esc(text)}</option>`;
const select = (key, values, v) =>
  `<select aria-label="${esc(key)}" data-key="${key}">${values.map((s, i) => option(i, s, v)).join("")}</select>`;
const range = (key, title, value, min = 1, max = 100) =>
  `<label class="level"><span>${title}</span><output>${value ?? "—"}${value == null ? "" : "%"}</output><input type="range" min="${min}" max="${max}" data-key="${key}" value="${value ?? 50}" style="--v:${value ?? 50}%"></label>`;
const field = (key, value, placeholder) =>
  `<input type="text" data-key="${key}" aria-label="${placeholder}" maxlength="48" placeholder="${placeholder}" value="${esc(value)}">`;
const check = (key, text, on) =>
  `<label class="check"><input type="checkbox" data-key="${key}" ${on ? "checked" : ""}>${text}</label>`;
const tabs = (key, items, active) =>
  `<div class="tabs">${items.map(([v, t]) => btn(key, t, v, active === v ? "selected" : "")).join("")}</div>`;
const style = `
:host{display:flex;flex-direction:column;height:100%;overflow:hidden;background:#0b0f16;color:#edf3fa;--muted:#a1aec2;--edge:#283242;--accent:#69e6cb;--surface:#141b26;--ink:#071c1b;font:14px/1.45 var(--paper-font-body1_-_font-family,system-ui,sans-serif);color-scheme:dark}
*{box-sizing:border-box;min-width:0}button,select,input{font:inherit;color:inherit;accent-color:var(--accent)}
button,select,input[type=text],input[type=number]{background:#1b2533;border:1px solid #303d50;border-radius:10px;padding:10px 14px;min-height:42px}
button{display:inline-flex;gap:8px;align-items:center;justify-content:center;cursor:pointer;font-weight:550;transition:background .15s,border-color .15s;overflow-wrap:anywhere}
button:hover:not(:disabled){background:#28374a;border-color:#51637b}
button:disabled,fieldset:disabled{opacity:.42;cursor:default}
button svg{flex:none}button:focus-visible,input:focus-visible,select:focus-visible,canvas:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
input[type=text],select{width:100%}input::placeholder{color:#93a3ba}
 .studioLayout{display:grid;grid-template-columns:1.15fr 1fr;gap:18px;align-items:start}
 .settings{grid-column:2;grid-row:1/3}
 .effect .star{padding:4px;min-height:36px}.effect .tools{display:flex;align-items:center}
 .effect .tools button{padding:6px;min-width:34px}
 .effect .tabs{gap:4px}.effect .tabs button{padding:5px 9px}
 .actions.mobileApply{display:none}.check input{flex:none}
 .strip{box-shadow:0 0 16px #132032 inset}
 .level input:disabled{opacity:.5}
 .brand small,small{overflow-wrap:anywhere}
 .badge{border-radius:8px;background:#1a2938;padding:5px 10px;color:#bed3e9}
 .bar{display:flex;gap:12px;align-items:center;justify-content:space-between}
 #device{margin-bottom:10px}
 .activeName{color:var(--accent)}
 .tabs .selected{box-shadow:inset 0 0 0 1px #69e6cb22}
 .effect.active{border-color:var(--accent)}
 .kicker{color:#99bbd0}
 input[type=checkbox]{width:17px;height:17px;margin:0}
input[type=range]{appearance:none;display:block;width:100%;margin:2px 0;height:22px;background:transparent;cursor:pointer}
input[type=range]::-webkit-slider-runnable-track{height:5px;border-radius:7px;background:linear-gradient(to right,var(--accent) var(--v),#344152 var(--v))}
input[type=range]::-webkit-slider-thumb{appearance:none;width:15px;height:15px;background:#d6fff5;border-radius:50%;margin-top:-5px;box-shadow:0 0 0 4px #69e6cb22}
input[type=range]::-moz-range-track{height:5px;background:#344152}
input[type=range]::-moz-range-progress{height:5px;background:var(--accent)}
input[type=range]::-moz-range-thumb{background:var(--accent);border:0}
input[type=color]{padding:0;border:none;width:48px;height:42px;cursor:pointer;background:none}
input[type=color]::-webkit-color-swatch{border:1px solid #ffffff44;border-radius:8px}
.primary,.primary:hover:not(:disabled){background:var(--accent);border-color:transparent;color:var(--ink)}
.primary:hover:not(:disabled){background:#9df2de}.bare{border-color:transparent;background:none;color:var(--muted);padding:8px}
.selected,.selected:hover:not(:disabled){background:#173632;border-color:#377467;color:var(--accent)}
.fav svg{fill:#fc95af;color:#fc95af}.danger,.error{color:#ffa5a1}
.scroll{min-height:0;flex:1;overflow:auto}main{max-width:1080px;padding:0 32px 64px;margin:auto}
header,.row,.check,nav,.tabs,.spread,.actions{display:flex;align-items:center;gap:10px}
.row,.actions,.spread,.tabs{flex-wrap:wrap}.spread,header{justify-content:space-between}
header{padding:24px 0 20px}.brand{display:flex;align-items:center;gap:12px}
.release{font-size:11px;color:var(--accent)}.brand b{letter-spacing:.18em;font-size:15px}.brand small{display:block}
small,p,.muted,.check{color:var(--muted);font-size:13px}p{margin:8px 0 14px}
h1,h2,h3{margin:0;line-height:1.2;overflow-wrap:anywhere;letter-spacing:-.025em}
h1{font-size:clamp(23px,3vw,32px);font-weight:620}h2{font-size:19px;font-weight:600}h3{font-size:16px}
.kicker{font-size:11px;letter-spacing:.14em;text-transform:uppercase;font-weight:650;color:var(--muted)}
.status{display:flex;align-items:center;gap:7px;font-size:13px;color:var(--muted)}
.status:before{content:"";width:7px;height:7px;border-radius:50%;background:var(--accent);box-shadow:0 0 10px #69e6cb55}
.status.offline:before{background:#ffbc74}.power{border-radius:50%;padding:12px}
nav{border-bottom:1px solid var(--edge);margin-bottom:26px;gap:24px}
nav button,nav button:hover:not(:disabled){border:none;border-bottom:2px solid transparent;border-radius:0;padding:12px 2px;background:transparent;color:var(--muted)}
nav button:hover:not(:disabled){color:white}
nav .current,nav .current:hover:not(:disabled){border-color:var(--accent);color:var(--accent)}
.box,.hero,.card{border:1px solid var(--edge);border-radius:18px;background:var(--surface);padding:22px}
.hero,.columns{display:grid;grid-template-columns:1.15fr 1fr;gap:22px}
.hero{background:linear-gradient(115deg,#121d2c,#131925);gap:30px}
.hero .controls{border-left:1px solid #303949;padding-left:28px;display:grid;align-content:center;gap:15px}
.art{position:relative;background:radial-gradient(ellipse,#344c7036,transparent 71%);display:grid;place-items:center}
.art:before{content:"";position:absolute;inset:0;background:radial-gradient(#92b6d02b 1px,transparent 1px) center/18px 18px;mask-image:radial-gradient(ellipse,black,transparent 80%);pointer-events:none}
.art canvas{width:100%;max-width:364px;aspect-ratio:458/306;position:relative}
.art .paint{cursor:crosshair;touch-action:none}.hero h1{margin-top:5px}
.level{display:grid;grid-template-columns:1fr auto;align-items:center;gap:5px}.level input{grid-column:1/-1}
output{color:var(--accent);font-variant-numeric:tabular-nums}
.section{margin:30px 0 14px}.stack{display:grid;gap:16px;align-content:start}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(204px,100%),1fr));gap:12px}
.card{position:relative;padding:14px;display:flex;gap:10px;flex-direction:column;justify-content:space-between;overflow:hidden}
.card.active{border-color:var(--accent);background:#122829}
.card .pick{display:grid;text-align:left;width:100%;padding:2px;gap:12px;justify-content:stretch;color:inherit}
.strip{width:100%;height:28px;border-radius:6px;display:block;background:#0d121c}
.card .strip{height:42px}.card .actions{gap:4px;border-top:1px solid var(--edge);padding-top:6px}
.card .actions button{min-height:34px}.grow{flex:1 1 124px}.row select{flex:1 1 145px}
.tabs{gap:6px}.tabs button{padding:7px 12px;min-height:36px;font-size:13px}
.catalogue{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.effect{display:grid;grid-template-columns:1fr 35% auto;align-items:center;padding:10px 12px;gap:8px;border-radius:14px;background:var(--surface);border:1px solid var(--edge)}
.effect button:first-child{display:block;text-align:left;color:inherit}.effect .strip{cursor:pointer}
.tag{color:#ffcb88;font-size:12px}.code{color:var(--muted);font-size:11px;display:block;margin-top:3px;letter-spacing:.05em}
.check{cursor:pointer;min-height:30px}.swatch{padding:0;min-height:32px;width:32px;border-radius:50%;background:var(--swatch);border:2px solid #ffffff35}
.swatch:hover:not(:disabled){background:var(--swatch);border-color:white}.colors{display:grid;grid-template-columns:repeat(8,1fr);gap:4px}
.colors input{width:100%;height:50px}.gradient{height:24px;border-radius:6px}
.actions{gap:8px}.actions .primary{flex:1 1 auto}.gap{margin-top:16px}
#toast{position:fixed;bottom:16px;left:50%;transform:translateX(-50%);pointer-events:none;width:fit-content;max-width:95%;border-radius:12px;background:#253249;padding:12px 18px;z-index:3;box-shadow:0 8px 22px #0005}
#toast:empty{display:none}.entry{display:grid;grid-template-columns:1fr 82px repeat(3,40px);gap:6px;align-items:center}
.entry button{padding:6px}.entry input{width:100%;padding:9px}.entry select{padding:9px}
[hidden]{display:none!important}.compact{max-width:650px;margin:auto}
@media(max-width:800px){
 .studioLayout{grid-template-columns:1fr}.settings{grid-area:auto}.previewBlock .actions{display:none}
 .actions.mobileApply{display:flex;margin:0 12px 10px;z-index:2;background:#121b28;padding:8px;border-radius:14px;box-shadow:0 0 22px #0007}
 .previewBlock .art canvas{max-width:225px}.previewBlock{gap:9px}
 #toast{bottom:80px}
 main{padding:0 18px 48px}.catalogue{grid-template-columns:1fr}.columns{grid-template-columns:1fr}.hero{gap:16px}.hero .controls{padding-left:16px}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:640px){
 .studioTabs .tabs{display:grid;grid-template-columns:1.26fr .84fr 1.12fr .84fr}
 .studioTabs button{padding:7px 3px;font-size:12px}
 .previewBlock .art canvas{max-width:205px}
 .previewBlock .check{min-height:26px}
 header{padding:14px 0}.brand{gap:5px}.brand b{font-size:13px}.brand small{max-width:37vw;text-overflow:ellipsis;white-space:nowrap;overflow:hidden}
nav{justify-content:space-between;gap:2px;margin-bottom:16px}nav button{flex-direction:column;font-size:12px;gap:4px;padding:8px 3px}
.hero{grid-template-columns:1fr}.hero .controls{border:none;border-top:1px solid var(--edge);padding:14px 0 0;gap:10px}.art canvas{max-width:260px}
.box,.hero{padding:15px}.card{padding:10px}.status{font-size:12px}.section{margin:24px 0 12px}
.entry{grid-template-columns:1fr repeat(3,40px)}.entry select{grid-column:1/-1}
.effect{grid-template-columns:1fr 27% auto;padding:6px;gap:3px}.effect .tools button{min-width:30px}.effect .tabs{gap:3px}.effect .tabs button{font-size:12px;padding:6px}.effect .row{gap:4px}.hero .art canvas{max-width:221px}.hero .controls{gap:8px}.hero .level{gap:1px}.row{gap:7px}
}
@media(max-width:380px){main{padding:0 10px 38px}.status{max-width:82px}.grid{gap:8px}.card button{font-size:13px}}
`;
function newList() {
  return { name: "", items: [], repeat: true, shuffle: false };
}
function fresh() {
  return {
    page: "Remote",
    tab: "Animation",
    split: false,
    side: 2,
    draft: null,
    name: "",
    dirty: false,
    query: "",
    filter: "All",
    tag: "All",
    backgrounds: {},
    motion: false,
    live: false,
    brush: "#67ffcb",
    stops: ["#823cff", "#00eaff"],
    list: null,
    pattern: 0,
    sensitivity: null,
  };
}
const tabsMain = [
  ["Remote", "home"],
  ["Effects", "library"],
  ["Studio", "mix"],
  ["Playlists", "list"],
  ["Music", "music"],
];
class KosmosPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.drafts = new Map();
    this.last = new Map();
    this.shadowRoot.innerHTML =
      "<style>" +
      style +
      '</style><div class="scroll"><main><div id="view"></div></main></div><div id="foot"></div><div id="toast" role="status"></div>';
    this.view = this.el("view");
    this.shadowRoot.addEventListener("click", (e) => this.click(e));
    this.view.addEventListener("input", (e) => this.input(e));
    this.view.addEventListener("change", (e) => this.change(e));
    for (const action of ["pointerdown", "pointermove"])
      this.view.addEventListener(action, (e) => this.paint(e));
    this.reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  }
  el(id) {
    return this.shadowRoot.getElementById(id);
  }
  connectedCallback() {
    loadSamples().catch((e) => this.message(e.message, true));
    clearInterval(this.timer);
    this.timer = setInterval(() => this.animate(), 50);
    this.render();
  }
  disconnectedCallback() {
    clearInterval(this.timer);
    clearTimeout(this.liveTimer);
    clearTimeout(this.notice);
    if (this.d) this.d.live = false;
  }
  set hass(api) {
    this.api = api;
    const groups = new Map();
    for (const state of Object.values(api.states)) {
      const { kosmos_group: g, kosmos_role: r } = state.attributes;
      if (!g || !r) continue;
      if (!groups.has(g)) groups.set(g, {});
      groups.get(g)[r] = state;
    }
    for (const group of groups.values()) {
      const lamp = api.states[group.connection?.attributes.kosmos_light];
      if (!group.light && lamp?.state === "unavailable") group.light = lamp;
    }
    this.groups = new Map([...groups].filter(([, s]) => s.light));

    if (this.group && !this.groups.has(this.group) && this.s) {
      const light = api.states[this.s.light.entity_id];
      if (light?.state === "unavailable")
        this.groups.set(this.group, { ...this.s, light: { ...this.s.light, state: "unavailable" } });
    }
    if (!this.groups.has(this.group)) this.group = this.groups.keys().next().value;
    const sign = JSON.stringify([this.group, [...this.groups.keys()], this.groups.get(this.group)]);
    if (this.sign === sign) return;
    this.sign = sign;
    this.refresh();
  }
  refresh() {
    if (this.d && this.d !== this.drafts.get(this.group)) this.cancelLive();
    this.s = this.groups.get(this.group);
    if (!this.s) {
      this.cancelLive();
      this.el("foot").replaceChildren();
      this.view.textContent = "Waiting for a KOSMOS controller…";
      return;
    }
    if (!this.drafts.has(this.group)) this.drafts.set(this.group, fresh());
    this.d = this.drafts.get(this.group);
    this.online = this.s.light.state !== "unavailable";
    if (this.online) this.last.set(this.group, clone(this.s.light));
    else this.cancelLive();
    const light = this.last.get(this.group) || this.s.light;
    this.on = light.state === "on";
    if (!this.on) this.cancelLive();
    this.a = light.attributes;
    this.lib = this.a.kosmos_designs || {};
    this.prefs = this.a.kosmos_studio || {};
    this.favs = this.prefs.favorites || [];
    this.lists = this.prefs.playlists || {};
    this.scene =
      decode(this.a.kosmos_scene) ||
      decode(this.a.kosmos_last?.field === 105 ? this.a.kosmos_last.source : "");
    this.palette =
      decode(this.a.kosmos_palette) ||
      decode(this.a.kosmos_last?.field === 103 ? this.a.kosmos_last.source : "");
    this.active = this.a.kosmos_active;
    this.starting = this.a.kosmos_starting;
    if (this.starting) this.cancelLive();
    this.tunable = this.on && this.active === 105 && !this.starting && !!this.scene;
    if (!this.d.draft && !this.d.dirty) this.initDraft();
    if (!this.d.musicEdited && this.a.kosmos_music >= 1 && this.a.kosmos_music <= 6)
      this.d.pattern = this.a.kosmos_music - 1;
    if (this.d.list && !this.d.listDirty && this.d.page !== "Playlists") this.d.list = null;
    this.render();
  }
  initDraft() {
    const a = this.a;
    const design =
      (this.active === 103 || (!this.active && a.kosmos_last?.field === 103) ? this.palette : null) ||
      this.scene ||
      this.palette ||
      blank();
    this.load(design, Object.hasOwn(this.lib, a.effect) ? a.effect : "");
    this.d.dirty = false;
  }
  load(design, name = "", tab) {
    const d = this.d;
    this.cancelLive();
    d.draft = normalized(design);
    d.animation = d.solidDraft = d.zoneDraft = null;
    d.stops = ["#823cff", "#00eaff"];
    d.linking = false;
    d.name = name;
    d.side = 2;
    d.tab = tab || (design.palette ? "Zones" : "Animation");
    d.split = design.palette
      ? design.palette.some((row) => row[0] !== row[2])
      : JSON.stringify(design.records[1]) !== JSON.stringify(design.records[2]);
    d.dirty = false;
    d.original = clone(d.draft);
    d.originalName = name;
  }
  cancelLive() {
    clearTimeout(this.liveTimer);
    if (this.d) this.d.live = false;
  }
  go(page) {
    if (page !== this.d.page) {
      this.cancelLive();
      this.d.page = page;
      if (!this.el("toast").classList.contains("error")) this.message("");
      this.shadowRoot.querySelector(".scroll").scrollTop = 0;
    }
    this.render();
  }
  message(msg, error = false) {
    const el = this.el("toast");
    el.textContent = msg;
    el.classList.toggle("error", error);
    clearTimeout(this.notice);
    this.notice = setTimeout(() => (el.textContent = ""), error ? 7500 : 2500);
  }
  async call(service, args = {}, role = "light", domain = "kosmos_ble") {
    const state = this.s[role];
    if (!state || !this.online || state.state === "unavailable") {
      this.message("Control unavailable", true);
      return false;
    }
    if (this.busy) {
      this.message("Please wait for the previous command");
      return false;
    }
    this.busy = true;
    this.message("Sending…");
    this.disable();
    try {
      await this.api.callService(domain, service, { entity_id: state.entity_id, ...args });
      this.message("Done");
      return true;
    } catch (err) {
      this.cancelLive();
      this.message(err.message || "Command failed", true);
      return false;
    } finally {
      this.busy = false;
      this.render();
    }
  }
  studio(action, value, name) {
    return this.call("studio", {
      action,
      ...(name ? { name } : {}),
      ...(value !== undefined ? { value } : {}),
    });
  }
  light(args) {
    return this.call("turn_on", args, "light", "light");
  }
  disable() {
    for (const el of this.shadowRoot.querySelectorAll(
      ".send,[data-key=master],[data-key=quickSpeed],[data-key=quickEye],[data-key=keep],[data-key=live]",
    ))
      el.disabled = !!this.busy || !this.online;
    if (this.el("device")) this.el("device").disabled = !!this.busy;
    const live = this.view.querySelector('[data-key="live"]');
    if (live) live.disabled = live.disabled || !this.on || this.starting;
    const load = this.view.querySelector('[data-act="load"]');
    if (load) load.disabled = !(this.scene || this.palette);
  }
  current() {
    const a = this.a;
    if (a.kosmos_mode === "music") return { idCode: "M" + (a.kosmos_music || 1) };
    if (factory.includes(a.effect)) return { idCode: "P" + (factory.indexOf(a.effect) + 21) };
    if (this.active === 103) return this.palette;
    if (this.active === 105) return this.scene;
    return this.lib[a.effect];
  }
  label() {
    if (!this.online) return this.a.effect || this.a.kosmos_playback || "Last known state";
    if (!this.on) return this.s.light.state === "unknown" ? "Waiting for state" : "Power off";
    if (this.starting) return "Startup animation";
    if (this.a.kosmos_auto) return "Device cycle";
    if (this.a.kosmos_mode === "music") return "Music · " + (music[this.a.kosmos_music - 1] || "Listening");
    if (this.a.effect) return this.a.effect;
    if (this.active === 103) return "Wing zones";
    if (this.tunable) {
      const [a, b] = this.scene.records.slice(1, 3).map((r) => titleOf(idOf(r)));
      return a === b ? a : a + " / " + b;
    }
    return "Effect unknown";
  }
  canvas(d, art = false, preview = false) {
    this.frames.push({ d, art, preview });
    return `<canvas aria-hidden="true" data-frame="${this.frames.length - 1}" class="${art ? "shape" : "strip"}" width="${art ? 916 : 384}" height="${art ? 612 : 48}"></canvas>`;
  }
  animate() {
    if (!this.s || !this.canvases || document.hidden) return;
    const countdown = this.el("countdown");
    if (countdown) {
      const left = Math.max(0, Math.ceil(this.a.kosmos_until - Date.now() / 1000)) + " s";
      if (countdown.textContent !== left) countdown.textContent = left;
    }
    for (const c of this.canvases) {
      const rect = c.getBoundingClientRect();
      if (!rect.width || rect.bottom < 0 || rect.top > innerHeight) continue;
      const { d, art, preview } = this.frames[c.dataset.frame];
      const risky = d?.records?.slice(1, 3).some((r) => strobe(idOf(r))) || strobe(d?.idCode);
      const freeze =
        (!this.d.motion && (risky || this.reduce)) ||
        (!preview && art && (this.a.kosmos_paused || !this.online || !this.on));
      const t = freeze ? 0.9 : performance.now() / 1000;
      if (freeze && c.dataset.frozen && samples.R1) continue;
      if (freeze && samples.R1) c.dataset.frozen = "1";
      const level = art ? Math.sqrt((this.a.brightness ?? this.a.kosmos_master ?? 255) / 255) : 1;
      const ctx = c.getContext("2d");
      if (art) {
        wings(ctx, d, t, level, c.classList.contains("paint"));
        continue;
      }
      for (let i = 0; i < 16; i++) {
        ctx.fillStyle = shade(d, t, i < 8 ? 0 : 1, i < 8 ? 7 - i : i - 8);
        ctx.fillRect(i * 24, 0, 23, 48);
      }
    }
  }
  render() {
    if (!this.s || !this.d) return;
    const focus = this.shadowRoot.activeElement,
      key = focus?.dataset.key;
    const cursor = focus?.selectionStart;
    const d = this.d;
    this.frames = [];
    const device =
      this.groups.size > 1
        ? `<select data-key="device" id="device" aria-label="Device">${[...this.groups].map(([k, s]) => option(k, s.light.attributes.friendly_name || s.light.entity_id, this.group)).join("")}</select>`
        : "";
    const title = this.on ? "Turn off" : "Turn on";
    this.view.innerHTML = `<header><div class="brand">${btn("menu", icon("menu"), "", "bare", "Open sidebar")}<div><b>KOSMOS</b> <span class="release">${version ? "v"+esc(version) : ""}</span><small>${esc(this.a.friendly_name || "Strike Freedom")}</small></div></div>
 <div class="row"><span class="status ${this.online ? "" : "offline"}">${this.online ? "Connected" : "Reconnecting"}</span>
 ${btn("power", icon("power"), "", "send power " + (this.on ? "selected" : ""), title)}</div></header>${device}
 <nav>${tabsMain.map(([p, i]) => btn("page", icon(i) + p + (p === "Studio" && d.dirty ? " •" : ""), p, p === d.page ? "current" : "")).join("")}</nav>
 ${!this.online ? '<p class="tag">Bluetooth disconnected. Showing the last known state. Your draft is safe.</p>' : ""}
 ${this.a.kosmos_error ? '<p class="error">' + esc(this.a.kosmos_error) + "</p>" : ""}
 ${this["show" + d.page]()}`;
    const foot = this.el("foot");
    foot.replaceChildren();
    const actions = this.view.querySelector(".mobileApply");
    if (actions) foot.append(actions);
    this.canvases = this.view.querySelectorAll("canvas");
    if (d.page === "Studio" && d.tab === "Zones") this.view.querySelector(".shape").classList.add("paint");
    this.disable();
    this.animate();
    if (key) {
      const next = [...this.view.querySelectorAll("[data-key]")].find((x) => x.dataset.key === key);
      if (next) {
        next.focus({ preventScroll: true });
        if (cursor != null && next.type === "text") next.setSelectionRange(cursor, cursor);
      }
    }
  }
  heart(name) {
    return btn(
      "favorite",
      icon("heart"),
      name,
      "bare send " + (this.favs.includes(name) ? "fav" : ""),
      this.favs.includes(name) ? "Remove favorite" : "Add favorite",
    );
  }
  card(name) {
    const preset = factory.includes(name);
    const d = preset ? { idCode: "P" + (factory.indexOf(name) + 21) } : this.lib[name];
    const active = this.on && this.a.effect === name && !this.starting;
    return `<div class="card ${active ? "active" : ""}">${btn("play", this.canvas(d) + "<span>" + esc(name) + "</span>", name, "pick bare send")}
 <div class="actions">${this.heart(name)}${preset ? "" : btn("edit", icon("edit"), name, "bare", "Edit design") + btn("delete", icon("close"), name, "bare send", "Delete design")}
 ${active ? '<small style="margin-left:auto;color:var(--accent)">Playing</small>' : ""}</div></div>`;
  }
  section(title, action = "") {
    return '<div class="section spread"><h2>' + title + "</h2>" + action + "</div>";
  }
  showRemote() {
    const a = this.a,
      d = this.d,
      playing = a.kosmos_position != null;
    const paused = a.kosmos_paused;
    const current = this.current(),
      eyes = this.scene?.records[3],
      right = this.scene?.records[1],
      left = this.scene?.records[2];
    const master = a.brightness ?? a.kosmos_master;
    const saved = Object.keys(this.lib).filter((n) => !this.favs.includes(n));
    const canRestore = this.online && this.on && !this.starting && !this.active && !a.effect && a.kosmos_last;
    const badge = !this.online
      ? "Offline"
      : !this.on
        ? "Standby"
        : paused
          ? "Paused"
          : this.starting
            ? "Starting"
            : a.kosmos_effect_assumed || a.assumed_state
              ? "Estimated"
              : "Now playing";
    return `<div class="hero"><div><div class="spread"><span class="kicker">${badge}</span>${this.starting && a.kosmos_until ? '<small id="countdown"></small>' : ""}</div>
 <h1>${esc(this.label())}</h1>
 <div class="art">${this.canvas(this.on && !this.starting ? current : null, true)}</div>
 <div class="spread"><small>${playing ? esc(this.prefs.selected) + " · " + (a.kosmos_position + 1) : current ? "Recorded preview" : "No active preview"}</small>
 <div class="actions">${this.on && !this.starting && this.s.pause ? btn("pause", icon(paused ? "play" : "pause") + (paused ? "Resume" : "Pause"), "", "send") : ""}${playing ? btn("stop", icon("stop"), "", "send", "Stop playlist") : ""}
 ${this.tunable || this.active === 103 ? btn("editCurrent", icon("edit"), "", "bare", "Edit current design") : ""}</div></div></div>
 <div class="controls">${range("master", "Wing brightness", master ? Math.max(1, Math.round(master / 2.55)) : null)}
 ${
   this.tunable
     ? range("quickEye", "Eye brightness", eyes.brightness) +
       (left.mode === 0 && right.mode === 0 && left.single && right.single
         ? ""
         : range("quickSpeed", "Speed", left.speed === right.speed ? left.speed : null)) +
       '<div class="row"><small>Eyes</small>' +
       select("quickMode", eyeModes, eyes.mode) +
       "</div>"
     : "<small>Speed and eyes are available during custom wing effects.</small>"
 }
 ${canRestore ? btn("restore", "Restore " + esc(a.kosmos_last.name || "last design"), "", "send") : ""}
 ${btn("new", icon("plus") + "Create design", "", "primary")}
 </div></div>
 ${this.section("Favorites", btn("page", "Explore effects →", "Effects", "bare"))}
 ${
   this.favs.length
     ? '<div class="grid">' +
       this.favs
         .filter((n) => factory.includes(n) || Object.hasOwn(this.lib, n))
         .map((n) => this.card(n))
         .join("") +
       "</div>"
     : "<p>Use the heart on a design or effect to pin it here.</p>"
 }
 ${this.section("Factory presets")}<div class="grid">${factory.map((n) => this.card(n)).join("")}</div>
 ${saved.length ? this.section("Saved designs") + '<div class="grid">' + saved.map((n) => this.card(n)).join("") + "</div>" : ""}`;
  }
  showEffects() {
    const d = this.d;
    const list = groups.filter(
      (g) =>
        (d.filter === "All" ||
          d.filter === g.k ||
          (d.filter === "Favorites" && g.ids.some((id) => this.pinned(id)))) &&
        (d.tag === "All" || d.tag === g.tag) &&
        (g.title.toLowerCase().includes(d.query.toLowerCase()) ||
          g.ids.some((id) => id.toLowerCase() === d.query.toLowerCase())),
    );
    return `<div class="spread"><h1>Effects</h1>${tabs(
      "filter",
      [
        ["All", "All"],
        ["R", "RGB"],
        ["S", "Single color"],
        ["Favorites", "Pinned"],
      ],
      d.filter,
    )}</div>
 <p>${d.browsing ? "Editing " + (d.split ? (d.side === 2 ? "left wing" : "right wing") : "both wings") + " · Choose a pattern to return to Studio." : "Choose a pattern to edit it. Press play to send it directly to the model."}</p>
 <div class="stack">${field("query", d.query, "Search by name or ID")}
 ${tabs(
   "tag",
   ["All", "Calm", "Flow", "Pulse", "Chase", "Strobe", "Special"].map((t) => [t, t]),
   d.tag,
 )}
 ${check("motion", "Allow flashing previews · measured at 30 fps", d.motion)}
 <div class="catalogue">${
   list
     .map((g) => {
       const id =
         g.ids.find((i) => i === d.query.toUpperCase()) ||
         d.backgrounds[g.ids[0]] ||
         (d.filter === "Favorites" && g.ids.find((i) => this.pinned(i))) ||
         g.ids[0];
       const playing = this.tunable && this.scene.records.slice(1, 3).every((r) => idOf(r) === id);
       return `<div class="effect ${playing ? "active" : ""}">${btn("pick", esc(g.title) + '<span class="code">' + id + " · " + (g.k === "R" ? "RGB" : "Single color") + (g.tag === "Strobe" ? " · ⚡" : "") + "</span>", id, "bare")}
 <div data-act="pick" data-v="${id}">${this.canvas(this.effectDesign(id))}</div>
 <div class="tools">${btn("quickPin", icon("heart"), id, "bare star send " + (this.pinned(id) ? "fav" : ""), "Pin " + titleOf(id))}${btn("try", icon("play"), id, "bare send", "Play " + titleOf(id))}</div>
 ${g.ids.length > 1 ? '<div style="grid-column:1/-1" class="row"><small>Base</small>' + this.background(g, id, "bg") + "</div>" : ""}
 </div>`;
     })
     .join("") || "<p>No matching effects.</p>"
 }</div></div>`;
  }
  background(g, id, act) {
    return tabs(
      act,
      g.ids.map((i) => [i, titleOf(i).split(" · ")[1]?.split(" ")[0] || "None"]),
      id,
    );
  }
  pinned(id) {
    return this.favs.find((name) => this.lib[name]?.records?.slice(1, 3).every((r) => idOf(r) === id));
  }
  effectDesign(id) {
    const base = this.scene ? clone(this.scene) : blank();
    for (const r of base.records.slice(1, 3)) Object.assign(r, channel(), { speed: 55, rgb: "#34d9c6" });
    return designFor(id, base);
  }
  picker(key, c) {
    return `<div class="row"><input type="color" aria-label="Color" data-key="${key}" value="${color(c)}"><div class="grow">${field(key + "Hex", color(c).toUpperCase(), "Hex color")}</div></div>
 <div class="row">${["#ff374f", "#ff9c24", "#f0e548", "#29fa85", "#00b5ff", "#834bff", "#fc3dac", "#ffffff"].map((v) => `<button aria-label="${v}" class="swatch" style="--swatch:${v}" data-act="swatch" data-v="${key}:${v}"></button>`).join("")}</div>`;
  }
  showStudio() {
    const d = this.d,
      a = d.draft,
      r = a.records?.[d.side],
      e = a.records?.[3];
    const id = r && idOf(r),
      group = groups.find((g) => g.ids.includes(id));
    const anim = d.tab === "Animation",
      zonesMode = d.tab === "Zones";
    let form = "";
    if (anim) {
      form = `${tabs(
        "type",
        [
          [0, "RGB"],
          [1, "Single color"],
        ],
        r.single,
      )}
 <div class="row"><b>${esc(group?.title || titleOf(id))}</b><small>${id}</small>${btn("browse", "Change effect", "", "bare")}</div>
 ${group?.ids.length > 1 ? this.background(group, id, "setbg") : ""}
 ${strobe(id) ? '<small class="tag">Flashing effect. Preview motion is opt-in.</small>' : ""}`;
    }
    if (r && id !== "S36") {
      if (r.single) form += this.picker("wing", r.rgb);
      if (anim && id !== "S1")
        form +=
          range("speed", "Speed", r.speed) +
          tabs(
            "direction",
            [
              [0, "Outward"],
              [1, "Inward"],
            ],
            r.direction,
          );
      form += range("brightness", "Base brightness", r.brightness);
    }
    if (e) {
      form += `<h3>Eyes</h3>${check("keep", "Keep eyes when changing designs", this.prefs.keep_eyes)}
 ${this.prefs.keep_eyes ? "<small>Adjust pinned eyes on the remote or release them here.</small>" : select("eyeMode", eyeModes, e.mode) + range("eyeLevel", "Eye brightness", e.brightness)}`;
    }
    if (a.palette) {
      const colors = a.palette.map((row) => row[d.side === 2 ? 0 : 2]);
      form += `<div class="spread"><small>Root</small><small>Tip</small></div>
 <div class="gradient" style="background:linear-gradient(to right,${colors.join(",")})"></div>`;
      if (zonesMode)
        form += `<div class="colors">${colors.map((c, i) => `<input type="color" data-key="zone${i}" value="${color(c)}" aria-label="Zone ${i + 1}">`).join("")}</div>
 <h3>Brush</h3>${this.picker("brush", d.brush)}<small>Drag along a blade to paint its zones. The four blades share the same eight colors.</small>
 <div class="actions">${["Fill", "Reverse", "Mirror", "Smooth"].map((t) => btn("tool", t, t)).join("")}</div>`;
      else
        form += `<div class="row">${d.stops.map((c, i) => `<input type="color" aria-label="Stop ${i + 1}" data-key="stop${i}" value="${c}">`).join("")}</div>
 <div class="actions">${d.stops.length < 8 ? btn("addStop", "Add stop") : ""}${d.stops.length > 2 ? btn("dropStop", "Remove stop") : ""}${btn("tool", "Reverse", "Reverse")}</div>
 <div class="row">${[
   ["#ff254e", "#752aff"],
   ["#00c87a", "#1642ff"],
   ["#ff9321", "#ee1567"],
 ]
   .map(
     (pair) =>
       `<button class="grow" aria-label="Gradient ${pair.join(" ")}" data-act="gradient" data-v="${pair.join(",")}" style="background:linear-gradient(100deg,${pair.join(",")})"></button>`,
   )
   .join("")}</div>`;
    }
    return `<div class="spread"><h1>Design studio</h1><small id="draftStatus">${d.dirty ? "Unsaved changes" : d.name ? esc(d.name) : "Draft"}</small></div>
 <div class="gap studioTabs">${tabs(
   "tab",
   ["Animation", "Solid", "Gradient", "Zones"].map((t) => [t, t]),
   d.tab,
 )}</div>
 <div class="studioLayout gap"><div class="box stack previewBlock">
 <div class="spread"><span class="kicker">Preview</span>${btn("load", this.tunable || this.active === 103 ? "Load playing" : "Load last design", "", "bare")}</div>
 <div class="art">${this.canvas(a, true, true)}</div>
 ${check("motion", "Allow flashing previews", d.motion)}
 ${check("live", "Live preview on model", d.live)}
 ${d.live ? "<small>Edits send after 1 second of inactivity.</small>" : ""}
 <div class="actions">${btn("revert", "Revert")}${btn("apply", "Apply to model", "", "primary send")}</div></div>
 <div class="box stack settings"><div class="spread"><h2>${d.split ? "Independent wings" : "Both wings"}</h2>${btn("split", d.split ? "Link wings" : "Separate wings", "", "bare")}</div>
 ${
   d.split
     ? tabs(
         "side",
         [
           [2, "Left"],
           [1, "Right"],
         ],
         d.side,
       ) +
       '<div class="row">' +
       btn("copy", "Copy to other wing") +
       btn("swap", "Swap") +
       "</div>"
     : ""
 }
 ${d.linking ? '<div class="stack"><small>Which side should both wings use?</small><div class="row">' + btn("link", "Keep left", 2) + btn("link", "Keep right", 1) + btn("link", "Cancel", 0) + "</div></div>" : ""}
 ${form}</div>
 <div class="box stack"><h3>Save to library</h3>${field("designName", d.name, "Design name")}
 <div class="actions">${btn("save", "Save design", "", "send grow")}${btn("pin", icon("heart") + " Save & pin", "", "send grow")}</div></div>
 <div class="mobileApply actions">${btn("revert", "Revert")}${btn("apply", "Apply to model", "", "primary send")}</div></div>`;
  }
  showPlaylists() {
    const d = this.d;
    if (!d.list) this.setList(this.prefs.selected);
    const l = d.list,
      active = this.a.kosmos_position;
    const names = [...factory, ...Object.keys(this.lib)];
    return `<div class="spread"><h1>Playlists</h1>${btn("newList", icon("plus") + "New playlist")}</div>
 <p>Home Assistant changes the scene at each transition. Playback continues with the browser closed.</p>
 ${active != null ? '<div class="box spread"><b>' + esc(this.prefs.selected) + " · Track " + (active + 1) + "</b>" + btn("stop", icon("stop") + "Stop", "", "send") + "</div>" : ""}
 <div class="columns gap"><div class="stack">${
   Object.entries(this.lists)
     .map(
       ([name, spec]) =>
         `<div class="box spread"><div class="grow"><h3>${esc(name)}</h3><small>${spec.items.length} tracks · ${spec.items.reduce((v, r) => v + r.seconds, 0)} s</small></div>${btn("listEdit", icon("edit"), name, "bare", "Edit playlist")}${btn("listStart", icon("play"), name, "send primary", "Start playlist")}</div>`,
     )
     .join("") || "<p>No saved playlists yet. Add a preset or a saved design to start.</p>"
 }</div>
 <div class="box stack"><h2>Sequence</h2>${field("playlistName", l.name, "Playlist name")}
 <small>Duration per track in seconds</small>
 ${l.items
   .map(
     (
       row,
       i,
     ) => `<div class="entry"><select aria-label="Track ${i + 1}" data-key="track${i}">${names.map((n) => option(n, n, row.name)).join("")}</select>
 <input aria-label="Seconds ${i + 1}" type="number" data-key="duration${i}" min="1" max="86400" value="${row.seconds}">
 ${btn("up", icon("up"), i, "bare", "Move up")}${btn("down", icon("down"), i, "bare", "Move down")}${btn("remove", icon("close"), i, "bare", "Remove track")}</div>`,
   )
   .join("")}
 ${btn("add", icon("plus") + "Add track")}
 <div class="row">${check("repeat", "Repeat", l.repeat)}${check("shuffle", "Shuffle", l.shuffle)}</div>
 <div class="actions">${btn("listSave", "Save playlist", "", "primary send")}${Object.hasOwn(this.lists, l.name) ? btn("listDelete", "Delete", "", "send danger") : ""}</div></div></div>`;
  }
  showMusic() {
    const d = this.d;
    return `<div class="compact stack"><h1>Music</h1><p>Uses the microphone on the controller. Response depends on sound in the room.</p>
 <div class="box stack">${tabs(
   "pattern",
   music.map((t, i) => [i, t]),
   d.pattern,
 )}
 ${range("sensitivity", "Microphone sensitivity", d.sensitivity ?? this.a.kosmos_sensitivity ?? 80)}
 <small class="tag">Music may produce flashing lights.</small>
 ${btn("music", "Start music sync", "", "primary send")}
 ${this.a.kosmos_mode === "music" ? btn("exitMusic", d.beforeMusic || this.scene || this.palette ? "Return to previous design" : "Exit to Rainbow", "", "send") : ""}</div></div>`;
  }
  setList(name) {
    this.d.list = Object.hasOwn(this.lists, name) ? { name, ...clone(this.lists[name]) } : newList();
    this.d.listDirty = false;
  }
  mirror() {
    const { draft: a, side } = this.d;
    if (a.records) a.records[3 - side] = clone(a.records[side]);
    else for (const row of a.palette) row[side === 2 ? 2 : 0] = row[side === 2 ? 0 : 2];
  }
  changed(redraw = true) {
    const d = this.d;
    if (!d.split) this.mirror();
    d.dirty = true;
    if (this.el("draftStatus")) this.el("draftStatus").textContent = "Unsaved changes";
    if (redraw) this.render();
    else if (this.canvases) for (const c of this.canvases) delete c.dataset.frozen;
    if (d.live) {
      clearTimeout(this.liveTimer);
      const commit = async () => {
        if (!d.live || d !== this.d || !this.online || !this.isConnected) return;
        if (this.busy) {
          this.liveTimer = setTimeout(commit, 400);
          return;
        }
        await this.call("apply", { design: clone(d.draft) });
      };
      this.liveTimer = setTimeout(commit, 1000);
    }
  }
  setZones(values) {
    this.d.draft.palette.forEach((row, i) => (row[this.d.side === 2 ? 0 : 2] = values[i]));
  }
  gradient() {
    const stops = this.d.stops;
    this.setZones(
      Array.from({ length: 8 }, (_, i) => {
        const t = (i * (stops.length - 1)) / 7,
          k = Math.floor(t);
        return blend(stops[k], stops[k + 1] || stops[k], t - k);
      }),
    );
  }
  paint(e) {
    if (!e.target.classList.contains("paint") || !e.buttons) return;
    const rect = e.target.getBoundingClientRect();
    const x = ((e.clientX - rect.x) / rect.width - 0.5) * 458,
      y = (0.54 - (e.clientY - rect.y) / rect.height) * 306;
    const side = x < 0 ? 1 : 2;
    for (const [a, b, u, v] of rays) {
      const dx = u - a,
        dy = v - b;
      const t = ((Math.abs(x) - a) * dx + (y - b) * dy) / (dx * dx + dy * dy);
      if (t < 0 || t > 1 || Math.hypot(Math.abs(x) - a - t * dx, y - b - t * dy) > 15) continue;
      const d = this.d;
      if (d.split && d.side !== side) {
        d.side = side;
        for (const btn of this.view.querySelectorAll('[data-act="side"]'))
          btn.classList.toggle("selected", +btn.dataset.v === side);
      }
      d.draft.palette[Math.min(7, Math.floor(t * 8))][d.side === 2 ? 0 : 2] = d.brush;
      delete e.target.dataset.frozen;
      this.changed(false);
      const colors = d.draft.palette.map((row) => row[d.side === 2 ? 0 : 2]);
      this.view.querySelectorAll(".colors input").forEach((el, i) => (el.value = colors[i]));
      this.view.querySelector(".gradient").style.background =
        "linear-gradient(to right," + colors.join(",") + ")";
      break;
    }
  }
  input(e) {
    const el = e.target,
      k = el.dataset.key;
    if (!k) return;
    const d = this.d,
      a = d.draft,
      r = a.records?.[d.side],
      v = el.value;
    if (el.type === "range") {
      el.style.setProperty("--v", v + "%");
      el.previousElementSibling.textContent = v + "%";
    }
    if (k === "query") {
      d.query = v;
      this.render();
      return;
    }
    if (k === "designName") {
      d.name = v;
      return;
    }
    if (k === "playlistName") {
      d.list.name = v;
      d.listDirty = true;
      return;
    }
    if (k.startsWith("duration")) {
      d.list.items[+k.slice(8)].seconds = +v;
      d.listDirty = true;
      return;
    }
    if (k === "sensitivity") {
      d.sensitivity = +v;
      return;
    }
    if (k === "speed" || k === "brightness") r[k] = +v;
    else if (k === "eyeLevel") Object.assign(a.records[3], { single: 1, brightness: +v });
    else if (k === "wing" || k === "brush") {
      if (k === "wing") r.rgb = v;
      else d.brush = v;
      this.view.querySelector('[data-key="' + k + 'Hex"]').value = v.toUpperCase();
      if (k === "brush") return;
    } else if (k.startsWith("zone")) a.palette[+k.slice(4)][d.side === 2 ? 0 : 2] = v;
    else if (k.startsWith("stop")) {
      d.stops[+k.slice(4)] = v;
      this.gradient();
    } else return;
    this.changed(false);
    if (a.palette)
      this.view.querySelector(".gradient").style.background =
        "linear-gradient(to right," + a.palette.map((row) => row[d.side === 2 ? 0 : 2]).join(",") + ")";
  }
  change(e) {
    const el = e.target,
      k = el.dataset.key,
      v = el.value,
      d = this.d;
    if (!k) return;
    if (k === "device") {
      this.cancelLive();
      this.shadowRoot.querySelector(".scroll").scrollTop = 0;
      this.group = v;
      this.sign = null;
      this.refresh();
      return;
    }
    if (k === "motion" || k === "live") {
      d[k] = el.checked;
      if (k === "live" && !el.checked) this.cancelLive();
      this.render();
      return;
    }
    if (k === "master") return this.light({ brightness: Math.max(1, Math.round((+v * 255) / 100)) });
    if (k === "quickMode" || k === "quickEye" || k === "quickSpeed")
      return this.studio("tune", {
        [{ quickMode: "eyes", quickEye: "eye_level", quickSpeed: "speed" }[k]]: +v,
      });
    if (k === "keep") return this.studio("keep_eyes", el.checked);
    if (k === "eyeMode") {
      Object.assign(d.draft.records[3], { mode: +v, single: 1 });
      this.changed();
      return;
    }
    if (k === "repeat" || k === "shuffle") {
      d.list[k] = el.checked;
      d.listDirty = true;
      return;
    }
    if (k.startsWith("track")) {
      d.list.items[+k.slice(5)].name = v;
      d.listDirty = true;
      return;
    }
    if (k.endsWith("Hex")) {
      if (!/^#?[\da-f]{6}$/i.test(v)) {
        this.message("Use a six-digit RGB color", true);
        this.render();
        return;
      }
      this.setColor(k.slice(0, -3), color(v));
    }
  }
  setColor(key, value) {
    if (key === "brush") {
      this.d.brush = value;
      this.render();
      return;
    }
    this.d.draft.records[this.d.side].rgb = value;
    this.changed();
  }
  replaceOK() {
    return !this.d.dirty || confirm("Discard the current design draft?");
  }
  async click(e) {
    const target = e.target.closest("[data-act]");
    if (!target || target.disabled) return;
    const { act: k, v } = target.dataset,
      n = +v,
      d = this.d,
      a = d.draft,
      r = a.records?.[d.side],
      l = d.list;
    if (k === "menu")
      return this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
    if (k === "page") {
      d.browsing = false;
      if (v === "Studio" && !d.dirty && d.page !== "Studio" && this.current() && !this.current().idCode)
        this.initDraft();
      return this.go(v);
    }
    if (k === "power") this.cancelLive();
    if (k === "power") return this.call(this.on ? "turn_off" : "turn_on", {}, "light", "light");
    if (k === "pause") return this.call(this.a.kosmos_paused ? "turn_off" : "turn_on", {}, "pause", "switch");
    if (k === "quickPin") {
      const pin = this.pinned(v);
      if (pin) return this.studio("favorite", false, pin);
      let name = v + " · " + titleOf(v);
      if (Object.hasOwn(this.lib, name) && !this.lib[name].records?.slice(1, 3).every((r) => idOf(r) === v))
        return this.message("This design name is already in use. Save with another name in Studio.", true);
      if (
        !Object.hasOwn(this.lib, name) &&
        !(await this.call("save", { name, design: this.effectDesign(v) }))
      )
        return;
      return this.studio("favorite", true, name);
    }
    if (k === "play") return this.light({ effect: v });
    if (k === "favorite") return this.studio("favorite", !this.favs.includes(v), v);
    if (k === "stop" || k === "restore") return this.studio(k);
    if (k === "listStart") return this.studio("start", undefined, v);
    if (k === "listEdit" || k === "newList") {
      if (d.listDirty && !confirm("Discard playlist edits?")) return;
      this.setList(k === "listEdit" ? v : null);
    } else if (["up", "down", "remove", "add"].includes(k)) {
      if (k === "add") l.items.push({ name: factory[0], seconds: 60 });
      else if (k === "remove") l.items.splice(n, 1);
      else {
        const j = n + (k === "up" ? -1 : 1);
        if (l.items[j]) [l.items[n], l.items[j]] = [l.items[j], l.items[n]];
      }
      d.listDirty = true;
    } else if (k === "listSave") {
      if (
        !l.name.trim() ||
        !l.items.length ||
        l.items.some((x) => !Number.isInteger(x.seconds) || x.seconds < 1 || x.seconds > 86400)
      )
        return this.message("Name the playlist and set each duration to 1–86400 seconds.", true);
      if (Object.hasOwn(this.lists, l.name.trim()) && !confirm("Replace this playlist?")) return;
      if (
        await this.studio(
          "save_playlist",
          { items: l.items, repeat: l.repeat, shuffle: l.shuffle },
          l.name.trim(),
        )
      )
        d.listDirty = false;
    } else if (k === "listDelete") {
      if (confirm("Delete this playlist?") && (await this.studio("delete_playlist", undefined, l.name)))
        this.setList(null);
    } else if (k === "music") {
      if (this.a.kosmos_mode !== "music")
        d.beforeMusic = clone(this.current() || this.scene || this.palette || null);
      return this.studio("music", {
        pattern: d.pattern + 1,
        sensitivity: d.sensitivity ?? this.a.kosmos_sensitivity ?? 80,
      });
    } else if (k === "exitMusic") {
      const old = d.beforeMusic || this.scene || this.palette;
      if (old?.idCode?.startsWith("P")) return this.light({ effect: titleOf(old.idCode) });
      if (old?.records || old?.palette) return this.call("apply", { design: old });
      return this.call("apply", { design: blank() });
    } else if (["tag", "filter"].includes(k)) {
      d[k] = v;
    } else if (k === "pattern") {
      d.pattern = n;
      d.musicEdited = true;
    } else if (k === "bg") {
      const group = groups.find((g) => g.ids.includes(v));
      d.backgrounds[group.ids[0]] = v;
      if (/^([rs])\d+$/i.test(d.query)) d.query = v;
    } else if (k === "try") return this.call("apply", { design: this.effectDesign(v) });
    else if (k === "browse") {
      d.browsing = true;
      return this.go("Effects");
    } else if (k === "pick") {
      if (d.browsing && r) {
        choose(r, v);
        this.changed(false);
      } else {
        if (!this.replaceOK()) return;
        this.load(this.effectDesign(v));
        d.dirty = true;
      }
      d.browsing = false;
      d.tab = "Animation";
      return this.go("Studio");
    } else if (["new", "edit", "editCurrent", "load"].includes(k)) {
      if (!this.replaceOK()) return;
      if (k === "new") {
        const design = blank();
        if (this.scene) design.records[3] = this.scene.records[3];
        this.load(design);
      } else if (k === "edit") this.load(this.lib[v], v);
      else this.initDraft();
      return this.go("Studio");
    } else if (k === "delete") {
      if (confirm("Delete " + v + "?")) return this.call("delete", { name: v });
    } else if (k === "save" || k === "pin") {
      const name = d.name.trim() || (k === "pin" ? (r ? titleOf(idOf(r)) : "Wing zones") : "");
      if (!name) return this.message("Enter a design name", true);
      if (Object.hasOwn(this.lib, name) && !confirm("Replace " + name + "?")) return;
      if (await this.call("save", { name, design: clone(a) })) {
        d.name = d.originalName = name;
        d.original = clone(a);
        d.dirty = false;
        if (k === "pin") await this.studio("favorite", true, name);
      }
    } else if (k === "apply") {
      clearTimeout(this.liveTimer);
      return this.call("apply", { design: clone(a) });
    } else if (k === "revert") {
      this.load(d.original, d.originalName);
    } else if (k === "tab") {
      if (d.tab === v) return;
      if (d.tab === "Animation") d.animation = clone(a);
      else if (d.tab === "Solid") d.solidDraft = clone(a);
      else d.zoneDraft = clone(a);
      if (v === "Solid" || v === "Animation") {
        const from = d.animation || this.scene || blank();
        d.draft = clone(v === "Solid" ? d.solidDraft || from : from);
        if (r) d.draft.records[3] = clone(a.records[3]);
        if (v === "Solid") for (const row of d.draft.records.slice(1, 3)) choose(row, "S1");
      } else {
        d.draft = normalized(d.zoneDraft || this.palette || zones());
        if (v === "Gradient") {
          const values = d.draft.palette.map((row) => row[d.side === 2 ? 0 : 2]);
          d.stops = [values[0], values[7]];
          this.gradient();
          if (!d.split) this.mirror();
        }
      }
      d.tab = v;
      d.linking = false;
      d.split = d.draft.palette
        ? d.draft.palette.some((row) => row[0] !== row[2])
        : JSON.stringify(d.draft.records[1]) !== JSON.stringify(d.draft.records[2]);
      d.dirty = true;
      this.cancelLive();
    } else if (k === "split") {
      if (d.split) d.linking = !d.linking;
      else d.split = true;
    } else if (k === "link") {
      d.linking = false;
      if (n) {
        d.side = n;
        d.split = false;
        this.changed(false);
      }
    } else if (k === "side") {
      d.side = n;
      if (d.tab === "Gradient") d.stops = a.palette.map((row) => row[n === 2 ? 0 : 2]);
    } else if (k === "copy") {
      this.mirror();
      this.changed(false);
    } else if (k === "swap") {
      if (r) [a.records[1], a.records[2]] = [a.records[2], a.records[1]];
      else for (const row of a.palette) [row[0], row[2]] = [row[2], row[0]];
      this.changed(false);
    } else if (k === "type") {
      r.single = n;
      this.changed(false);
    } else if (k === "direction") {
      r.direction = n;
      this.changed(false);
    } else if (k === "setbg") {
      choose(r, v);
      this.changed(false);
    } else if (k === "swatch") return this.setColor(...v.split(":"));
    else if (["gradient", "addStop", "dropStop", "tool"].includes(k)) {
      if (k === "gradient") d.stops = v.split(",");
      else if (k === "addStop") d.stops.splice(-1, 0, blend(d.stops.at(-2), d.stops.at(-1), 0.5));
      else if (k === "dropStop") d.stops.splice(-2, 1);
      else if (d.tab === "Gradient") d.stops.reverse();
      if (d.tab === "Gradient") this.gradient();
      else {
        const colors = a.palette.map((row) => row[d.side === 2 ? 0 : 2]);
        this.setZones(
          v === "Fill"
            ? colors.fill(d.brush)
            : v === "Reverse"
              ? colors.reverse()
              : v === "Mirror"
                ? colors.map((c, i) => colors[Math.min(i, 7 - i)])
                : colors.map((c, i) => blend(c, blend(colors[i - 1] || c, colors[i + 1] || c, 0.5), 0.5)),
        );
      }
      this.changed(false);
    }
    this.render();
  }
}
if (!customElements.get(panelTag)) customElements.define(panelTag, KosmosPanel);
