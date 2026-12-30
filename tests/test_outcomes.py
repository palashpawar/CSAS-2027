"""Small worked cases for the timing and place of what happens after the first touch, and for
comparisons that can't be made. Needs no challenge data.

Usage: .venv/bin/python tests/test_outcomes.py   (a few seconds)
In every case the first touch is at 0 s, the attack (team 1) goes towards +x and the aim is at
x = 0, so the line is at x = 10.
"""

import io
import os
import sys
import tempfile
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
os.environ.update(
    CSAS_DATA=tempfile.mkdtemp(prefix="outcomes_"),
    CSAS_OUTPUTS=tempfile.mkdtemp(prefix="outcomes_"),
)
sys.path.insert(0, str(ROOT))
from csas import measure  # noqa: E402
from csas.approach import completed_passes  # noqa: E402
from csas.decisions import NWSL_TEST, WSL_TEST, seconds_to_arrive  # noqa: E402
from csas.effects import CONTROLS, describe, difference, effect  # noqa: E402
from csas.config import RAW, TABLES  # noqa: E402
from csas.matches import REPORT, hashed, require_report_matches  # noqa: E402
from csas.outcomes import control, gained_before, outcomes  # noqa: E402
from csas.review import cost, distance  # noqa: E402
from csas.routes import mark_gets_ball, routes  # noqa: E402

TOUCH = 1000  # frame of the first touch


@contextmanager
def stops_with(error, message):
    """Fails unless the code inside raises this error with this message."""
    try:
        yield
    except error as raised:
        assert message in str(raised), raised
    else:
        raise AssertionError(f"expected {error.__name__}")


def frame_at(seconds):
    return TOUCH + round(10 * seconds)


def run(start, end, x0, x1, team=1, who=7, y0=0.0, y1=0.0, period=1, side="left_to_right"):
    """One possession, in seconds from the touch."""
    return {
        "match_id": 1,
        "period": period,
        "frame_start": frame_at(start),
        "frame_end": frame_at(end),
        "team_id": team,
        "player_id": who,
        "x_start": float(x0),
        "x_end": float(x1),
        "y_start": float(y0),
        "y_end": float(y1),
        "attacking_side": side,
        "end_type": "pass",
    }


def tracked(who, path, start, end, skip=(), sign=1):
    """Tracking for one player. path(t) gives x, or (x, y), at second t."""
    frames = {}
    for frame in range(frame_at(start), frame_at(end) + 1):
        if frame not in skip:
            spot = path((frame - TOUCH) / 10)
            x, y = spot if np.ndim(spot) else (spot, 0.0)
            frames[frame] = {"players": {who: (sign * x, sign * y)}}
    return frames


def after(*runs, frames=None, aim=0.0):
    """Everything outcomes.py and routes.py say about one pass."""
    possessions = pd.DataFrame(runs)
    played = {
        "match_id": 1,
        "period": 1,
        "release": TOUCH - 10,
        "touch": TOUCH,
        "team_id": 1,
        "x_end": 0.0,
    }
    played |= {"aim_x": aim, "aim_y": 0.0, "dy": 0.0, "receiver_id": 7, "mark_id": 8}
    passes = pd.DataFrame([played])
    measured = routes(outcomes(passes, possessions, control(possessions, frames or {})))
    return measured.assign(mark_ball=mark_gets_ball(passes, possessions)).iloc[0]


NOTHING_YET = run(0, 1, 0, 0)  # the receiver has it for a second, standing still
LOST = run(1.5, 2, 0, 0, team=2, who=20)


def test_window():
    for second, counts in ((4.9, True), (5.0, True), (5.1, False), (13.0, False)):
        # A steady carry that gets to 10 m at this second.
        play = after(run(0, 2 * second, 0, 20.001))
        assert play["through"] == counts, second
        assert play["cross_s"] == (second if second <= 10 else np.inf)
    # The case that showed the first version was wrong: 4 to 5 m after 5 s, 10 m only later.
    assert not after(run(0, 13, 0, 13))["through"]


def test_starts_inside_ends_outside():
    assert after(NOTHING_YET, run(4, 9, 8, 18, who=8))["cross_s"] == 5.0
    assert not after(NOTHING_YET, run(4.5, 9.5, 8, 18, who=8))["through"]
    assert after(NOTHING_YET, run(5, 6, 12, 12, who=8))["through"]
    assert not after(NOTHING_YET, run(5.1, 6, 12, 12, who=8))["through"]


