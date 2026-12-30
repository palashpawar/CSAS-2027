"""Build the anonymous PDF and the submission ZIP, and refuse to finish if either breaks a rule.

Usage: .venv/bin/python report/package.py   (needs pandoc, xelatex and Ghostscript; not in the ZIP
itself)
Writes submission/report.pdf and submission/csas2027.zip, and the PNG figures in report/figures that
GitHub shows.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPORT, SUBMISSION = ROOT / "report", ROOT / "submission"
TABLES, FIGURES = ROOT / "outputs/tables", ROOT / "outputs/figures"
PDF, ZIP = SUBMISSION / "report.pdf", SUBMISSION / "csas2027.zip"
WORD_LIMIT = 3000
# The figures as printed, from outputs/figures, and their width on the page in percent.
PRINTED = {
    "go1_decision.pdf": 98,
    "go2_checks.pdf": 77,
    "go3_distance.pdf": 98,
    "go4_side.pdf": 84,
    "go5_tool.png": 98,
}
CODE = """
README.md requirements.txt .env.example matches_used.json
analysis_plan.md review_plan.md review_results.md corrections.md next_test.md
csas/__init__.py csas/config.py csas/api.py csas/load.py csas/matches.py csas/tracking.py
csas/approach.py csas/outcomes.py csas/routes.py csas/details.py csas/measure.py
csas/decisions.py csas/effects.py
csas/review/__init__.py csas/review/common.py csas/review/resampling.py csas/review/definitions.py
csas/review/distance.py csas/review/team.py csas/review/cost.py csas/review/followups.py
csas/review/players.py
scripts/_path.py scripts/00_list_editions.py scripts/01_download.py scripts/02_build_tables.py
scripts/06_go_hold.py scripts/07_teams.py scripts/08_go_figures.py scripts/09_after_the_fact.py
scripts/10_new_matches.py scripts/11_details.py scripts/12_review.py
tests/test_outcomes.py tests/test_go_hold.py tool/go_or_hold.html
""".split()
NAMES = ["palash", "pawar", "utexas", "/Users/", "texas", "longhorn", "claude", "anthropic"]


def preview(figure: str) -> str:
    """Where report.md finds the PNG copy of a figure."""
    return f"figures/{Path(figure).stem}.png"


def write_previews() -> None:
    """PNG copies of the figures, because GitHub can't show a PDF inside a page."""
    (REPORT / "figures").mkdir(exist_ok=True)
    for figure in PRINTED:
        original, copy = FIGURES / figure, REPORT / preview(figure)
        if original.suffix == ".png":
            shutil.copyfile(original, copy)
            continue
        command = ["gs", "-q", "-sDEVICE=png16m", "-r300", "-dTextAlphaBits=4"]
        command += ["-dGraphicsAlphaBits=4", "-o", str(copy), str(original)]
        subprocess.run(command, check=True)


def report_for_print() -> str:
    """report.md as the PDF needs it: the original figures at their printed widths, and what GitHub
    can't show, which report.md keeps in <!-- PDF ... --> comments. The Markdown tables go."""
    text = (REPORT / "report.md").read_text(encoding="utf-8")
    for number, (figure, width) in enumerate(PRINTED.items(), 1):
        shown = rf"!\[.*\]\({preview(figure)}\)\n\n\*\*Figure {number}\.\*\* (.+)"
        printed = rf"![\1]({figure}){{width={width}%}}"
        text, found = re.subn(shown, printed, text)
        if found != 1:
            sys.exit(f"report.md should show {preview(figure)} once, with its caption below")
    text = re.sub(r"\*\*Table \d\.\*\* .+\n\n(\|.+\n)+\n", "", text)
    return re.sub(r"<!-- PDF\s(.*?)\s-->", r"\1", text, flags=re.S)


def build_pdf(target: Path, *options: str) -> None:
    command = ["pandoc", "--from=markdown", "-o", str(target), "--pdf-engine=xelatex"]
    command += ["--resource-path=.:../outputs/figures", "-H", "header.tex"]
    command += ["--shift-heading-level-by=-1", "--number-sections", *options]
    subprocess.run(command, cwd=REPORT, check=True, input=report_for_print().encode("utf-8"))


