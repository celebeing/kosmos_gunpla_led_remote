"""Offline Chromium checks of the KOSMOS studio. No live HA or BLE calls."""

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
assets = root / "custom_components/kosmos_ble"
out = root / "local/ui"
out.mkdir(exist_ok=True, parents=True)

with sync_playwright() as runtime:
    browser = runtime.chromium.launch(
        executable_path=sys.argv[1] if len(sys.argv) > 1 else None
    )
    page = browser.new_page(viewport={"width": 1120, "height": 920})
    page.set_default_timeout(2500)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda msg: print(msg.text) if msg.type == "error" else None)
    version = json.loads((assets / "manifest.json").read_text())["version"]
    tag = "kosmos-ble-panel-" + version.replace(".", "-")
    page.set_content(f'<body style="margin:0;height:100vh"><{tag}></{tag}></body>')
    page.evaluate(
        "data=>{window.fetch=async()=>({ok:true,json:async()=>JSON.parse(data)})}",
        (assets / "previews.json").read_text(),
    )
    page.evaluate(
        """() => customElements.define("kosmos-ble-panel",class extends HTMLElement {})"""
    )
    page.route(
        "**/panel.js?*",
        lambda route: route.fulfill(
            path=assets / "panel.js",
            headers={"Access-Control-Allow-Origin": "*"},
            content_type="text/javascript",
        ),
    )
    page.add_script_tag(
        url=f"https://example.invalid/kosmos_ble/panel.js?v={version}", type="module"
    )
    page.wait_for_function("tag=>!!customElements.get(tag)", arg=tag)
    page.evaluate("""() => {
      const panel=window.panel=document.querySelector("body > :first-child");
      const calls=window.calls=[];
      const api=window.api={states:{},callService:async(...a)=>calls.push(a)};
      window.render=()=>{panel.hass=api};
      const row={single:0,mode:0,mode2:0,speed:55,brightness:100,direction:0,rgb:"#3dffc6"};
      const design=window.design={id:0,records:[row,row,row,row]};
      const solid=(rgb,mode)=>({...row,rgb,mode,single:1});
      const a=window.attrs={friendly_name:"Strike Freedom",brightness:153,effect:"Aurora",
        kosmos_designs:{Aurora:design,"Green pulse":{id:0,records:[row,solid("#59ff00",5),solid("#59ff00",5),row]},
        "Violet sky":{id:0,records:[row,solid("#ce37ff",1),solid("#ce37ff",1),row]}},
        kosmos_studio:{favorites:["Aurora","Green pulse","Violet sky"],playlists:{"Evening":{items:[{name:"Aurora",seconds:60},{name:"Green pulse",seconds:120}],repeat:true,shuffle:false}},selected:"Evening"},
        kosmos_active:105,kosmos_scene:"00"+"00000037643dffc600".repeat(4)};
      window.add=(entity_id,role,attributes={},group="one")=>{
        Object.assign(attributes,{kosmos_group:group,kosmos_role:role});
        api.states[entity_id]={entity_id,state:role==="light"?"on":"off",attributes}
      };
      add("light.model","light",a);add("switch.pause","pause");render();
    }""")
    page.wait_for_timeout(300)

    def btn(act, v=None):
        return page.locator(
            '[data-act="'
            + act
            + '"]'
            + ("" if v is None else '[data-v="' + str(v) + '"]')
        )

    def key(k):
        return page.locator('[data-key="' + k + '"]')

    def snap(name):
        page.wait_for_timeout(100)
        page.screenshot(path=out / (name + ".png"))
        assert not errors, errors

    for width, height in [(1120, 920), (390, 844)]:
        page.set_viewport_size({"width": width, "height": height})
        for tab in ["Remote", "Effects", "Studio", "Playlists", "Music"]:
            btn("page", tab).first.click()
            snap(tab + str(width))

    def click(act, v=None):
        btn(act, v).first.click()

    def last():
        return page.evaluate("calls.at(-1)")

    def size():
        return page.evaluate(
            'panel.shadowRoot.querySelector(".scroll").scrollWidth-panel.shadowRoot.querySelector(".scroll").clientWidth'
        )

    def form(act, v=None):
        page.locator('[data-act="' + act + '"]:visible').first.click()

    def change(k, value):
        key(k).evaluate(
            "(el,v)=>{el.value=v;for(let e of ['input','change'])el.dispatchEvent(new Event(e,{bubbles:true}))}",
            str(value),
        )

    def tab(t):
        click("page", t)

    tab("Studio")
    snap("StudioMobile")
    click("tab", "Zones")
    click("split")
    click("tool", "Fill")
    snap("Paint")
    assert size() <= 1
    form("apply")
    assert last()[1] == "apply"
    rows = last()[2]["design"]["palette"]
    assert rows[0][0] != rows[0][2] and all(x[1] == "#000000" for x in rows)
    click("tab", "Gradient")
    click("addStop")
    change("stop1", "#ff0000")
    click("tool", "Reverse")
    form("apply")
    assert len(last()[2]["design"]["palette"]) == 8
    click("tab", "Solid")
    change("wingHex", "#22ff00")
    form("apply")
    assert last()[2]["design"]["records"][1]["rgb"] == "#22ff00"
    form("revert")
    click("split")
    click("browse")
    key("query").fill("S25")
    click("pick", "S25")
    change("speed", 80)
    click("direction", 1)
    form("apply")
    rows = last()[2]["design"]["records"]
    assert (
        rows[2]["speed"] == 80
        and rows[2]["direction"] == 1
        and rows[2]["mode"] == 24
        and not rows[1]["single"]
    )
    click("split")
    click("link", 2)
    form("apply")
    assert last()[2]["design"]["records"][1] == last()[2]["design"]["records"][2]
    change("designName", "Long title <img src=x onerror=alert()>")
    click("save")
    assert last()[1] == "save"
    count = page.evaluate("calls.length")
    tab("Effects")
    key("query").fill("")
    click("tag", "Chase")
    snap("Browse")
    click("tag", "All")
    click("filter", "S")
    click("bg", "S16")
    click("quickPin", "S16")
    assert last()[2]["action"] == "favorite"
    click("try", "S16")
    assert last()[2]["design"]["records"][1]["mode"] == 15
    tab("Playlists")
    click("add")
    click("up", 2)
    change("duration0", 25)
    change("playlistName", "Test sequence")
    click("listSave")
    assert last()[2]["value"]["items"][0]["seconds"] == 25
    click("listStart", "Evening")
    assert last()[2]["action"] == "start"
    tab("Music")
    click("pattern", 4)
    change("sensitivity", 70)
    click("music")
    assert last()[2]["value"] == {"pattern": 5, "sensitivity": 70}
    tab("Remote")
    change("master", 50)
    assert last()[2]["brightness"] == 128
    change("quickEye", 31)
    assert last()[2]["value"] == {"eye_level": 31}
    click("pause")
    assert last() == ["switch", "turn_on", {"entity_id": "switch.pause"}]
    click("play", "Wing Deployment")
    assert last()[2]["effect"] == "Wing Deployment"
    page.evaluate("""() => {
      add("light.second","light",{friendly_name:"Another controller with a very long title"},"two");
      attrs.kosmos_designs['Unusually long <i> design with / symbols'] = design;
      render()
    }""")
    tab("Studio")
    key("live").check()
    change("brightness", 32)
    count = page.evaluate("calls.length")
    page.evaluate("""()=>{api.states["light.model"].state="unavailable";render()}""")
    page.wait_for_timeout(1100)
    assert page.evaluate("calls.length") == count
    assert key("brightness").input_value() == "32"
    snap("Offline")
    key("device").select_option("two")
    click("power")
    assert last()[2]["entity_id"] == "light.second"
    key("device").select_option("one")
    assert key("brightness").input_value() == "32"
    page.evaluate("""()=>{api.states["light.model"].state="on";render()}""")
    tab("Remote")
    page.set_viewport_size({"width": 320, "height": 700})
    for t in ["Remote", "Studio", "Music", "Effects", "Playlists"]:
        tab(t)
        assert size() <= 1, (t, size())
    assert not errors, errors
    print(
        "Studio, controls, playlist, two devices, drafts, offline guards and mobile widths OK"
    )
    tab("Studio")
    count = page.evaluate("calls.length")
    key("live").check()
    for x in [30, 40, 58]:
        change("brightness", x)
    page.wait_for_timeout(1350)
    assert page.evaluate("calls.length") == count + 1
    assert last()[2]["design"]["records"][1]["brightness"] == 58
    change("brightness", 20)
    tab("Remote")
    page.wait_for_timeout(1100)
    assert page.evaluate("calls.length") == count + 1
    page.evaluate("""()=>{api.callService=async()=>{throw new Error('BLE timeout')}}""")
    click("power")
    assert "BLE timeout" in page.locator("#toast").inner_text()
    page.evaluate(
        """()=>{api.states["light.model"].attributes={};api.states["light.model"].state="unavailable";render()}"""
    )
    assert btn("power").is_disabled()
    assert page.evaluate("panel.group") == "one"
    assert not errors, errors
    print(
        "Debounced live preview, cancellation, service failure and unavailable HA identity OK"
    )
    page.evaluate("""() => {
      add("sensor.connection","connection",{kosmos_light:"light.model"});
      panel.group=null;panel.s=null;panel.sign=null;panel.last.clear();render()
    }""")
    assert page.evaluate('panel.groups.has("one")')
    key("device").select_option("one")
    assert btn("power").is_disabled()
    assert not errors, errors
    browser.close()
