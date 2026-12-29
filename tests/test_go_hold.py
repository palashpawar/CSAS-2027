"""Known-answer test: the whole analysis on 60 made-up matches. Needs no challenge data.

Usage: .venv/bin/python tests/test_go_hold.py   (one to three minutes)
In the made-up world, going lowers the chance of being played through by 15 points, only for
defenders in reach and only on their own side of the receiver. Two things are there to mislead:
- Many attacks that aren't played through in time get there late, on a carry that ends 15 seconds
  after the touch. Counting those would hide most of the effect.
- Defenders go more often when the attack is far from goal, where it is easier to play through. So
  the raw comparison is wrong, and the adjusted one should be right.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(tempfile.mkdtemp(prefix="go_hold_"))
os.environ.update(CSAS_DATA=str(WORK / "data"), CSAS_OUTPUTS=str(WORK / "outputs"))
sys.path.insert(0, str(ROOT))
from csas.config import PROCESSED, RAW, TABLES  # noqa: E402

EFFECT = -15.0
PLANNING_MATCHES, NWSL_MATCHES, ALL_MATCHES = 10, 39, 60
REVIEW_PARTS = (("A", "B1", "C"), ("B2", "B3", "B4", "E"), ("D", "F"))  # run at the same time
PASSER, RECEIVER, DEFENDER = 1, 2, 12  # players 0 to 10 attack, 11 to 21 defend, 0 and 11 in goal


def make_match(
    rng: np.random.Generator, match_id: int, league: str, moves: int = 260
) -> list[dict]:
    """Separate three-touch moves: the passer, the receiver, then whatever happens next."""
    attack, defense = 1 + 2 * (match_id % 6), 2 + 2 * (match_id % 6)
    folder = RAW / str(match_id)
    folder.mkdir(parents=True)
    players = [
        {
            "id": player,
            "team_id": attack if player < 11 else defense,
            "player_role": {"acronym": "GK" if player % 11 == 0 else "CM"},
        }
        for player in range(22)
    ]
    (folder / "match.json").write_text(json.dumps({"players": players}), encoding="utf-8")
    possessions, frames, start = [], [], 100
    for move in range(moves):
        rows, positions = make_move(rng, start, attack, defense)
        for number, row in enumerate(rows):
            labels = {"match_id": match_id, "competition": league, "minute_start": move // 3}
            possessions.append(labels | {"event_id": f"{match_id}_{move}_{number}"} | row)
        frames += positions
        start = rows[1]["frame_start"] + 250
    lines = "".join(json.dumps(frame) + "\n" for frame in frames)
    (folder / "tracking.jsonl").write_text(lines, encoding="utf-8")
    return possessions


def make_move(
    rng: np.random.Generator, start: int, attack: int, defense: int
) -> tuple[list[dict], list[dict]]:
    """One pass and what follows: its possessions and its tracking frames."""
    flight, gap = int(rng.integers(8, 21)), rng.uniform(4, 19)  # frames, meters
    receiver = np.array([rng.uniform(-40, 25), rng.uniform(-20, 20)])
    goes = rng.random() < 1 / (1 + np.exp(0.06 * receiver[0]))  # more often far from goal
    in_reach = gap - 0.5 * flight <= 6
    angle = rng.uniform(0, 2 * np.pi)
    defender = receiver + gap * np.array([np.cos(angle), np.sin(angle)])

    # Each side of the receiver gets half of the plays through.
    each_side, luck = (0.50 - 0.005 * receiver[0]) / 2, rng.random()
    on_her_side = luck < each_side + (EFFECT / 100 if goes and in_reach else 0)
    through = on_her_side or luck > 1 - each_side
    her_direction = np.sign(defender[1] - receiver[1])
    past_y = receiver[1] + 8 * her_direction * (1 if on_her_side else -1)

    speed = rng.uniform(2.5, 4.5) if goes else rng.uniform(-0.5, 0.8)
    spots = {player: rng.uniform([-50, -30], [50, 30]) for player in range(22)}
    for player in range(DEFENDER, 22):  # the other defenders stay out of it
        while np.hypot(*(spots[player] - receiver)) < 21:
            spots[player] = rng.uniform([-50, -34], [50, 34])
    spots |= {PASSER: receiver - [15, 0], RECEIVER: receiver, DEFENDER: defender}
    closed_down = defender + (receiver - defender) / gap * min(speed * flight / 10, gap)

    release, touch = start + 10, start + 10 + flight
    frames = [
        tracking_frame(release - 5, spots),
        tracking_frame(release, spots),
        tracking_frame(touch, spots | {DEFENDER: closed_down}),
        tracking_frame(touch + 50, {}),  # only the ball, five seconds later
    ]
    next_team = attack if through or rng.random() < 0.6 else defense
    x, y = receiver
    after_x = x + (14 if through else -5)
    carried = 0 if through else 19  # gets past in the end, but 15 seconds after the touch
    ends = touch + (30 if through else 150)
    return [
        possession(start, release, PASSER, attack, defense, (x - 15, x - 15), y, "successful"),
        possession(touch, touch + 10, RECEIVER, attack, defense, (x, x), y),
        possession(
            touch + 20,
            ends,
            3,
            next_team,
            attack + defense - next_team,
            (after_x, after_x + carried),
            past_y,
        ),
    ], frames


def tracking_frame(frame: int, spots: dict) -> dict:
    return {
        "frame": frame,
        "ball_data": {"x": 0.0, "y": 0.0},
        "player_data": [
            {"player_id": player, "x": float(x), "y": float(y), "is_detected": True}
            for player, (x, y) in spots.items()
        ],
    }


def possession(
    start: int,
    end: int,
    player: int,
    team: int,
    other: int,
    x: tuple,
    y: float,
    passed="unsuccessful",
) -> dict:
    return {
        "period": 1,
        "frame_start": start,
        "frame_end": end,
        "player_id": player,
        "team_id": team,
        "def_team_id": other,
        "x_start": x[0],
        "x_end": x[1],
        "y_start": y,
        "y_end": y,
        "attacking_side": "left_to_right",
        "start_type": "pass_reception",
        "end_type": "pass",
        "pass_outcome": passed,
        "player_targeted_id": float(RECEIVER),
        "player_targeted_xpass_completion": 0.8,
        "high_pass": False,
        "team_in_possession_phase_type": "create",
        "team_shortname": "Made-up team",
        "team_score": 0,
        "opponent_team_score": 0,
    }


def start_script(name: str, *arguments: str, **options) -> subprocess.Popen:
    command = [sys.executable, "-W", "ignore", str(ROOT / "scripts" / name), *arguments]
    return subprocess.Popen(command, text=True, encoding="utf-8", **options)


def run_together(*scripts: subprocess.Popen) -> None:
    """Waits for scripts that don't depend on each other."""
    codes = [script.wait() for script in scripts]
    assert not any(codes), "a script failed, see its message above"


