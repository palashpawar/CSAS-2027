---
title: "The Press That Never Happened: Evaluating Defensive Decisions Before the First Touch"
fontsize: 11pt
indent: true
abstract: |
  Traditional pressing metrics overlook moments when a defender could have pressed but held. Using tracking data on 14,366 passes from 205 NWSL and WSL matches, this paper examines how the nearest defender's decision during ball travel relates to subsequent attacking progression. After adjusting for context, opponents advanced ten meters past the receiver within five seconds 2.3 percentage points less often in the NWSL and 4.3 points less often in the WSL when the defender closed down, although the NWSL interval just includes zero. In exploratory analysis, the difference exceeded five points in both leagues when the defender could theoretically have come within three meters of the receiver. Evidence of selection bias limits causal interpretation. These findings are translated into an interactive film-review tool that helps analysts flag and review overlooked pressing opportunities.
---

## Introduction

A pass is on its way to an opponent. The nearest defender is about seven meters away, with just over a second until the first touch. Should she close down now, or hold her position?

FIFA's training site tells the first defender to "anticipate and engage as the ball is travelling" [1]. Going has a cost, because it opens the space she leaves (Figure 1). If she holds, a pressing count records nothing at that moment. When a defender could close down an opponent before the first touch, what happens when she goes, compared with when she holds?

![Figure 1](figures/go1_decision.png)

**Figure 1.** The same moment, two decisions. White circles are attackers. Illustration, not a real play.

## Related Work

Most pressing research starts from presses that happened. Some studies value presses or predict how they end [2, 3, 4], two alter a press inside a model [2, 5], and others turn arrival time into a measure of pressure [6, 7]. The closest work found that opponents progressed after 7% of final-third presses that arrived with the ball, against 24% when they had held it for over two seconds [8], but every player in it was pressed. I found no earlier study that compares defenders who went with observed defenders who held. This paper does.

## Data and Methods

### Data and Definitions

I used SkillCorner tracking and event data from 161 NWSL 2025 matches and 94 WSL 2024/25 matches, with 139,100 completed passes that could be measured.

**Release** is when the passer's possession ends, and **touch** is when the receiver's begins. Each case is a completed open-play pass lasting 0.5 to 3 seconds. The nearest outfield defender was 3 to 20 meters away and *uncommitted*, moving less than 1 m/s toward or away from the receiver just before release.

- **Go:** she closes at 2 m/s or more while the ball travels.
- **Hold:** she closes at 1 m/s or less. Cases in between are excluded.
- **In reach:** running at 5 m/s, she would be within 6 meters at the touch. About half went.
- **Played through:** within five seconds of the touch, and before losing the ball, the attack controls it at least 10 meters beyond where the receiver was heading.

All of these are measured from where the receiver was *heading* at release because her later movement may respond to the defender. A pass in the air counts only once a teammate controls it.

### Adjusting for Context

Defenders do not go at random, so the main estimate is a linear regression with 22 controls, including distance, travel time, cover, receiver movement, pass difficulty, and score:
$$Y_i = \alpha + \beta\thinspace\mathrm{Go}_i + \mathbf{X}_i^{\top}\boldsymbol{\gamma} + \varepsilon_i,$$
where $Y_i$ is 1 if pass $i$ was played through and 0 otherwise, $\mathbf{X}_i$ holds the controls (some also squared), and $\beta$ is the reported gap. Standard errors are clustered by match. I repeat the estimate with a doubly robust method built on boosted trees, always fitted on other matches [9].

Every control is measured at release except the pass's time, speed, and height. Unrecorded factors, such as a coach's instructions, could bias the comparison, so two planned checks should be near zero if it is fair [10]: whether the attack gained 10 meters in the five seconds *before* the pass, and the same gap for defenders 16 to 35 meters away who would finish more than 8 meters short.

### What Was Set in Advance

I chose every definition using 50 NWSL matches, recorded them with the hypotheses, and only then analyzed the 205 matches behind every result below (111 NWSL, 94 WSL). I had used the NWSL events, and tracking from two of these matches, for an earlier question.

