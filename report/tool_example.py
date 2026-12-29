"""Figure 5: a picture of the tool with three made-up clips in it. The clips are typed in below; nothing comes from the match data.

Usage: .venv/bin/python report/tool_example.py      (needs Google Chrome; not part of the submission itself)
Writes outputs/figures/go5_tool.png from a temporary copy of tool/go_or_hold.html, and the words in it to go5_tool.txt so package.py can count them.
"""
import html as entities
import json
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CLIPS = [{"clip": "Example 1", "gap": 9, "time": 1.5, "decision": "held", "through": "yes, her side"},
         {"clip": "Example 2", "gap": 6.5, "time": 1.1, "decision": "went", "through": "no"},
         {"clip": "Example 3", "gap": 14, "time": 1.2, "decision": "went", "through": "yes, the other side"}]
# only what the picture needs: the two cards and the list. Everything else is hidden, nothing is reworded.
CROP = "main{padding:6px!important} h1,main>p,details,#logTitle,#logTitle+p,#why,#clipForm,#tally,#clipList>p,#clips td:last-child,#log th:last-child{display:none!important} .cols{margin:0!important;grid-template-columns:1fr 1.25fr!important} #log table{margin-top:0} #log{margin-top:12px!important} body{background:#fff!important}"
html = (ROOT / "tool/go_or_hold.html").read_text(encoding="utf-8")
html = html.replace("</head>", f"<style>{CROP}</style><script>localStorage.setItem('go-or-hold-clips', {json.dumps(json.dumps(CLIPS))})</script></head>")
SEEN = "<script>document.body.dataset.seen = [...document.querySelectorAll('main *')].filter(e => e.getClientRects().length).flatMap(e => [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.data.trim())).filter(Boolean).join(' ')</script></body>"
html = html.replace("</body>", SEEN)
assert SEEN in html
with tempfile.TemporaryDirectory() as tmp:
    page, shot = Path(tmp) / "tool.html", Path(tmp) / "shot.png"
    page.write_text(html, encoding="utf-8")
    look = [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2.5", "--window-size=900,1100", "--blink-settings=preferredColorScheme=1", f"--user-data-dir={tmp}/profile"]
    subprocess.run([*look, f"--screenshot={shot}", page.as_uri()], check=True, capture_output=True, timeout=60)
    dom = subprocess.run([*look, "--dump-dom", page.as_uri()], check=True, capture_output=True, timeout=60).stdout.decode("utf-8")
    im = Image.open(shot).convert("RGB")
im = im.crop(ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox())
im.save(ROOT / "outputs/figures/go5_tool.png", dpi=(330, 330))
words = entities.unescape(re.search(r'data-seen="([^"]*)"', dom)[1])
(ROOT / "outputs/figures/go5_tool.txt").write_text(words, encoding="utf-8")
print("wrote go5_tool.png", im.size, len(words.split()), "words")
