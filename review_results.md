# What I found when I challenged my own result (December 22, 2026; part F added December 29, numbers updated December 30)

The plan is in `review_plan.md`; each part of it was committed before it ran. Code: `scripts/11_details.py` (measurements) and
`scripts/12_review.py` with `csas/review/` (analysis). Numbers are percentage points, going minus holding, on the 205 test matches, with 95% intervals.
**Everything here came after the main results, so none of it confirms anything.** `analysis_plan.md` and `next_test.md` haven't changed.

All numbers are from the December 30 rerun, after I fixed how the outcome is timed and SkillCorner revised seven matches (`corrections.md`).

| Kind of result | What |
|---|---|
| Set in advance | The main result in both leagues, the out-of-reach comparison, shots, both checks that should be zero |
| Written down after seeing the main results, before running | Everything in this file |
| Noticed in the results | Within 3 m, late arrivals, her side of the receiver |

## How I picture the comparison

```mermaid
flowchart LR
  S["What the defender sees at release:<br/>distance, cover, score, runners, team press"] --> G["Go or hold<br/>(treatment)"]
  S --> Y["Played through within 5 s<br/>(outcome)"]
  U["What I can't see:<br/>instructions, body shape, a heavy pass"] -.-> G
  U -.-> Y
  B["How the ball was hit"] --> T["Travel time"]
  T --> G
  T --> Y
  G --> R["Where the receiver ends up,<br/>what teammates do next"]
  R --> Y
  G --> C["Pass completed<br/>(selection)"]
  B --> C
  C --> Y
```

- **Confounders** (left): 22 are controlled. Three describe the pass itself and aren't measured at release: its travel time, speed and height. Distances and positions that use where
  the receiver was heading also depend on the real travel time. The rest are measured at release or in the half-second before. `analysis_plan.md` names only the travel time, which was incomplete.
- **After the decision** (right): the receiver's real position and teammates' later movement could be results of going, so neither is in the main
  model. That is why distance is measured to where the receiver was heading. Teammates' movement appears only as a check.
- **Selection:** only completed passes and players on camera. If going spoils passes, those cases are missing. I can't fix that, and I can't sign it.
- **Middle speeds** (making up 1 to 2 m/s) are left out. Counting every pass, with going at 1.5 m/s or more, gives -3.1.
- **Overlapping windows:** passes in the same possession share outcomes, so every interval, including those for differences between groups, is clustered by match or resamples whole matches.
- **Folds:** the boosted trees are fitted with whole matches held out, so no match helps predict itself.

## A. My definitions had weaknesses

7% of holds were defenders backing off. 11% of goes would have happened if the defender had just kept moving as she was. 0.6% were too close to be
able to "go". Half the "uncommitted" defenders were moving faster than 1.5 m/s in some direction, so "standing still" is the wrong picture.

| Version | NWSL | WSL | Both |
|---|---|---|---|
| As planned | -2.3 [-4.8, +0.1] | -4.3 [-7.0, -1.6] | -3.4 [-5.2, -1.5] |
| Holds that didn't back off | -1.4 [-4.0, +1.1] | -4.0 [-6.6, -1.4] | -2.8 [-4.6, -1.0] |
| **The rule I wrote** (that, plus possible cases, plus movement controls) | **-1.8 [-4.5, +0.9]** | **-3.7 [-6.6, -0.8]** | -3.0 [-4.9, -1.0] |
| Travel time guessed from the pass's length at release, height and difficulty | -4.0 | -4.9 | -4.5 [-6.3, -2.8] |
| Moving slower than 1.5 m/s in any direction | -0.9 [-4.4, +2.5] | -2.4 [-6.1, +1.2] | -1.9 [-4.3, +0.6] |

**The rule was missed in the NWSL, so I rewrote the claim.** Defenders who went closed at 2.7 m/s (median), not 5. Among those who could get within 3 m
at 5 m/s, the typical one who went was 3.9 m from the receiver at the touch.

## B. One defender, or the whole team?

- **Both checks still fail.** With movement controls: ground gained before +5.5 [+3.7, +7.3]; too far away -10.3 [-16.4, -4.3]. The far check fails with
  both leagues together (-6.8 [-12.6, -1.1]), mostly because of the WSL. Leaving out any one team keeps it between -7.9 and -5.6.
