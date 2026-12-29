"""The report's figures 1 to 4, drawn only from the aggregate tables that 06 and 12 write. The pitch
scenes in figures 1 and 4 are illustrations drawn by hand, not frames of the tracking data.

Usage: .venv/bin/python scripts/08_go_figures.py   (after 06 and 12)
Writes go1_decision, go2_checks, go3_distance and go4_side to outputs/figures, as .pdf and .png.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import _path  # noqa: F401

from csas.config import FIGURES, TABLES
from csas.effects import interval

INK, SOFT, FAINT, RULE = "#1a1a19", "#52514e", "#a3a29b", "#e4e3df"
NWSL, WSL = "#2a78d6", "#eb6834"  # checked for color-blind separation, and always labeled too
HER, GRASS = "#4a3aa7", "#f3f5f0"  # the defender in every pitch scene, and the pitch
WARNING = "#c0392b"
DASHES, DOTS = (0, (4, 3)), (0, (2, 2))
TOWARDS_HER = np.array([0.80, 0.60])  # direction from the receiver to the defender in the scenes

plt.rcParams.update(
    {
        "font.family": "cmr10",
        "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True,
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": FAINT,
        "text.color": INK,
        "axes.labelcolor": SOFT,
        "xtick.color": SOFT,
        "ytick.color": SOFT,
        "legend.frameon": False,
        "pdf.fonttype": 42,
        "savefig.dpi": 220,
    }
)


def read(name: str) -> pd.DataFrame:
    path = TABLES / f"{name}.csv"
    if not path.exists():
        raise SystemExit(f"{path} is missing. Run scripts 06, 11 and 12 first.")
    return pd.read_csv(path)


def save(figure: plt.Figure, name: str) -> None:
    anonymous = {"Creator": None, "Producer": None, "CreationDate": None}
    figure.savefig(FIGURES / f"{name}.pdf", bbox_inches="tight", metadata=anonymous)
    figure.savefig(FIGURES / f"{name}.png", bbox_inches="tight")
    plt.close(figure)


def pitch(ax: plt.Axes, xlim: tuple, ylim: tuple) -> None:
    ax.set(xlim=xlim, ylim=ylim, aspect="equal")
    ax.axis("off")
    corner, width, height = (xlim[0], ylim[0]), xlim[1] - xlim[0], ylim[1] - ylim[0]
    ax.add_patch(plt.Rectangle(corner, width, height, fc=GRASS, lw=0, zorder=0))


def player(ax: plt.Axes, spot, defender: bool = False, **style) -> None:
    """Defenders are filled and attackers are open, so the teams differ without color."""
    face, edge = (HER, HER) if defender else ("white", INK)
    ax.add_patch(plt.Circle(spot, 0.62, fc=face, ec=edge, lw=1.3, **{"zorder": 5, **style}))


def arrow(ax: plt.Axes, start, end, color: str, **style) -> None:
    look = {"arrowstyle": "-|>", "color": color, "lw": 1.6, "shrinkA": 0, "shrinkB": 0}
    look |= {"mutation_scale": 11, **style}
    ax.annotate("", end, start, arrowprops=look, zorder=4)


def typical_distances() -> pd.Series:
    """Medians for defenders who went and could get within 3 m, used in the pitch scenes."""
    return read("review_pace").set_index(["band", "go"]).loc[("3 m or less", True)]


def figure_decision(typical: pd.Series) -> None:
    """Figure 1: going closes the receiver down, holding keeps the space."""
    start, end = TOWARDS_HER * typical["start_m"], TOWARDS_HER * typical["left_m"]
    figure, axes = plt.subplots(1, 2, figsize=(7.4, 3.05), gridspec_kw={"wspace": 0.04})
    for ax, goes in zip(axes, (True, False)):
        pitch(ax, (-13, 20), (-9, 12.5))
        ax.plot([10, 10], [-9, 12.5], color=SOFT, lw=1, ls=DASHES)
        ax.text(10.4, -8.2, "10 m past\nthe receiver", fontsize=8.5, color=SOFT, va="bottom")
        arrow(ax, (-10.3, -4.4), (-0.9, -0.4), SOFT, ls="--", lw=1.1)
        for spot in ((-11, -4.7), (0, 0), (8.2, 10.2)):
            player(ax, spot)
        for spot in ((7.6, -3.6), (14.5, 3.2)):
            player(ax, spot, defender=True, alpha=0.45)
        ax.text(-10.7, -6.6, "passer", ha="center", fontsize=9, color=SOFT)
        ax.text(1.9, -2.1, "receiver", ha="center", fontsize=9, color=SOFT)
        if goes:
            title = "Go: close the receiver, leave the space"
            _she_goes(ax, start, end, f"{typical['left_m']:.0f} m away\nat the touch")
        else:
            title = "Hold: keep the space, let her turn"
            _she_holds(ax, start, f"still {typical['start_m']:.0f} m away")
        ax.set_title(title, fontsize=10.5, loc="left", color=INK)
    save(figure, "go1_decision")


def _she_goes(ax: plt.Axes, start: np.ndarray, end: np.ndarray, distance: str) -> None:
    ax.add_patch(plt.Circle(start, 2.6, fc=HER, alpha=0.13, lw=0))
    player(ax, start, defender=True, alpha=0.25)
    arrow(ax, start, end + 0.55 * TOWARDS_HER, HER)
    player(ax, end, defender=True)
    ax.text(-1.9, 3.1, distance, ha="center", fontsize=9, color=INK, va="bottom")
    ax.text(start[0] - 1.2, start[1] + 2.9, "space she left", ha="center", fontsize=9, color=HER)


def _she_holds(ax: plt.Axes, start: np.ndarray, distance: str) -> None:
    player(ax, start, defender=True)
    ax.text(-0.2, 3.1, "time to turn", ha="center", fontsize=9, color=INK, va="bottom")
    ax.text(start[0] - 1.0, start[1] + 1.3, distance, ha="center", fontsize=9, color=HER)
    turn = {"arrowstyle": "-|>", "color": INK, "lw": 1.3, "connectionstyle": "arc3,rad=0.35"}
    ax.annotate("", (3.4, 2.1), (0.7, 0.6), arrowprops=turn, zorder=4)


def figure_distance() -> None:
    """Figure 3: the gap at every distance, above a strip of pitch that shows what the distance
    means. Drawn where each league has at least 20 passes of both kinds in that meter."""
    curve = read("review_curve").query("controls == 'planned'")
    support = read("review_support").set_index(["league", "short"])[["held", "went"]].sum(axis=1)
    support = support.unstack("league").dropna()
    first, last = support.index.min() - 0.5, support.index.max() + 0.5
    curves = dict(list(curve[curve["short"].between(first, last)].groupby("league")))

    figure, (ax, strip, bars) = plt.subplots(
        3,
        1,
        figsize=(6.9, 4.9),
        sharex=True,
        gridspec_kw={"height_ratios": [5.2, 1.1, 0.9], "hspace": 0.05},
    )
    _draw_curves(ax, curves)
    for panel, height in ((ax, (-13, 7.6)), (strip, (-1, 1))):
        panel.plot([3, 3], height, color=HER, lw=1, ls=DASHES, zorder=1)
    ax.text(3.2, -12.4, "3-meter heuristic", fontsize=9, color=HER)
    _draw_strip(strip)
    bars.bar(support.index, support.sum(axis=1), width=0.86, color=FAINT)
    bars.set_ylabel("Passes")
    bars.set_xticks([-3, 0, 3, 6, 9, 12])
    bars.set_xlabel("Meters short of the receiver, running at 5 m/s")
    for panel in (ax, strip):
        panel.tick_params(bottom=False)
        panel.spines["bottom"].set_visible(False)
    strip.spines["left"].set_visible(False)
    figure.align_ylabels([ax, bars])
    save(figure, "go3_distance")


def _draw_curves(ax: plt.Axes, curves: dict[str, pd.DataFrame]) -> None:
    both = curves["Both"]
    ax.fill_between(both["short"], both["low"], both["high"], color=HER, alpha=0.13, lw=0)
    for league, color, width in (("NWSL", NWSL, 1.5), ("WSL", WSL, 1.5), ("Both", HER, 3)):
        curve = curves[league]
        ax.plot(curve["short"], curve["effect"], color=color, lw=width, solid_capstyle="round")
        x, y = curve["short"].iloc[-1] + 0.25, curve["effect"].iloc[-1]
        lift = 0.9 if league == "NWSL" else 0  # keeps it off the label for both leagues
        ax.text(x, y + lift, league, fontsize=10, color=INK, va="center")
    ax.plot([-4, both["short"].iloc[-1]], [0, 0], color=INK, lw=0.9)
    ax.set(xlim=(-4, 13.6), ylim=(-13, 13), yticks=[-10, -5, 0, 5, 10])
    ax.set_ylabel("Played through, go minus hold\n(percentage points)")
    for x, heading, note in (
        (-3.8, "Nearly there", "The attack got through\nless often when she went"),
        (3.6, "Late", "Neither choice\nclearly wins"),
        (
            8.2,
            "Too far away",
            "The WSL line dips where she\ncannot arrive. A warning, not advice",
        ),
    ):
        ax.text(x, 12.6, heading, fontsize=10.5, color=HER, va="top", fontfamily="cmb10")
        ax.text(x, 10.9, note, fontsize=9, color=SOFT, va="top", linespacing=1.25)


def _draw_strip(strip: plt.Axes) -> None:
    strip.set(ylim=(-1, 1), yticks=[])
    strip.axvspan(-4, 13.6, color=GRASS, lw=0)
    arrow(strip, (13.2, 0), (1.0, 0), HER, lw=1.1, alpha=0.5)
    strip.scatter([3, 6, 9, 12], [0] * 4, s=95, color=HER, zorder=5, ec="white", lw=1.2)
    strip.scatter([0], [0], s=95, color="white", ec=INK, lw=1.4, zorder=5)
    strip.text(-0.65, 0, "receiver", fontsize=9, color=SOFT, ha="right", va="center")
    note = "where the defender would be at the first touch"
    strip.text(7.5, 0.42, note, fontsize=9, color=HER, ha="center", va="bottom")


def figure_side(typical: pd.Series) -> None:
    """Figure 4: which side of the receiver the attack got through."""
    held = read("review_side_rates").set_index("side")["held"]
    effects = read("review_followups").set_index(["check", "league"])
    figure, (scene, ax) = plt.subplots(
        1, 2, figsize=(7.4, 2.9), gridspec_kw={"width_ratios": [1.15, 1], "wspace": 0.12}
    )
    pitch(scene, (-7, 17), (-8.5, 8.5))
    scene.add_patch(plt.Rectangle((0, 0), 10, 8.5, fc=HER, alpha=0.13, lw=0))
    scene.plot([0, 17], [0, 0], color=SOFT, lw=0.8, ls=DOTS)
    scene.plot([10, 10], [-8.5, 8.5], color=SOFT, lw=1, ls=DASHES)
    arrow(scene, (-6.8, -3), (-0.8, -0.35), SOFT, ls="--", lw=1.1)
    player(scene, (0, 0))
    player(scene, TOWARDS_HER * typical["start_m"] * 0.95, defender=True)
    scene.text(-0.9, 0.9, "receiver", ha="right", fontsize=9, color=SOFT)
    scene.text(5.0, 6.9, "her side", ha="center", fontsize=9.5, color=HER)
    scene.text(5.0, -4.1, "the other side", ha="center", fontsize=9.5, color=SOFT)
    scene.text(10.4, -8.2, "10 m past", fontsize=8.5, color=SOFT, va="bottom")
    scene.set_title("How often they got through when she held", fontsize=10.5, loc="left")

    ax.set_title("Adjusted difference when she went", fontsize=10.5, loc="left")
    ax.set_ylim(-8.5, 8.5)
    ax.set_box_aspect(17 / 24 * 1.15)  # as tall as the pitch beside it
    for y, side, name, color in (
        (4.1, "her", "her side", HER),
        (-4.1, "other", "the other side", SOFT),
    ):
        percent = f"{held[side]:.0f}%"
        scene.text(13.6, y, percent, ha="center", va="center", fontsize=15, color=INK)
        for shift, league, league_color in ((1.3, "NWSL", NWSL), (-1.3, "WSL", WSL)):
            row = effects.loc[(f"D1 through on {name}: planned", league)]
            _with_interval(ax, y + shift, row, league_color, fmt="o", ms=7, elinewidth=1.6)
            ax.text(4.6, y + shift, league, fontsize=9.5, color=INK, va="center")
        ax.text(-9.8, y + 3.3, name, fontsize=9.5, color=color, va="center")
    ax.axhline(0, color=RULE, lw=1)
    ax.axvline(0, color=INK, lw=0.9)
    ax.set_xlim(-10, 8)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("percentage points")
    save(figure, "go4_side")


def _with_interval(ax: plt.Axes, y: float, row, color: str, **style) -> None:
    """One estimate and its 95% interval. row needs effect, low and high."""
    error = [[row["effect"] - row["low"]], [row["high"] - row["effect"]]]
    ax.errorbar(row["effect"], y, xerr=error, mec="white", color=color, **style)


def check_groups() -> list[tuple]:
    """Figure 2's rows, both leagues together, as (title, color, marker, {label: estimate})."""
    planned = read("go_tests").query("split == 'All held out'").set_index("test")
    variants = read("go_sensitivity").set_index("variant")
    review = {
        name: read(f"review_{name}").query("league == 'Both'").set_index("check")
        for name in ("definitions", "followups", "overlap", "players")
    }

    def test(name: str, estimate: str = "effect", se: str = "se") -> dict:
        return interval(planned.loc[name, estimate], planned.loc[name, se])

    def variant(name: str) -> dict:
        return interval(variants.loc[name, "effect"], variants.loc[name, "se"])

    main = "H1 in reach: played through"
    definitions, followups = review["definitions"], review["followups"]
    return [
        (
            "Planned",
            INK,
            "o",
            {
                "Main result": test(main),
                "Boosted trees": test(main, "doubly_robust", "dr_se"),
                "Running speed 4 m/s": variant("Running speed 4 m/s"),
                "Running speed 6 m/s": variant("Running speed 6 m/s"),
                "Within 3 s of the touch": variant("Played through: 10 m within 3 s"),
            },
        ),
        (
            "Exploratory",
            HER,
            "D",
            {
                "Stricter version": definitions.loc["RULE: set, possible, movement controls"],
                "Defender and receiver fixed effects": review["players"].loc[
                    "main result: same defender, same receiver"
                ],
                "Overlap weights": review["overlap"].loc["main: overlap-weighted"],
                "Pass time predicted at release": definitions.loc[
                    "Travel time predicted at release"
                ],
                "Could get within 3 m": variant("In reach means 3 m or less short"),
                "3 to 6 m short, within 3 s": followups.loc[
                    "D3 3 to 6 m short, through within 3 s: planned"
                ],
            },
        ),
        (
            "Planned checks, should be near zero",
            WARNING,
            "X",
            {
                "Ground gained before the pass": test(
                    "Falsification 1: ground gained before the pass"
                ),
                "Defender too far away": test("Falsification 2: too far away, played through"),
            },
        ),
    ]