def text_of_report() -> str:
    """Everything on the pages. Read from a left-aligned copy, because justified lines get squeezed
    until words run together when read back."""
    with tempfile.TemporaryDirectory() as folder:
        ragged, copy = Path(folder) / "ragged.tex", Path(folder) / "count.pdf"
        ragged.write_text(r"\AtBeginDocument{\raggedright}", encoding="utf-8")
        build_pdf(copy, "-H", str(ragged))
        command = ["gs", "-q", "-sDEVICE=txtwrite", "-o", "-", str(copy)]
        return subprocess.run(command, capture_output=True, check=True).stdout.decode(
            "utf-8", "replace"
        )


def count_words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][\w.,%'’/-]*", text))


def length_problems(text: str, words: int) -> list[str]:
    problems = []
    if words > WORD_LIMIT:
        problems.append(f"the report has {words} words, the limit is {WORD_LIMIT}")
    glued = [word for word in text.split() if len(word) > 25]
    if glued:
        problems.append(f"words run together when read back, so the count is too low: {glued[:3]}")
    return problems


def with_hidden_text(pdf: bytes) -> bytes:
    """The PDF plus its compressed streams, where metadata can hide."""
    streams = re.findall(rb"stream\r?\n(x.*?)endstream", pdf, re.S)
    return pdf + b"".join(zlib.decompressobj().decompress(stream) for stream in streams)


def leaks(files: dict[str, bytes], report_text: str) -> list[str]:
    """Names, logins, match data or an author in anything that would be submitted."""
    lines = (ROOT / ".env").read_text(encoding="utf-8").splitlines()
    logins = [line.split("=", 1)[1].strip().strip('"') for line in lines if "=" in line]
    banned = [login for login in logins if login] + NAMES
    pdf = with_hidden_text(files["report.pdf"])
    problems = []
    for name, content in files.items():
        if name.endswith((".csv", ".parquet", ".jsonl", ".gz", "/.env")):
            problems.append(f"{name} must not be submitted")
        content = pdf + report_text.encode() if name == "report.pdf" else content
        content = content.decode("utf-8", "ignore").lower()
        for number, text in enumerate(banned):  # never print the text itself, it may be a login
            if text.lower() in content:
                problems.append(f"{name} contains banned text (#{number})")
    if re.search(rb"/Author\s*[(<]\s*[^)>\s]", pdf):
        problems.append("the PDF has an author in its metadata")
    return problems


def tool_problems() -> list[str]:
    """The curve typed into the tool has to match the table it came from."""
    table = pd.read_csv(TABLES / "review_curve.csv").query("controls == 'planned'")
    table = table.set_index(["league", "short"]).sort_index()[["effect", "low", "high"]]
    page = (ROOT / "tool/go_or_hold.html").read_text(encoding="utf-8")
    curves = json.loads(re.search(r'id="curve">(.*?)</script>', page, re.S)[1])
    problems = []
    for league, points in curves.items():
        misses = [abs(table.loc[(league, short)] - shown).max() for short, *shown in points]
        if max(misses) > 0.051:  # the tool shows one decimal
            problems.append(f"the tool's {league} curve doesn't match review_curve.csv")
    return problems


def number(value: float) -> str:
    return f"{value:+.1f}".replace("-", "−")


def span(row) -> str:
    return f"[{number(row['low'])}, {number(row['high'])}]"


def estimate(row) -> str:
    return f"{number(row['effect'])} {span(row)}"


def quotes() -> tuple[list[str], list[str]]:
    """Every estimate the report quotes, worded as in the report but rebuilt from the tables. Also
    returns claims that no longer hold."""

    def read(name: str, *index: str) -> pd.DataFrame:
        return pd.read_csv(TABLES / f"{name}.csv").set_index(list(index))

    def review(name: str) -> pd.DataFrame:
        return read(f"review_{name}", "check", "league")

    def planned(test: str, split: str, column: str = "effect", se: str = "se") -> dict:
        row = tests.loc[(test, split)]
        margin = 1.96 * row[se]
        return {"effect": row[column], "low": row[column] - margin, "high": row[column] + margin}

    tests = read("go_tests", "test", "split")
    definitions, followups = review("definitions"), review("followups")
    danger, players = review("danger"), review("players")
    main, far = "H1 in reach: played through", "Falsification 2: too far away, played through"
    leagues = (("NWSL", "NWSL held out"), ("WSL", "WSL"))

    # Table 1
    table_rows = {
        "Adjusted (main result)": [planned(main, split) for _, split in leagues],
        "Boosted trees": [planned(main, split, "doubly_robust", "dr_se") for _, split in leagues],
        "Out of reach": [planned("H2 out of reach: played through", split) for _, split in leagues],
        "Shot against, defending third": [
            planned("H3 own third, in reach: shot against", split) for _, split in leagues
        ],
        "Ground gained before the pass": [
            planned("Falsification 1: ground gained before the pass", split) for _, split in leagues
        ],
        "Too far away to arrive": [planned(far, split) for _, split in leagues],
        "Stricter version": [
            definitions.loc[("RULE: set, possible, movement controls", league)]
            for league, _ in leagues
        ],
        "Could get within 3 m": [
            danger.loc[("3 m or less: planned", league)] for league, _ in leagues
        ],
    }
    phrases = [
        f"{label} & " + " & ".join(f"{number(row['effect'])} & {span(row)}" for row in rows)
        for label, rows in table_rows.items()
    ]
    nwsl, wsl, both = (
        tests.loc[(main, split)] for split in ("NWSL held out", "WSL", "All held out")
    )
    phrases += [
        f"Raw, no adjustment & {number(nwsl['raw'])} & & {number(wsl['raw'])} & ",
        f"Passes in reach & {nwsl['n']:,.0f} & & {wsl['n']:,.0f} & ",
        f"{-nwsl['effect']:.1f} percentage points less often in the NWSL and "
        f"{-wsl['effect']:.1f} points less often in the WSL",
        f"the attack played through {both['hold_rate']:.0f}\\% of the time",
        f"from −4.1 to {number(both['effect'])}",
        f"on {both['n']:,.0f} passes from {both['matches']:.0f} NWSL",
        f"show a gap of {estimate(planned(far, 'WSL'))}",
    ]

    # Sides, timing and distance
    her = followups.loc[("D1 through on her side: planned", "Both")]
    other = followups.loc[("D1 through on the other side: planned", "Both")]
    late = followups.loc[("D3 3 to 6 m short, through within 3 s: planned", "Both")]
    strict = followups.xs("D4 3 m or less, through within 5 s: strict")["effect"]
    contrast = read("review_contrast", "controls", "check", "league")
    contrast = contrast.loc[("planned", "close minus too far away", "Both")]
    by_second = read("review_time", "check", "league", "seconds")
    middle = by_second.loc[("3 to 6 m", "Both", 5)]
    close_at_ten, far_at_ten = (
        by_second.loc[(group, "Both", 10), "effect"]
        for group in ("close, 3 m or less", "too far away")
    )
    cutoff = pd.read_csv(TABLES / "review_cutoff.csv").iloc[0]
    pace = read("review_pace", "band", "go").loc[("3 m or less", True)]
    phrases += [
        f"other barely moved ({estimate(other)})",
        f"({number(late['effect'])} points {span(late)})",
        f"her side dropped by {-her['effect']:.1f} points [{-her['high']:.1f}, {-her['low']:.1f}]",
        f"({number(strict['NWSL'])} and {number(strict['WSL'])})",
        f"best cut-off ran from {cutoff['low']:.1f} to {cutoff['high']:.1f} meters short.",
        f"about {pace['speed']:.1f} m/s",
        f"typically {pace['left_m']:.0f} meters away",
        f"({number(contrast['effect'])} points {span(contrast)})",
        f"there is no gap over five seconds ({estimate(middle)})",
        f"nearly arrive ({number(close_at_ten)}) or was too far away ({number(far_at_ten)})",
    ]

    # Definitions, players and the 1,458 versions
    predicted = definitions.loc[("Travel time predicted at release", "Both"), "effect"]
    still = definitions.loc[("Slower than 1.5 m/s in any direction", "Both")]
    drift = read("review_balance", "group", "control").loc[("main", "toward_aim"), "raw"]
    same_players = players.loc[("main result: same defender, same receiver", "Both")]
    position = players.loc[("too far away: position", "WSL"), "effect"]
    choices = pd.read_csv(TABLES / "review_choices.csv").groupby("league")
    versions = choices.size()
    below = choices["effect"].apply(lambda effects: (effects < 0).sum())
    whole = choices["high"].apply(lambda highs: (highs < 0).sum())
    phrases += [
        f"similar gap ({number(predicted)})",
        f"also includes zero ({estimate(still)})",
        f"by {drift:.1f} standard deviations",
        f"which give {estimate(same_players)}",
        f"adjust for position ({number(position)})",
        f"3-meter result {versions['Both']:,} ways",
        f"below zero in {whole['Both']:,} versions ({whole['NWSL']:,} for the NWSL alone)",
    ]

    broken = []
    if max(danger.loc[("3 m or less: planned", league), "effect"] for league, _ in leagues) >= -5:
        broken.append("the 3-meter gap isn't over 5 points in both leagues")
    if below["Both"] != versions["Both"]:
        broken.append("the combined 3-meter gap wasn't below zero every time")
    return phrases, broken


def table_problems() -> list[str]:
    """report.md has each table twice, in LaTeX for the PDF and in Markdown for GitHub."""
    text = (REPORT / "report.md").read_text(encoding="utf-8")

    def rows(lines: list[str], separator: str) -> list[list[str]]:
        """The labeled rows, as plain text."""
        cells = [
            [re.sub(r"\\quad|\\textbf|[{}*]", "", cell).strip() for cell in line.split(separator)]
            for line in lines
        ]
        return [row for row in cells if row[0].strip("-") and any(row[1:])]

    latex = rows(re.findall(r"^(.+&.*)\\\\$", text, re.M), "&")
    latex += [[caption.replace("\\%", "%")] for caption in re.findall(r"\\caption{(.+)}", text)]
    markdown = rows(re.findall(r"^\|(.+)\|$", text, re.M), "|")
    markdown += [[caption] for caption in re.findall(r"\*\*Table \d\.\*\* (.+)", text)]
    return [] if latex == markdown else ["the two copies of a table in report.md don't match"]


def number_problems() -> list[str]:
    phrases, broken = quotes()
    report = report_for_print()
    report = re.sub(r"\\textbf{([^}]*)}", r"\1", report)
    missing = [phrase for phrase in phrases if phrase not in report]
    return broken + [f"the report doesn't say what the tables say: {phrase}" for phrase in missing]


def write_zip(files: dict[str, bytes]) -> None:
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():  # a fixed date, so the same files give the same ZIP
            entry = zipfile.ZipInfo(f"csas2027/{name}", (2027, 1, 1, 0, 0, 0))
            archive.writestr(entry, content, zipfile.ZIP_DEFLATED)


def main() -> None:
    SUBMISSION.mkdir(exist_ok=True)
    write_previews()
    build_pdf(PDF)
    text = text_of_report()
    # Figure 5 is a picture, so its words can't be read back from the page.
    pictured = count_words((FIGURES / "go5_tool.txt").read_text(encoding="utf-8"))
    words = count_words(text) + pictured
    files = {f"code/{name}": (ROOT / name).read_bytes() for name in CODE}
    files["report.pdf"] = PDF.read_bytes()

    problems = (
        length_problems(text, words)
        + leaks(files, text)
        + tool_problems()
        + table_problems()
        + number_problems()
    )
    if problems:
        sys.exit("NOT PACKAGED:\n  " + "\n  ".join(problems))
    write_zip(files)
    size = ZIP.stat().st_size / 1e6
    print(
        f"{words} words ({pictured} of them in figure 5), {len(files)} files, {size:.1f} MB\n{ZIP}"
    )


if __name__ == "__main__":
    main()