def said_by(name: str) -> tuple[int, str]:
    """Runs a script and returns its exit code and everything it printed."""
    script = start_script(name, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = script.communicate()[0]
    return script.returncode, output


def table(name: str, *index: str) -> pd.DataFrame:
    return pd.read_csv(TABLES / f"{name}.csv").set_index(list(index))


def finds(row: pd.Series, planted: float, estimate: str = "effect", se: str = "se") -> bool:
    """Within 2.5 standard errors of what was planted."""
    return abs(row[estimate] - planted) < 2.5 * row[se]


def check_main_result() -> pd.Series:
    tests = table("go_tests", "split", "test").loc["All held out"]
    main, beyond = (
        tests.loc["H1 in reach: played through"],
        tests.loc["H2 out of reach: played through"],
    )
    assert finds(main, EFFECT), "the main estimate missed the planted effect"
    assert finds(main, EFFECT, "doubly_robust", "dr_se"), "the doubly robust estimate missed it"
    assert main["raw"] - EFFECT > 2 * main["raw_se"], "the raw comparison should be fooled"
    assert finds(beyond, 0), "found an effect out of reach, where none was planted"
    contrast = table("go_h2", "split").loc["All held out", "difference"]
    expected = main["effect"] - beyond["effect"]
    assert abs(contrast - expected) < 1e-9, "the H2 line doesn't match the two effects"
    return main


def check_review() -> pd.Series:
    followups = table("review_followups", "check", "league")
    sides = pd.Series(
        {
            name: followups.loc[(f"D1 through on {name}: planned", "Both"), "effect"]
            for name in ("her side", "the other side")
        }
    )
    for name, planted in (("her side", EFFECT), ("the other side", 0)):
        row = followups.loc[(f"D1 through on {name}: planned", "Both")]
        assert finds(row, planted), f"the review missed what was planted on {name}"

    # Part F: the grid's version with my choices has to match the ordinary estimate, and nothing was
    # planted before a far defender could arrive.
    players, choices = table("review_players", "check", "league"), table("review_choices", "league")
    assert len(choices) == 3 * 1458, "the grid should have 1,458 versions for each league"
    mine = choices.loc["Both"].query(
        "go == 2 and hold == 1 and run == 5 and close == 3 and controls == 'planned' "
        "and meters == 10 and seconds == 5"
    )
    close, columns = players.loc[("3 m or less: planned", "Both")], ["effect", "low", "high"]
    assert len(mine) == 1, "my own choices should be in the grid once"
    assert np.allclose(mine[columns], close[columns].astype(float)), (
        "two routes to one estimate disagree"
    )
    assert finds(close, EFFECT), "the close estimate missed the planted effect"
    early = players.loc[("too far away: through before she could arrive at 5 m/s", "Both")]
    assert abs(early["effect"]) <= 2.5 * early["se"], (
        "found a gap before a far defender could arrive"
    )
    return sides


def check_locked_test() -> None:
    """The 3-meter test refuses while nothing is new, then finds the planted effect once 50 matches
    count as new, and never runs twice."""
    code, message = said_by("10_new_matches.py")
    assert code and "nothing was analyzed" in message, "ran the next test without new matches"
    measured = pd.read_parquet(PROCESSED / "passes.parquet")
    planning = measured[measured["match_id"] <= PLANNING_MATCHES]
    planning.to_parquet(PROCESSED / "passes.parquet")
    code, message = said_by("10_new_matches.py")
    print(message)
    assert not code, "the next test failed"
    assert "close: CONFIRMED" in message, "the next test missed the planted effect"
    assert "line: NOT CONFIRMED" in message, "the planted effect is the same at 3 and at 6 m"
    first = pd.read_csv(TABLES / "next_test.csv").iloc[0]
    assert first["matches"] == 50 and finds(first, EFFECT), (
        "the next test missed the planted effect"
    )
    assert said_by("10_new_matches.py")[0], "ran the next test twice"


def main() -> None:
    rng = np.random.default_rng(0)
    possessions = []
    for match_id in range(1, ALL_MATCHES + 1):
        possessions += make_match(rng, match_id, "NWSL" if match_id <= NWSL_MATCHES else "WSL")
    pd.DataFrame(possessions).to_parquet(PROCESSED / "pp.parquet")
    planning = json.dumps(list(range(1, PLANNING_MATCHES + 1)))
    (RAW / "tracking_sample.json").write_text(planning, encoding="utf-8")

    code, message = said_by("06_go_hold.py")
    assert code and "Nothing was analyzed" in message, "analyzed matches that aren't the report's"
    run_together(start_script("06_go_hold.py", "--made-up"))
    run_together(start_script("07_teams.py"), start_script("11_details.py"))
    shared = os.environ | {"OMP_NUM_THREADS": "2"}
    run_together(*(start_script("12_review.py", *parts, env=shared) for parts in REVIEW_PARTS))
    run_together(start_script("08_go_figures.py"))

    result, sides = check_main_result(), check_review()
    check_locked_test()
    print("figures in", WORK / "outputs" / "figures")
    print(
        f"\npassed: planted {EFFECT:+.0f}, raw {result['raw']:+.1f}, main {result['effect']:+.1f}, "
        f"doubly robust {result['doubly_robust']:+.1f}; her side {sides['her side']:+.1f}, "
        f"other side {sides['the other side']:+.1f}"
    )


if __name__ == "__main__":
    main()