A league counted as confirmed if its adjusted interval was entirely below zero and the ground gained before the pass showed no gap in the same direction. The far defenders were a warning only, because they can still arrive within the five seconds. Everything added after these results, including Sections 4.3 and 4.4, is exploratory. Afterward, I also corrected a timing error that had counted some late progress, moving the combined gap from −4.1 to −3.4. SkillCorner then revised seven of the test matches, and every result here uses the revised files (`corrections.md`).

## Results

### Main Result

In both leagues the attack played through less often when the defender went (Table 1). The primary finding met the prespecified confirmation criterion in the WSL but did not replicate in the NWSL, whose interval includes zero. The NWSL met it before SkillCorner's revision ([−4.9, −0.1]).

<!-- PDF
\begin{table}[H]
\centering\small
\caption{Going minus holding on the 205 test matches, in percentage points, with 95\% intervals. On holds, the attack played through 32\% of the time in both leagues.}
\begin{tabular}{@{}lrlrl@{}}
\toprule
 & \multicolumn{2}{c}{NWSL} & \multicolumn{2}{c}{WSL} \\
\cmidrule(lr){2-3}\cmidrule(l){4-5}
 & Gap & 95\% interval & Gap & 95\% interval \\
\midrule
\multicolumn{5}{@{}l}{\textit{Planned}} \\
\quad Raw, no adjustment & −1.8 & & −2.9 & \\
\quad \textbf{Adjusted (main result)} & \textbf{−2.3} & \textbf{[−4.8, +0.1]} & \textbf{−4.3} & \textbf{[−7.0, −1.6]} \\
\quad Boosted trees & −3.5 & [−6.2, −0.9] & −5.1 & [−8.1, −2.1] \\
\quad Out of reach & +1.1 & [−3.8, +5.9] & −2.8 & [−8.7, +3.2] \\
\quad Shot against, defending third & −2.0 & [−6.6, +2.6] & −0.5 & [−5.1, +4.0] \\
\addlinespace
\multicolumn{5}{@{}l}{\textit{Planned checks, should be near zero}} \\
\quad Ground gained before the pass & +5.4 & [+3.0, +7.8] & +7.9 & [+5.2, +10.7] \\
\quad Too far away to arrive & −3.8 & [−11.2, +3.7] & −11.5 & [−20.0, −2.9] \\
\addlinespace
\multicolumn{5}{@{}l}{\textit{Exploratory}} \\
\quad Stricter version & −1.8 & [−4.5, +0.9] & −3.7 & [−6.6, −0.8] \\
\quad Could get within 3 m & −5.4 & [−8.5, −2.4] & −6.0 & [−9.0, −3.0] \\
\midrule
Passes in reach & 7,343 & & 7,023 & \\
\bottomrule
\end{tabular}
\end{table}
-->

**Table 1.** Going minus holding on the 205 test matches, in percentage points, with 95% intervals. On holds, the attack played through 32% of the time in both leagues.

| | NWSL gap | 95% interval | WSL gap | 95% interval |
|---|---:|---|---:|---|
| *Planned* | | | | |
| Raw, no adjustment | −1.8 | | −2.9 | |
| **Adjusted (main result)** | **−2.3** | **[−4.8, +0.1]** | **−4.3** | **[−7.0, −1.6]** |
| Boosted trees | −3.5 | [−6.2, −0.9] | −5.1 | [−8.1, −2.1] |
| Out of reach | +1.1 | [−3.8, +5.9] | −2.8 | [−8.7, +3.2] |
| Shot against, defending third | −2.0 | [−6.6, +2.6] | −0.5 | [−5.1, +4.0] |
| *Planned checks, should be near zero* | | | | |
| Ground gained before the pass | +5.4 | [+3.0, +7.8] | +7.9 | [+5.2, +10.7] |
| Too far away to arrive | −3.8 | [−11.2, +3.7] | −11.5 | [−20.0, −2.9] |
| *Exploratory* | | | | |
| Stricter version | −1.8 | [−4.5, +0.9] | −3.7 | [−6.6, −0.8] |
| Could get within 3 m | −5.4 | [−8.5, −2.4] | −6.0 | [−9.0, −3.0] |
| Passes in reach | 7,343 | | 7,023 | |