- **It isn't teammates pushing up together.** Speed of defenders 20 m or more away: -0.2 per m/s [-1.5, +1.1]. The nearest defender: -2.1 [-2.8, -1.5].
- **Fade with distance: not shown.** Close minus far is -3.2 [-8.7, +2.0]. By my rule, the reading that this is one defender's doing is **not supported**.
- **I can't show that 3 m is a boundary.** A step at 3 m and a straight line fit equally well. The best cut-off is 1.5 m, and it moves between 0.7 and 6.3 m when matches are resampled. On matches left out of the fit, every shape
  improves on "no difference" by 0.2% or less. Distance and time kept apart did slightly better than meters short, but not enough to justify a decision map.
- **Close against 3 to 6 m:** -4.0 [-5.9, -1.9], read off the smooth curve. Fitted as a group of its own, 3 to 6 m is +0.5 [-2.7, +3.7], so the curve is the cautious version. Within 3 m: NWSL -5.4, WSL -6.0, both -5.7 [-7.8, -3.5]; under the strict rule -5.6, -5.6, -5.8.
- **Balance:** the largest standardized difference is 1.08 before weighting (her speed towards where the receiver is heading) and 0 after. Overlap-weighted main result
  -3.5 [-5.6, -1.4]. 13% of main cases, and 28% of far cases, have a predicted chance of going outside 5% to 95%.
- **Influence:** leaving out one team at a time, -3.8 to -3.1; one opponent, -4.0 to -2.8; one match, -3.5 to -3.2.

## C to E. What going costs

I guessed that the lane the defender leaves would be used more. **It was used less.**

| Where the attack got through | NWSL | WSL | Both |
|---|---|---|---|
| Her lane (7.5 m either side of where she stood) | -1.8 [-3.6, -0.0] | -3.7 [-5.7, -1.8] | -2.8 [-4.1, -1.5] |
| Anywhere else | -0.5 | -0.5 | -0.6 [-2.0, +0.8] |
| Her side of the receiver (held: 14.4%) | -3.5 [-5.5, -1.6] | -5.5 [-7.9, -3.1] | -4.5 [-6.1, -3.0] |
| The other side (held: 18.4%) | +1.6 | +1.2 | +1.4 [-0.2, +3.0] |

- Boosted trees agree (her side -5.0, other side +0.1). The attacker she left doesn't get the ball more often (-0.6 [-2.0, +0.8]).
- **Rival explanation: she holds because she sees danger coming down her lane.** Defenders go 47% of the time with an attacker ahead in the lane and 62% without.
  Controlling for that danger leaves her side at -4.4 and the main result at -3.2 [-5.2, -1.3].
- **But the far group shows the same lane pattern, only bigger** (-12.1), so where the gap sits doesn't prove the defender causes it.
- **Arriving late.** 3 to 6 m short, through within 3 s: NWSL +8.6 [+5.1, +12.1], WSL +4.7 [+1.0, +8.4], both +6.6 [+4.1, +9.2]. Gone by 5 s (+0.5). Boosted trees: NWSL +5.4 [+0.8, +10.1],
  WSL +2.9 [-2.0, +7.7], both +2.7 [-0.4, +5.7]. It met the rule I wrote, but the WSL depends on the method, so it is a lead.

**When is holding the better call?** I tested five situations: cover within 10 m, an attacker nearby, the defender goal-side, a central receiver, a receiver running at goal.
None survives a Holm correction, and the leagues disagree in sign on three. No advice from this.

## F. Who the defender is, when the gap opens, and my own choices (added December 29)

I had called part E the last analysis. Two objections still had no answer, so I planned this part in `review_plan.md`, committed it, and ran it. Same matches, so
exploratory like the rest.

| Version | NWSL | WSL | Both |
|---|---|---|---|
| Main result, plus her position | -2.5 [-5.0, -0.1] | -4.1 [-6.8, -1.4] | -3.4 [-5.2, -1.6] |
| Main result, same defender and same receiver | -2.8 [-5.3, -0.2] | -3.2 [-5.9, -0.4] | -3.0 [-4.9, -1.1] |
| 3 m or less, same defender and same receiver | -6.2 [-9.2, -3.2] | -5.9 [-9.0, -2.8] | -6.0 [-8.2, -3.8] |
| Too far away, plus her position | -3.4 [-10.9, +4.2] | -10.2 [-18.5, -1.9] | -6.3 [-12.0, -0.6] |
| Too far away, through before she could arrive at 5 m/s | +1.1 [-2.7, +4.9] | +2.3 [-3.2, +7.9] | +1.4 [-1.7, +4.6] |
| Too far away, through before she could arrive at 3 m/s (corrected) | -2.6 [-9.7, +4.5] | -8.0 [-16.5, +0.5] | -4.7 [-10.1, +0.8] |

