"""Build the anonymous PDF and the submission ZIP, and refuse to finish if either breaks a rule.

Usage: .venv/bin/python report/package.py      (needs pandoc and xelatex; not part of the submission itself)
Writes submission/csas2027.zip.
"""
import json
import re
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPORT, OUT = ROOT / "report", ROOT / "submission"
OUT.mkdir(exist_ok=True)
CODE = """README.md analysis_plan.md next_test.md corrections.md matches_used.json requirements.txt .env.example csas/__init__.py csas/config.py csas/api.py csas/load.py
csas/tracking.py csas/approach.py csas/outcomes.py csas/measure.py csas/effects.py csas/routes.py scripts/_path.py scripts/00_list_editions.py
scripts/01_download.py scripts/02_build_tables.py scripts/06_go_hold.py scripts/07_teams.py scripts/08_go_figures.py
scripts/09_after_the_fact.py scripts/10_new_matches.py scripts/11_details.py
scripts/12_review.py review_plan.md review_results.md tests/test_outcomes.py tests/test_go_hold.py tool/go_or_hold.html""".split()

pdf = OUT / "report.pdf"


def build(target, *extra):
    subprocess.run(["pandoc", "report.md", "-o", str(target), "--pdf-engine=xelatex", "--resource-path=.:../outputs/figures",
                    "-H", "header.tex", "--shift-heading-level-by=-1", "--number-sections", *extra], cwd=REPORT, check=True)


build(pdf)
# Justified lines get squeezed until words run together when read back, so count from a left-aligned copy.
# Figure 2's sideways label is read as loose letters, so the count runs slightly high and can differ by about 13 between builds.
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / "ragged.tex").write_text(r"\AtBeginDocument{\raggedright}")
    build(Path(tmp) / "count.pdf", "-H", str(Path(tmp) / "ragged.tex"))
    text = subprocess.run(["gs", "-q", "-sDEVICE=txtwrite", "-o", "-", str(Path(tmp) / "count.pdf")], capture_output=True,
                          text=True, errors="replace", check=True).stdout
words = len(re.findall(r"[A-Za-z0-9][\w.,%'’/-]*", text))   # everything on the page: captions, tables, references
glued = [w for w in text.split() if len(w) > 25]

secrets = [l.split("=", 1)[1].strip().strip('"') for l in (ROOT / ".env").read_text().splitlines() if "=" in l]
banned = [s for s in secrets if s] + ["palash", "pawar", "utexas", "/Users/", "texas", "longhorn", "claude", "anthropic"]
problems = [f"report has {words} words, the limit is 3000"] if words > 3000 else []
problems += [f"words run together when read back, so the count is too low: {glued[:3]}"] if glued else []
sources = {f"code/{f}": (ROOT / f).read_bytes() for f in CODE} | {"report.pdf": pdf.read_bytes()}
for name, blob in sources.items():
    if name == "report.pdf":   # metadata hides in compressed streams
        blob += b"".join(zlib.decompressobj().decompress(x) for x in re.findall(rb"stream\r?\n(x.*?)endstream", blob, re.S))
        pdf_all = blob
    body = blob.decode("utf-8", "ignore") + (text if name == "report.pdf" else "")
    problems += [f"{name} contains a banned string (#{i})" for i, b in enumerate(banned) if b.lower() in body.lower()]
    if name.endswith((".csv", ".parquet", ".jsonl")) or name.endswith("/.env"):
        problems.append(f"{name} must not be submitted")
if re.search(rb"/Author\s*[(<]\s*[^)>\s]", pdf_all):
    problems.append("the PDF has an author in its metadata")
curve = pd.read_csv(ROOT / "outputs/tables/review_curve.csv").query("controls == 'planned'").set_index(["league", "short"]).sort_index()
for league, points in json.loads(re.search(r'id="curve">(.*?)</script>', (ROOT / "tool/go_or_hold.html").read_text(), re.S)[1]).items():
    if any(abs(a - b) > 0.051 for short, *said in points for a, b in zip(said, curve.loc[(league, short), ["effect", "low", "high"]])):
        problems.append(f"the tool's {league} curve doesn't match review_curve.csv")

# every estimate quoted in the report, rebuilt from the tables
num = lambda v: f"{v:+.1f}".replace("-", "−")
span = lambda r: f"[{num(r['low'])}, {num(r['high'])}]"
tests = pd.read_csv(ROOT / "outputs/tables/go_tests.csv").set_index(["test", "split"])
review = {n: pd.read_csv(ROOT / f"outputs/tables/review_{n}.csv").set_index(["check", "league"]) for n in ("definitions", "danger", "followups", "routes", "teammates", "players")}


def planned(test, split, e="effect", se="se"):
    r = tests.loc[(test, split)]
    return {"effect": r[e], "low": r[e] - 1.96 * r[se], "high": r[e] + 1.96 * r[se]}


rows = {"Adjusted (main result)": lambda l, s: planned("H1 in reach: played through", s),
        "Boosted trees": lambda l, s: planned("H1 in reach: played through", s, "doubly_robust", "dr_se"),
        "Out of reach": lambda l, s: planned("H2 out of reach: played through", s),
        "Shot against, defending third": lambda l, s: planned("H3 own third, in reach: shot against", s),
        "Ground gained before the pass": lambda l, s: planned("Falsification 1: ground gained before the pass", s),
        "Too far away to arrive": lambda l, s: planned("Falsification 2: too far away, played through", s),
        "Stricter version": lambda l, s: review["definitions"].loc[("RULE: set, possible, movement controls", l)],
        "Same defender, same receiver": lambda l, s: review["players"].loc[("main result: same defender, same receiver", l)],
        "Could get within 3 m": lambda l, s: review["danger"].loc[("3 m or less: planned", l)]}
