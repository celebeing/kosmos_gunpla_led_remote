"""Bundle the real panel and measured strips with a local, simulated HA host."""

from pathlib import Path

root = Path(__file__).resolve().parents[1]
src = root / "custom_components/kosmos_ble"
panel = (src / "panel.js").read_text()
demo = Path(__file__).with_name("demo.js").read_text()
samples = (src / "previews.json").read_text()
html = f"""<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KOSMOS · Offline studio</title>
<body style="margin:0;height:100dvh;background:#0b0f16">
<kosmos-ble-panel></kosmos-ble-panel>
<script type="module">
const fetch=async()=>({{ok:true,json:async()=>({samples})}});
{panel}
{demo}
</script>
"""
output = root / "local/ui/KOSMOS.html"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(html)