def test_distance():
    assert after(run(0, 2, 0, 10))["through"]
    assert not after(run(0, 2, 0, 9.9))["through"]
    assert not after(run(0, 5, 0, 9))["through"]
    # 3 m/s: 5 m at 1.7 s, 10 m at 3.4 s, 15 m at 5.0 s
    play = after(run(0, 6, 0, 18))
    assert (play["cross5_s"], play["cross_s"], play["cross15_s"]) == (1.7, 3.4, 5.0)
    # The receiver ran on, but the line stays 10 m past the aim, not past where she took it.
    assert after(run(0, 2, 6, 12), aim=3.0)["cross_s"] == np.inf


def test_losing_it():
    attack_run = run(3, 4, 12, 12, who=8)
    assert after(NOTHING_YET, attack_run)["through"]
    assert not after(NOTHING_YET, LOST, attack_run)["through"]
    assert after(run(0, 1, 0, 12), LOST)["through"]  # past the line, then lost: it still counts
    # Played over the line, but the other team got it.
    assert not after(NOTHING_YET, run(2, 3, 12, 12, team=2, who=20))["through"]


def test_pass_over_the_line():
    play = after(run(0, 1, 0, 5), run(3, 4, 15, 15, who=8, y0=10, y1=10))
    assert (
        play["cross_s"] == 3.0 and play["cross_by"] == 8
    )  # when controlled, not when it flew over
    assert abs(play["cross_y"] - 5) < 1e-9 and play["by_mark"]  # halfway along the pass
    # Still in the air at 5 s.
    assert not after(run(0, 4, 0, 5), run(5.1, 6, 15, 15, who=8))["through"]


def test_first_crossing_counts():
    first, back = run(0, 1, 0, 12, y1=12), run(2, 3, 0, 0, who=8)
    play = after(first, back, run(4, 5, 20, 20, who=9, y0=-20, y1=-20))
    assert abs(play["cross_s"] - 0.9) < 1e-9 and play["by_receiver"] and play["cross_y"] > 0


def test_there_and_back():
    def there_and_back(second):  # 12 m at 4 s, back to 0 at 8 s
        return 12 - 3 * abs(second - 4)

    def slow_then_fast(second):
        return 0.5 * second if second < 6 else 3 + 6 * (second - 6)

    carry = run(0, 8, 0, 0)
    assert after(carry, frames=tracked(7, there_and_back, 0, 8))["cross_s"] == 3.4
    assert after(carry)["cross_s"] == np.inf  # what start and end points alone would miss
    # A straight line from start to end would say yes, tracking says no.
    assert not after(run(0, 8, 0, 15), frames=tracked(7, slow_then_fast, 0, 8))["through"]
    assert after(run(0, 7, 0, 15))["through"]


def test_missing_frames():
    def steady(second):
        return 2.5 * second

    carry = run(0, 6, 0, 15)
    holes = {*range(TOUCH, TOUCH + 61, 2), *range(TOUCH + 35, TOUCH + 45)}
    for missing in ((), holes):
        assert after(carry, frames=tracked(7, steady, 0, 6, skip=missing))["cross_s"] == 4.0


def test_direction_and_period():
    def run_on(second):
        return 3 * second, 2 * second

    for side, sign in (("left_to_right", 1), ("right_to_left", -1)):
        carry = run(0, 5, 0, 15, y1=10, side=side)
        play = after(carry, frames=tracked(7, run_on, 0, 5, sign=sign))
        assert play["cross_s"] == 3.4 and abs(play["cross_y"] - 20 / 3) < 1e-9
    assert not after(NOTHING_YET, run(2, 3, 15, 15, who=8, period=2))["through"]


def test_lane():
    for y, in_lane in ((7.0, True), (8.0, False), (-7.0, True)):
        play = after(run(0, 2, 0, 12, y0=y, y1=y))
        assert play["lane"] == in_lane and play["elsewhere"] == (not in_lane)
    # Crosses, but after 5 s: no side and no lane.
    late = after(run(0, 6, 0, 11))
    assert late["cross_s"] > 5
    assert not (late["lane"] or late["elsewhere"] or late["by_receiver"])