The gap is modest. A team holds in reach about 17 times a match on camera and is played through on about 6. Even if fully causal, always going would prevent less than one. Two other hypotheses failed: I could not show fewer shots in the defending third or a smaller gap out of reach.

### Testing the Result

**Other definitions.** The gap holds under most alternatives (Figure 2), including defender and receiver fixed effects, which give −3.0 [−4.9, −1.1] for the leagues combined. The main exception is the first three seconds, with no overall gap.

**A stricter version.** Some holds were defenders backing off, and those who went were often already drifting toward the receiver, by 1.1 standard deviations. This version drops those holds and cases too close to register as going, and controls for how everyone was moving. I had committed to reducing the claim if either interval touched zero. The NWSL's does here too, so I stand behind the WSL result only, although the leagues may not differ (1.9 points [−1.7, +5.6]). Among defenders nearly standing still, the combined gap also includes zero (−1.9 [−4.3, +0.6]).

![Figure 2](figures/go2_checks.png)

**Figure 2.** Estimates with 95% intervals. The shaded band is the main result.

**The two checks.** Neither came back at zero. When defenders went, the attack had more often just gained ground. This points the other way, so it passes the rule, and adjusting changes little.

**The far defenders.** This is the most serious problem. If going worked by reaching the receiver early, defenders who could not arrive in time should show little gap. In the WSL they show a gap of −11.5 [−20.0, −2.9], larger than the main result, though imprecise. The estimate barely changes when I adjust for position (−10.2) or leave out defenders who would be in reach at 7 m/s (−9.9 [−22.0, +2.2], which now includes zero). This is the same league whose result I stand behind, so some or all of the main gap may reflect *when* defenders go, not what going achieves.

Two further results agree. I had committed to crediting the individual defender only if the gap was clearly larger up close than far away, which I could not show (−3.2 points [−8.7, +2.0]). By ten seconds after the touch, the gap is similar whether she could nearly arrive (−8.6) or was too far away (−8.7). I therefore report an association, not an effect.

A hidden factor twice as strong as distance, the most influential control, would bring zero into the combined interval [11].

### How Close Is Close Enough

Within reach, the closer she could get, the wider the gap (Figure 3). When she could get within 3 meters it exceeds 5 points in both leagues, and the stricter version barely moves it (−5.6 and −5.6). From 3 to 6 meters short, there is no gap over five seconds (+0.5 [−2.7, +3.7]), but within three seconds *more* attacks got past when she went (+6.6 points [+4.1, +9.2]), though boosted trees clearly agree only in the NWSL.

![Figure 3](figures/go3_distance.png)

**Figure 3.** The adjusted gap by how close she could get, with a 95% band for both leagues together. Exploratory.

**Three meters is a coaching heuristic, not a tested boundary.** I noticed it in these results, and in resampled matches the best cut-off ran from 0.7 to 6.3 meters short.

As a sensitivity analysis, I estimated the 3-meter result 1,458 ways, varying speeds, cut-offs, controls, and the definition of played through. The combined gap was negative every time, with an interval entirely below zero in 1,445 versions (1,245 for the NWSL alone). The pattern does not hinge on one choice, but this is not independent validation: every version reuses the same matches.

### Where the Attack Gets Through

After the main result, I recorded a guess that going would open the space she left. I did not find it (Figure 4). When she went, her side dropped by 4.5 points [3.0, 6.1] and the other barely moved (+1.4 [−0.2, +3.0]). Split by her lane instead, far defenders show the same pattern, so she may not be the reason.

![Figure 4](figures/go4_side.png)

**Figure 4.** Where the attack got through, for defenders starting at least 2 m to one side. "Her side" is where she started, not the exact spot she left. Left: both leagues. Exploratory.

## Practical Application

**On the field.** Table 2 turns the 3-meter heuristic into starting distances.

<!-- PDF
\begin{table}[H]
\centering\small
\caption{The farthest she can start and still get within 3 meters at 5 m/s (exploratory heuristic).}
\begin{tabular}{@{}lcccc@{}}
\toprule
Pass takes & 0.5 s & 1.0 s & 1.5 s & 2.0 s \\
\midrule
Starting distance & 5.5 m & 8 m & 10.5 m & 13 m \\
\bottomrule
\end{tabular}
\end{table}
-->