quotes = [f"{name} & " + " & ".join(f"{num(r['effect'])} & {span(r)}" for r in (get("NWSL", "NWSL held out"), get("WSL", "WSL"))) for name, get in rows.items()]
other, late = review["followups"].loc[("D1 through on the other side: planned", "Both")], review["followups"].loc[("D3 3 to 6 m short, through within 3 s: planned", "Both")]
her, strict = review["followups"].loc[("D1 through on her side: planned", "Both")], review["followups"].xs("D4 3 m or less, through within 5 s: strict")
held = pd.read_csv(ROOT / "outputs/tables/review_side_rates.csv").set_index("side")["held"]
far = pd.read_csv(ROOT / "outputs/tables/review_contrast.csv").set_index(["controls", "check", "league"]).loc[("planned", "close minus too far away", "Both")]
cut, pace = pd.read_csv(ROOT / "outputs/tables/review_cutoff.csv").iloc[0], pd.read_csv(ROOT / "outputs/tables/review_pace.csv").set_index(["band", "go"]).loc[("3 m or less", True)]
quotes += [f"other barely moved ({num(other['effect'])} {span(other)})", f"({num(late['effect'])} points {span(late)})",
           f"her side dropped by {-her['effect']:.1f} points [{-her['high']:.1f}, {-her['low']:.1f}]", f"({num(strict.loc['NWSL', 'effect'])} and {num(strict.loc['WSL', 'effect'])})",
           f"from {num(cut['low'])} meters (arriving early) to {cut['high']:.1f}.",
           f"left the drop at {-review['danger'].loc[('her side: movement and danger in her lane', 'Both'), 'effect']:.1f} points", f"about {pace['speed']:.1f} m/s",
           f"typically {pace['left_m']:.0f} meters away", f"about {held['her']:.0f} were played through on the defender's own side and {held['other']:.0f} on the other",
           f"({num(far['effect'])} points {span(far)})", f"similar gap ({num(review['definitions'].loc[('Travel time predicted at release', 'Both'), 'effect'])})"]
by_second = pd.read_csv(ROOT / "outputs/tables/review_time.csv").set_index(["check", "league", "seconds"])
alone, ten = by_second.loc[("3 to 6 m", "Both", 5)], [by_second.loc[(g, "Both", 10), "effect"] for g in ("close, 3 m or less", "too far away")]
same, early = review["players"].loc[("main result: same defender, same receiver", "Both")], review["players"].loc[("too far away: through before she could arrive at 5 m/s", "Both")]
slow = review["players"].xs("too far away: through before she could arrive at 3 m/s")
choices = pd.read_csv(ROOT / "outputs/tables/review_choices.csv").groupby("league")
versions, below, whole = choices.size(), choices["effect"].apply(lambda e: (e < 0).sum()), choices["high"].apply(lambda h: (h < 0).sum())
apart = pd.read_csv(ROOT / "outputs/tables/review_balance.csv").set_index(["group", "control"]).loc[("main", "toward_aim"), "raw"]
quotes += [f"shows no gap ({num(alone['effect'])} {span(alone)})", f"by {apart:.1f} standard deviations",
           f"only with themselves gives {num(same['effect'])} {span(same)}", f"doesn't explain it ({num(review['players'].loc[('too far away: position', 'WSL'), 'effect'])})",
           f"no sign of a gap ({num(early['effect'])} {span(early)})", f"on only {early['hold_rate']:.0f}% of holds", f"with the WSL at {num(slow.loc['WSL', 'effect'])} {span(slow.loc['WSL'])}",
           f"nearly arrive ({num(ten[0])}) or was too far away ({num(ten[1])})", f"3-meter result {versions['Both']:,} ways", f"whole interval in {whole['Both']:,}.",
           f"was below zero in {whole['NWSL']:,}."]
problems += [] if below["Both"] == versions["Both"] else ["the combined 3-meter gap wasn't below zero every time"]
problems += [] if slow.loc["NWSL", "effect"] > 0 > slow.loc["WSL", "effect"] else ["the leagues don't point opposite ways at 3 m/s"]
position = [review["players"].loc[(f"main result: {k}", "Both"), "effect"] for k in ("planned", "position")]
problems += [] if abs(position[0] - position[1]) < 0.1 else ["position does change the main result"]
raw = [tests.loc[("H1 in reach: played through", s)] for s in ("NWSL held out", "WSL", "All held out")]
quotes += [f"Raw, no adjustment & {num(raw[0]['raw'])} & & {num(raw[1]['raw'])} & ", f"by {-raw[0]['effect']:.1f} percentage points in the NWSL and {-raw[1]['effect']:.1f} in the WSL, from {raw[2]['hold_rate']:.0f}%",
           f"from −4.1 to {num(raw[2]['effect'])}. The definitions", f"n {raw[2]['n']:,.0f} passes from {raw[2]['matches']:.0f} NWSL"]
said = re.sub(r"\\textbf{([^}]*)}", r"\1", (REPORT / "report.md").read_text())
problems += [f"the report doesn't say what the tables say: {q}" for q in quotes if q not in said]
if problems:
    sys.exit("NOT PACKAGED:\n  " + "\n  ".join(problems))

target = OUT / "csas2027.zip"
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
    for name, blob in sources.items():
        z.writestr(zipfile.ZipInfo(f"csas2027/{name}", (2027, 1, 1, 0, 0, 0)), blob, zipfile.ZIP_DEFLATED)
print(f"{words} words, {len(sources)} files, {target.stat().st_size / 1e6:.1f} MB\n{target}")