- **Who she is doesn't explain the main result.** By my rule, neither version changes the claim.
- **Position doesn't explain the WSL's far gap.** By my rule, that failure is **unexplained**, and I stopped there.
- **Before she could arrive: not a pass.** At 5 m/s there is no sign of a gap, but it happens on only 6.5% of holds, and the interval allows a bias of up to 1.7 points. At 3 m/s it
  happens on 46%, and both leagues lean the way the main result does. The combined interval includes zero, but it allows a bias of up to 10.1 points. So this check doesn't
  clear the far group. My first version of the 3 m/s row had an arithmetic mistake that made it look like nothing was there (`corrections.md`, 5).
- **By ten seconds the gap is about the same at every distance:** close -8.6 [-10.9, -6.3], 3 to 6 m -5.8 [-9.2, -2.5], too far away -8.7 [-13.9, -3.6]. This was already in
  the B4 table and I hadn't reported it. A far defender can have arrived by then, so it may be her, or it may be better moments. I can't tell which.
- **1,458 versions of the 3 m result.** Both leagues together: below zero in all of them, whole interval below zero in 1,445, from -0.8 to -18.0. NWSL: 1,454 and 1,245, from +0.4 to -17.4.
  WSL: 1,458 and 1,454, from -1.7 to -19.6. They share the same matches, so this shows the result doesn't hang on one choice. It doesn't confirm it.

## Tried and left out of the report

- **Expected-threat or possession-value outcomes:** they need a model on top, and the ball's position five seconds later already says the same (-1.9 m [-2.5, -1.3]).
- **A distance by travel-time decision map:** barely beats one line (see B).
- **Confirming 3 m on new matches:** 1 of the 66 missing matches is out, and `next_test.md` needs 50. I haven't opened it.

## Mistakes I found on the way

- I first timed a receiver's own carry from her first touch and not from when she got 10 m past. That made two early numbers wrong. Fixed and rerun. I wrote here that the main
  outcome was never affected. It was, by the same mistake: `corrections.md` has the fix and what it changed.
- The interval I used to give for "in reach against out of reach" treated the two groups as independent, though they come from the same matches. Fixed too: -3.0 [-7.1, +1.2], so still not
  confirmed.

## Added December 29: does the far group overlap with "in reach"?

No. A far defender has to start 16 to 35 m away **and** finish more than 8 m short at 5 m/s, as planned. In reach means 6 m short or less. No pass is in both.
Without the 8 m rule, 263 of the 2,940 defenders 16 to 35 m away (157 of 1,831 in the NWSL, 106 of 1,109 in the WSL) could have finished within 6 m.

Leaving out everyone in reach at 5 m/s therefore changes nothing. I also left out everyone who would be in reach if they ran faster. This is exploratory:

| Far group | NWSL | WSL | Both | Passes left |
|---|---|---|---|---|
| As planned | -3.8 [-11.2, +3.7] | -11.5 [-20.0, -2.9] | -6.8 [-12.6, -1.1] | 2,093 |
| Also out of reach at 6 m/s | -3.9 [-11.6, +3.8] | -11.0 [-19.7, -2.3] | -6.8 [-12.7, -0.9] | 2,048 |
| Also out of reach at 7 m/s | +3.4 [-5.6, +12.4] | -9.9 [-22.0, +2.2] | -2.1 [-9.6, +5.4] | 1,337 |
| Also out of reach at 8 m/s | +5.7 [-5.9, +17.4] | -8.3 [-23.3, +6.7] | +1.2 [-8.7, +11.1] | 774 |

The combined gap shrinks as the group gets harder to reach, but the WSL one stays large and too few passes are left to settle it. The check still counts against the
WSL result. From `scripts/09_after_the_fact.py`, part 4.