**Table 2.** The farthest she can start and still get within 3 meters at 5 m/s (exploratory heuristic).

| Pass takes | 0.5 s | 1.0 s | 1.5 s | 2.0 s |
|---|---|---|---|---|
| Starting distance | 5.5 m | 8 m | 10.5 m | 13 m |

Five meters per second is a yardstick. Defenders in this group who went closed at about 2.7 m/s and were typically 4 meters away at the touch.

<!-- PDF \clearpage -->

**In the film room.** The offline tool (`tool/go_or_hold.html`) does the Table 2 calculation and keeps a clip log (Figure 5).

1. Pause at release and find the nearest outfield defender. Skip the clip if she is already closing.
2. If she could have come within 3 meters but held, log the clip. Expect about 11 per team per match.
3. Play five seconds. Note whether the attack got 10 meters past the receiver, and on which side. Look for a side that repeatedly gives way.

![Figure 5](figures/go5_tool.png)

**Figure 5.** The film-review tool with three made-up clips (abridged).

**Why review holds if the true effect may be zero?** The far-defender result allows for that, but the value of review does not rest on the effect. An overlooked opportunity here means that a defender *could* have arrived, not that she *should* have gone. Timing and distance are enough to find such moments, which pressing counts omit. A coach can then judge each hold against the team's own plan: whether she saw the trigger, had cover, started in the right place, or held on purpose. The estimates suggest which clips to watch first, not which decision was right. Turning holds into presses may not help, and I have not tested whether this review improves results.

**What the results do not support.** Go rates should not rank teams, because they barely agreed between random halves of a team's matches. None of the five situations tested made holding reliably better.

<!-- PDF \newpage -->

## Limitations

- **Movement, not intent.** The decision is inferred from how she moved.
- **Completed passes on camera.** Balls won before the touch are missing, and so are the 26% of passes where either player was off camera.
- **Travel time is not known at release.** Predicting it gives a similar gap (−4.5).
- **One season per league.** A test of the 3-meter pattern on new matches is written (`next_test.md`), but too few have been released.

## Conclusion

Traditional pressing metrics count presses. They miss the decisions that never become recorded pressing events, and about half of the defenders compared held. Opponents played through less often when a defender closed down during ball travel, most clearly when she could nearly arrive, and I did not find the expected cost on the side she left. How much of this is the decision itself remains open, because the NWSL result just missed its planned rule and the far defenders point to selection. The central contribution does not depend on that answer: tracking data can find the press that never happened, and a coach can then ask why she held.

## References <!-- PDF {-} -->

<!-- PDF \small -->

1. FIFA Training Centre. On the training ground with Roger Schmidt: Part 2. July 1, 2025.
2. Merckx, S., et al. Measuring the effectiveness of pressing in soccer. MLSA Workshop, 2021.
3. Lee, M., et al. exPress: Contextual valuation of individual players within pressing situations in soccer. MIT Sloan Sports Analytics Conference, 2025.
4. Almona, D., & Rayce, N. Forced Turnover: Evaluating pressing effectiveness in soccer. Carnegie Mellon University, 2025.
5. Song, Y., et al. Structural pressure networks and the collective resolution of high-pressing sequences in football. arXiv:2611.39934, 2026.
6. Bekkers, J. Pressing Intensity: An intuitive measure for pressing in soccer. arXiv:2501.04712, 2025.
7. Narizuka, T., et al. Quantifying defensive pressure on the ball carrier in soccer based on minimum arrival time. arXiv:2606.09452, 2026.
8. Harrison, T. Pressing the ball reception can improve high press efficiency. Cambio de Juego, September 12, 2025.
9. Chernozhukov, V., et al. Double/debiased machine learning for treatment and structural parameters. *The Econometrics Journal*, 21(1), 2018.
10. Lipsitch, M., et al. Negative controls: A tool for detecting confounding and bias in observational studies. *Epidemiology*, 21(3), 2010.
11. Cinelli, C., & Hazlett, C. Making sense of sensitivity: Extending omitted variable bias. *Journal of the Royal Statistical Society: Series B*, 82(1), 2020.
