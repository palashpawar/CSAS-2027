"""Figure 5: a picture of the tool with three made-up clips in it. The clips are typed in below; nothing comes from the match data.

Usage: .venv/bin/python report/tool_example.py      (needs Chrome or Chromium; not part of the submission itself)
If the browser isn't found, set CHROME_PATH to its program file.
Writes outputs/figures/go5_tool.png from a temporary copy of tool/go_or_hold.html, and the words in it to go5_tool.txt so package.py can count them.
"""
import html as entities
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
# where Chrome and Chromium usually are: full paths on a Mac and Windows, commands on Linux
BROWSERS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    *(f"{os.environ[folder]}/{name}/Application/chrome.exe"
      for folder in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") if folder in os.environ
      for name in ("Google/Chrome", "Chromium")),
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
]


def find_browser() -> str:
    """CHROME_PATH if it's set, otherwise the first browser on the list that is installed."""
    chosen = os.environ.get("CHROME_PATH")
    for browser in [chosen] if chosen else BROWSERS:
        if found := shutil.which(browser):
            return found
    if chosen:
        sys.exit(f"CHROME_PATH is {chosen}, but no program was found there.")
    sys.exit("Chrome or Chromium wasn't found. Install one, or set CHROME_PATH to its program file.")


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
(ROOT / "outputs/figures").mkdir(parents=True, exist_ok=True)
# inside outputs/ because Ubuntu's Chromium can't use /tmp; Windows can hold on to the browser's files
with tempfile.TemporaryDirectory(dir=ROOT / "outputs", ignore_cleanup_errors=True) as tmp:
    page, shot = Path(tmp) / "tool.html", Path(tmp) / "shot.png"
    page.write_text(html, encoding="utf-8")
    look = [find_browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2.5", "--window-size=900,1100", "--blink-settings=preferredColorScheme=1", f"--user-data-dir={tmp}/profile"]
    subprocess.run([*look, f"--screenshot={shot}", page.as_uri()], check=True, capture_output=True, timeout=60)
    dom = subprocess.run([*look, "--dump-dom", page.as_uri()], check=True, capture_output=True, timeout=60).stdout.decode("utf-8")
    im = Image.open(shot).convert("RGB")
im = im.crop(ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox())
im.save(ROOT / "outputs/figures/go5_tool.png", dpi=(330, 330))
words = entities.unescape(re.search(r'data-seen="([^"]*)"', dom)[1])
(ROOT / "outputs/figures/go5_tool.txt").write_text(words, encoding="utf-8")
print("wrote go5_tool.png", im.size, len(words.split()), "words")
