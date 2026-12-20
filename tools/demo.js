const panel = document.querySelector("kosmos-ble-panel");
const a = {
  friendly_name: "Offline demo · Strike Freedom",
  kosmos_group: "demo",
  kosmos_role: "light",
  brightness: 153,
  kosmos_active: 105,
  kosmos_paused: false,
  kosmos_designs: {
    Aurora: designFor("R1"),
    "Green pulse": designFor("S6"),
    "Violet sky": designFor("S2"),
    Lagoon: zones(),
  },
  kosmos_studio: {
    favorites: ["Aurora", "Green pulse", "Violet sky"],
    playlists: {
      Evening: {
        items: [
          { name: "Aurora", seconds: 5 },
          { name: "Green pulse", seconds: 8 },
          { name: "Violet sky", seconds: 6 },
        ],
        repeat: true,
        shuffle: false,
      },
    },
    selected: "Evening",
  },
};
for (let i of [1, 2]) {
  a.kosmos_designs["Green pulse"].records[i].rgb = "#5ae51a";
  a.kosmos_designs["Violet sky"].records[i].rgb = "#be41ff";
}
let playing,
  timeout,
  seq = [];
const lib = a.kosmos_designs,
  st = a.kosmos_studio;
const lamp = { state: "on", attributes: a, entity_id: "light.demo" };
const api = {
  states: {
    "light.demo": lamp,
    "switch.demo": {
      attributes: { kosmos_group: "demo", kosmos_role: "pause" },
      state: "off",
      entity_id: "switch.demo",
    },
  },
  callService: async (dom, service, p) => {
    if (dom === "switch") {
      a.kosmos_paused = service === "turn_on";
      if (a.kosmos_paused) clearTimeout(timeout);
      else if (a.kosmos_position != null) schedule();
    }
    if (dom === "light") {
      if (service === "turn_off") {
        stopList();
        lamp.state = "off";
      } else {
        lamp.state = "on";
        if (p.brightness) a.brightness = p.brightness;
        if (p.effect) {
          stopList();
          play(lib[p.effect], p.effect);
        }
      }
    }
    if (service === "apply") {
      stopList();
      play(p.design);
    }
    if (service === "save") {
      lib[p.name] = p.design;
      if (a.effect === p.name) a.effect = null;
    }
    if (service === "delete") {
      if (Object.values(st.playlists).some((l) => l.items.some((r) => r.name === p.name)))
        throw Error("Remove this design from playlists first");
      delete lib[p.name];
      st.favorites = st.favorites.filter((n) => n !== p.name);
    }
    if (service === "studio") {
      const { action, name, value } = p;
      if (action === "favorite") {
        st.favorites = st.favorites.filter((x) => x !== name);
        if (value) st.favorites.push(name);
      }
      if (action === "keep_eyes") st.keep_eyes = value;
      if (action === "tune" && playing?.records) {
        const r = playing.records;
        if (value.speed) r[1].speed = r[2].speed = value.speed;
        if (value.eye_level) r[3].brightness = value.eye_level;
        if (value.eyes != null) r[3].mode = value.eyes;
        a.effect = null;
        publish();
      }
      if (action === "music") {
        stopList();
        a.kosmos_mode = "music";
        a.kosmos_music = value.pattern;
        a.kosmos_sensitivity = value.sensitivity;
        a.effect = null;
        a.kosmos_active = 102;
      }
      if (action === "save_playlist") {
        stopList();
        st.playlists[name] = value;
        st.selected = name;
      }
      if (action === "delete_playlist") {
        stopList();
        delete st.playlists[name];
        st.selected = null;
      }
      if (action === "start") {
        stopList();
        st.selected = name;
        advance();
      }
      if (action === "stop") stopList();
    }
    panel.hass = api;
  },
};
function publish() {
  if (playing?.records) {
    const b = (n) => n.toString(16).padStart(2, "0");
    a.kosmos_scene =
      b(playing.id) +
      playing.records
        .map(
          (r) =>
            [r.single, r.mode, r.direction, r.speed, r.brightness].map(b).join("") +
            color(r.rgb).slice(1) +
            b(r.mode2),
        )
        .join("");
  } else if (playing?.palette)
    a.kosmos_palette = playing.palette
      .flat()
      .map((c) => color(c).slice(1))
      .join("");
}
function play(design, name) {
  const eye = playing?.records?.[3];
  playing = design ? clone(design) : null;
  if (st.keep_eyes && eye && playing?.records) playing.records[3] = eye;
  lamp.state = "on";
  a.kosmos_mode = "scene";
  a.kosmos_paused = false;
  a.effect = name;
  a.kosmos_active = playing?.records ? 105 : playing?.palette ? 103 : 104;
  publish();
}
function stopList() {
  clearTimeout(timeout);
  seq = [];
  a.kosmos_position = null;
}
function schedule() {
  timeout = setTimeout(advance, 1000 * st.playlists[st.selected].items[a.kosmos_position].seconds);
}
function advance() {
  const l = st.playlists[st.selected];
  if (!seq.length) {
    if (a.kosmos_position != null && !l.repeat) {
      stopList();
      panel.hass = api;
      return;
    }
    seq = l.items.map((_, i) => i);
    if (l.shuffle) seq.sort(() => Math.random() - 0.5);
  }
  a.kosmos_position = seq.shift();
  const name = l.items[a.kosmos_position].name;
  play(lib[name], name);
  schedule();
  panel.hass = api;
}
play(lib.Aurora, "Aurora");
panel.hass = api;