def test_marked_player_gets_it():
    to_the_mark = run(2, 3, 1, 1, who=8)
    assert after(NOTHING_YET, to_the_mark)["mark_ball"]
    assert not after(NOTHING_YET, run(1.2, 1.4, 0, 0, team=2, who=20), to_the_mark)["mark_ball"]


def test_ground_gained_before():
    """The pass is released at -1 s from x = 20, so the 5 s before it start at -6 s."""

    def gain(*runs):
        passes = pd.DataFrame([{"period": 1, "release": TOUCH - 10, "x_end": 20.0}])
        return gained_before(passes, control(pd.DataFrame(runs), {})).iloc[0]

    assert gain(run(-9, -1, -4, 20)) == 1.0  # 3 m/s
    assert gain(run(-13, -1, 2, 20)) == 0.0  # 1.5 m/s, which gains 7.5 m in 5 s
    received = run(-5, -1, 16, 20)
    assert gain(run(-9, -7, 0, 0, who=8), received) == 1.0  # in the air at -6 s, at x = 8
    assert gain(run(-9, -7, 9, 9, who=8), received) == 0.0  # the same, at x = 12.5
    unknown = run(-5, -1, 0, 20)
    assert np.isnan(gain(unknown))
    assert np.isnan(gain(run(-9, -5.5, 0, 0, team=2, who=20), unknown))

    # The first version measured from the start of the possession running at -6 s, so the 1.5 m/s
    # carry counted as a gain.
    labels = {
        "start_type": "pass_reception",
        "pass_outcome": "successful",
        "player_targeted_id": 8,
        "team_in_possession_phase_type": "create",
        "team_score": 0,
        "opponent_team_score": 0,
    }
    carry = run(-13, -1, 2, 20) | labels | {"event_id": "a"}
    reception = run(0, 1, 30, 30, who=8) | labels | {"event_id": "b"}
    passes = completed_passes(pd.DataFrame([carry, reception]))
    assert passes["gained_before_old"].tolist() == [1.0]


def bent_path(start, length, x, y, bend):
    """A run from (x[0], y[0]) to (x[1], y[1]) that bows forward in the middle."""

    def path(second):
        share = (second - start) / length
        forward = x[0] + (x[1] - x[0]) * share + bend * np.sin(np.pi * share)
        return forward, y[0] + (y[1] - y[0]) * share

    return path


