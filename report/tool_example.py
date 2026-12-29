"""Figure 5: a picture of the tool with three made-up clips in it. The clips are typed in below; nothing comes from the match data.

Usage: .venv/bin/python report/tool_example.py      (needs Google Chrome; not part of the submission itself)
Writes outputs/figures/go5_tool.png from a temporary copy of tool/go_or_hold.html.
"""
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CLIPS = [{"clip": "Example 1", "gap": 9, "time": 1.5, "decision": "held", "through": "yes, her side"},
         {"clip": "Example 2", "gap": 6.5, "time": 1.1, "decision": "went", "through": "no"},
         {"clip": "Example 3", "gap": 14, "time": 1.2, "decision": "went", "through": "yes, the other side"}]
# only what the picture needs: the two cards, the count and the list. Everything else is hidden, nothing is reworded.
CROP = "main{padding:6px!important} h1,main>p,details,#logTitle,#logTitle+p,#clipForm,#clipList>p,#clips td:last-child,#log th:last-child{display:none!important} .cols{margin:0!important} #log{margin-top:12px!important} body{background:#fff!important}"
html = (ROOT / "tool/go_or_hold.html").read_text(encoding="utf-8")
html = html.replace("</head>", f"<style>{CROP}</style><script>localStorage.setItem('go-or-hold-clips', {json.dumps(json.dumps(CLIPS))})</script></head>")
with tempfile.TemporaryDirectory() as tmp:
    page, shot = Path(tmp) / "tool.html", Path(tmp) / "shot.png"
    page.write_text(html, encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2.5", "--window-size=900,1100", "--blink-settings=preferredColorScheme=1",
                    f"--user-data-dir={tmp}/profile", f"--screenshot={shot}", page.as_uri()], check=True, capture_output=True, timeout=60)
    im = Image.open(shot).convert("RGB")
im = im.crop(ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox())
im.save(ROOT / "outputs/figures/go5_tool.png", dpi=(330, 330))
print("wrote go5_tool.png", im.size)