def figure_checks() -> None:
    """Figure 2: every check on one scale, both leagues together."""
    groups = check_groups()
    main = groups[0][3]["Main result"]
    figure, ax = plt.subplots(figsize=(4.7, 3.7))
    ax.axvspan(main["low"], main["high"], color=RULE, alpha=0.6, lw=0)
    y, ticks = 0, []
    beside_axis = {"transform": ax.get_yaxis_transform(), "va": "center", "fontfamily": "cmb10"}
    style = {"ms": 6.5, "mew": 0.8, "elinewidth": 1.5, "zorder": 3}
    for title, color, marker, estimates in groups:
        ax.text(-0.66, y, title, fontsize=10.5, color=color, **beside_axis)
        for label, estimate in estimates.items():
            y -= 1
            _with_interval(ax, y, estimate, color, fmt=marker, **style)
            ticks.append((y, label))
        y -= 1.4
    ax.axvline(0, color=INK, lw=0.9)
    ax.set_yticks(*zip(*ticks), fontsize=9.5)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_ylim(y + 0.7, 0.7)
    ax.set_xticks([-12, -8, -4, 0, 4, 8])
    ax.set_xlabel("Go minus hold, both leagues (percentage points)")
    save(figure, "go2_checks")


def main() -> None:
    typical = typical_distances()
    figure_decision(typical)
    figure_checks()
    figure_distance()
    figure_side(typical)
    print("figures written to", FIGURES)


if __name__ == "__main__":
    main()