def random_move(rng):
    """Up to eight possessions with bent, partly missing tracking."""
    runs, frames, start = [], {}, 0.0
    for number in range(rng.integers(2, 9)):
        length = rng.integers(3, 40) / 10
        team = 1 if number == 0 or rng.random() < 0.8 else 2
        x, bend = (rng.uniform(-8, 16), rng.uniform(-8, 22)), rng.uniform(-8, 8)
        player = int(rng.integers(7, 12)) + 20 * (team == 2)
        y = rng.uniform(-30, 30, 2)
        path, count = bent_path(start, length, x, y, bend), round(10 * length)
        skip = set(frame_at(start) + rng.integers(1, count, count // 5)) if count > 5 else ()
        frames |= tracked(player, path, start, start + length, skip)
        runs.append(run(start, start + length, *x, team, player, *y))
        start = round(start + length + rng.integers(1, 20) / 10, 1)
    return runs, frames


def slow_crossing(ball):
    """The first crossing found by walking through the frames one at a time: (seconds, y,
    player)."""
    last = None
    for now in ball.itertuples():
        if now.team_id != 1 or now.frame > TOUCH + 100:
            break
        if now.x >= 10:
            share = 1 if last is None else (10 - last.x) / (now.x - last.x)
            y = now.y if last is None else last.y + share * (now.y - last.y)
            return (now.frame - TOUCH) / 10, y, now.player_id
        last = now
    return np.inf, None, None


def test_against_a_slow_reference():
    """800 random moves against the slow walk, and the rules that must always hold. Through within 3
    s means within 5 s means within 8 s, because one crossing time answers all three."""
    rng, crossed = np.random.default_rng(0), 0
    for _ in range(800):
        runs, frames = random_move(rng)
        play = after(*runs, frames=frames)
        seconds, y, player = slow_crossing(control(pd.DataFrame(runs), frames))
        assert play["cross_s"] == seconds and play["through"] == (seconds <= 5)
        if np.isfinite(seconds):
            crossed += 1
            assert abs(y - play["cross_y"]) < 1e-9 and player == play["cross_by"]
            lost = min((r["frame_start"] for r in runs if r["team_id"] == 2), default=np.inf)
            assert TOUCH + 10 * seconds < lost  # never after losing it
        assert play["cross5_s"] <= play["cross_s"] <= play["cross15_s"]  # 15 m past means 10 m past
        places = play["lane"] + play["elsewhere"]
        carriers = play["by_receiver"] + play["by_mark"] + play["by_other"]
        assert places == carriers == play["through"]
    assert 200 < crossed < 700  # both answers came up often


def test_arrival_time():
    """20 m away on a pass of 1 s: at 5 m/s she needs 4 s, so she arrives 3 s after the touch. At 3
    m/s she needs 6.67 s and arrives 5.67 s after it. From 3 m away at 5 m/s she is there 0.4 s
    early."""
    passes = pd.DataFrame({"gap": [20.0, 3.0], "flight": [1.0, 1.0]})
    assert np.allclose(seconds_to_arrive(passes, 5), [3, -0.4])
    assert np.allclose(seconds_to_arrive(passes, 3), [20 / 3 - 1, 0])


def test_shared_matches():
    """The same cases in both groups: the difference is exactly zero, so its standard error is too.
    Treating the groups as unrelated would say otherwise. With no match in common the two agree."""
    rng = np.random.default_rng(0)
    passes = pd.DataFrame(
        {
            "match_id": np.repeat(np.arange(40), 30),
            "go": rng.random(1200) < 0.5,
            "through": rng.random(1200) < 0.3,
        }
    )
    nothing = pd.DataFrame(index=passes.index)
    assert np.allclose(difference(passes, passes, "through", nothing, nothing), 0)
    is_first = passes["match_id"] < 20
    groups, controls = zip(*((passes[half], nothing[half]) for half in (is_first, ~is_first)))
    (one, one_se), (two, two_se) = (effect(g, "through", c) for g, c in zip(groups, controls))
    gap, se = difference(*groups, "through", *controls)
    assert np.isclose(gap, one - two) and np.isclose(se, np.hypot(one_se, two_se), rtol=0.03)


def made_up_choices():
    """3,000 choices in 60 matches. Going takes 30 points off when she is covered and nothing when
    she isn't."""
    rng, n = np.random.default_rng(0), 3000
    passes = pd.DataFrame(rng.normal(size=(n, len(CONTROLS))), columns=CONTROLS)
    passes["match_id"] = np.arange(n) % 60
    passes["split"] = np.where(passes["match_id"] < 30, NWSL_TEST, WSL_TEST)
    passes["go"], covered = rng.random(n) < 0.5, rng.random(n) < 0.5
    passes["cover10"] = covered.astype(int)
    passes["goal_side"] = rng.random(n) < 0.5
    passes["mark_dist"], passes["aim_y"] = rng.uniform(1, 12, n), rng.uniform(-34, 34, n)
    passes["through"] = rng.random(n) < np.where(passes["go"] & covered, 0.2, 0.5)
    return passes


def in_situations(passes):
    """The review's table of situations, by check and league, and everything it printed."""
    printed = io.StringIO()
    with redirect_stdout(printed):
        cost._when(passes)
    table = pd.read_csv(TABLES / "review_when.csv").set_index(["check", "league"])
    return table, printed.getvalue()


def holm_by_hand(p_values):
    corrected, highest = {}, 0
    for place, (check, p) in enumerate(sorted(p_values.items(), key=lambda item: item[1])):
        highest = max(highest, min(1, p * (len(p_values) - place)))
        corrected[check] = highest
    return corrected


def assert_holm(table, tested):
    both = table.xs("Both", level="league")
    assert both["p"].notna().sum() == both["holm_p"].notna().sum() == tested
    for check, corrected in holm_by_hand(both["p"].dropna().to_dict()).items():
        assert np.isclose(both.loc[check, "holm_p"], corrected), check


COVERED = "covered: a teammate goal-side within 10 m"
ESTIMATES = ["with", "without", "effect", "low", "high", "p"]


def test_situations():
    """With goes and holds on both sides, all five are compared and the planted gap is found."""
    table, printed = in_situations(made_up_choices())
    assert table[ESTIMATES].notna().all(axis=None) and "N/A" not in printed
    assert_holm(table, tested=5)
    covered = table.loc[(COVERED, "Both")]
    assert covered["low"] < -30 < covered["high"] and covered["holm_p"] < 0.001


def test_situations_that_cannot_be_compared():
    """If nobody went, or nobody held, on one side of a situation, it is unavailable. The others
    keep their estimates and are corrected for four questions, not five."""
    passes = made_up_choices()
    whole, _ = in_situations(passes)
    covered = passes["cover10"] > 0
    for label, changed in {
        "no goes inside": passes.assign(go=passes["go"] & ~covered),
        "no holds inside": passes.assign(go=passes["go"] | covered),
        "no goes outside": passes.assign(go=passes["go"] & covered),
        "no holds outside": passes.assign(go=passes["go"] | ~covered),
        "nobody outside": passes.assign(cover10=1),
        "nobody inside": passes.assign(cover10=0),
    }.items():
        table, printed = in_situations(changed)
        assert table.loc[COVERED, [*ESTIMATES, "holm_p"]].isna().all(axis=None), label
        others = table.drop(index=COVERED, level="check")[ESTIMATES]
        assert others.notna().all(axis=None), label
        assert_holm(table, tested=4)
        assert "N/A" in printed and "nan" not in printed.lower(), label
        if label.startswith("nobody"):  # only the situation changed, so the others can't move
            assert np.allclose(others, whole.drop(index=COVERED, level="check")[ESTIMATES]), label


def test_situation_missing_in_one_league():
    """Only that league is unavailable. Both leagues together still count as a fifth question."""
    passes = made_up_choices()
    no_goes = (passes["split"] == WSL_TEST) & (passes["cover10"] > 0)
    table, _ = in_situations(passes.assign(go=passes["go"] & ~no_goes))
    missing = table.loc[COVERED, ESTIMATES].isna().all(axis=1)
    assert missing.to_dict() == {"NWSL": False, "WSL": True, "Both": False}
    assert_holm(table, tested=5)


def test_nothing_to_compare_prints_as_unavailable():
    passes = made_up_choices().assign(go=True)
    table, printed = in_situations(passes)
    assert table[[*ESTIMATES, "holm_p"]].isna().all(axis=None)
    assert "N/A" in printed and "nan" not in printed.lower()

    timed, printed = passes.assign(short=0.0, cross_s=2.0), io.StringIO()
    with redirect_stdout(printed):
        distance.run_time(SimpleNamespace(reach=timed, far=timed))
    assert "N/A" in printed.getvalue() and "nan" not in printed.getvalue().lower()

    assert describe(np.nan, np.nan) == describe(1.0, np.nan) == "N/A"
    assert describe(-2.5, 1.0) == "-2.5 [-4.5, -0.5]"


def test_stale_table_is_refused():
    table = pd.DataFrame({"a": [1]})
    for path in (measure.PASSES, measure.DETAILS):
        measure.save(table, path)
        assert len(measure.load(path)) == 1
        pd.DataFrame({"a": [1]}).to_parquet(path)  # saved by some other version of the code
        assert measure.load(path, needed=False) is None
        with stops_with(SystemExit, "older than the code"):
            measure.load(path)


def test_split():
    planning, test = set(REPORT["planning"]), set(REPORT["test"])
    assert (len(planning), len(test), len(planning & test)) == (50, 205, 0)


def test_missing_matches_stop_everything():
    with stops_with(SystemExit, "Nothing was analyzed"):
        require_report_matches([1, 2, 3])

    # All the event data is there, but one of the two matches has no tracking file.
    for match_id, files in ((1, ["match.json", "tracking.jsonl.gz"]), (2, ["match.json"])):
        (RAW / str(match_id)).mkdir(parents=True)
        for name in files:
            (RAW / str(match_id) / name).touch()
    with patch.dict(REPORT, planning=[hashed(1)], test=[hashed(2)]):
        with stops_with(SystemExit, "1 without tracking"):
            require_report_matches([1, 2])
        (RAW / "2" / "tracking.jsonl").touch()
        assert require_report_matches([1, 2]) == ([1], [2])


if __name__ == "__main__":
    tests = {name: test for name, test in list(globals().items()) if name.startswith("test_")}
    for name, test in tests.items():
        test()
        print("ok  ", name.removeprefix("test_").replace("_", " "))
    print(f"passed: {len(tests)} groups")
