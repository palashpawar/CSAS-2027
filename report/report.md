---
title: "The Press That Never Happened: Evaluating Defensive Decisions Before the First Touch"
fontsize: 11pt
indent: true
abstract: |
  When a defender decides not to press, nothing gets recorded, so studies of pressing tend to miss half of the decision. We used tracking data to compare defenders who closed down while the ball was traveling with defenders who could have and held. On 14,342 passes from 205 NWSL and WSL matches set aside for the test, the attack played through within five seconds less often when she went, by 2.5 percentage points in the NWSL and 4.2 in the WSL, from 32% when she held. Both leagues met the rule we wrote in advance, the NWSL only just, and under a stricter definition its interval includes zero. Two checks that should have come back at zero didn't, so this is an association, and part of it may be defenders choosing their moments. Two patterns we found afterwards matter most for film review. The gap is clearest when she could nearly arrive, and it sits on her own side, where we expected going to leave a hole.
---

## Introduction

A pass is on its way to an opponent. You are the nearest defender, about seven meters off. You have a bit over a second before the first touch. Do you go now, or hold your position?

FIFA's training site asks the first defender to "anticipate and engage as the ball is travelling" [1]. But going has a cost: the space you leave is now open (Figure 1). And if you hold, no event is logged, so the choice never reaches the analyst. Our question is about that choice. When a defender could close down an opponent before the first touch, what happens when she goes compared with when she holds?

![The same moment, two choices. White circles are attackers. Drawn by hand, using typical distances.](go1_decision.pdf){width=98%}

## Related Work

Most pressing research starts from presses that happened. Some studies value them or predict how they end [2, 3, 4], two also move a presser inside their models [2, 5], and others turn arrival time into a measure of pressure [6, 7]. In the work we read, nobody compares defenders who went with defenders who could have gone and didn't.

The closest is Tom Harrison's. In StatsBomb events, opponents progressed after 7% of final-third presses that arrived with the ball, against 24% when they'd had it for over two seconds [8]. That covers pressed players only. We add the missing side: the same kind of pass when the defender held.

## Data and Methods

### Data and Definitions

We used SkillCorner tracking (10 frames a second) and event data for 161 NWSL 2025 matches and 94 WSL 2024/25 matches, with 139,055 completed passes we could measure.

**Release** is when the passer's possession ends, and **touch** is when the receiver's begins. The situation is measured at release, except for the pass's travel time, and outcomes only count after the touch.

Each case is a completed open-play pass lasting 0.5 to 3 seconds. We keep the nearest outfield defender if she was 3 to 20 meters away and *uncommitted*: moving less than 1 m/s toward or away from the receiver just before release.

- **Go:** she makes up at least 2 m/s of the distance while the ball travels.
- **Hold:** she makes up 1 m/s or less. We leave out the ones in between.
- **In reach:** running at 5 m/s, she'd be within 6 meters at the touch. About half go.
- **Played through:** within five seconds of the touch, and before losing the ball, the attack controls it 10 meters or more beyond where the receiver was heading.

We time that last one frame by frame, and a pass in the air counts only once a teammate controls it. We use where the receiver was *heading* at release because her later movement may be a response to the defender.

### Adjusting for Context

Defenders don't go at random, so we adjust for 22 things, including distance, travel time, how the defense was already moving, cover, who she would leave free, the receiver's movement, the difficulty of the pass and the score. The main estimate is a linear regression,

$$Y_i = \alpha + \beta\,\mathrm{Go}_i + \mathbf{X}_i^{\top}\boldsymbol{\gamma} + \varepsilon_i,$$

\noindent where $Y_i$ is 1 if pass $i$ was played through and 0 if not, $\mathbf{X}_i$ holds the controls (some also squared), and $\beta$ is the gap we report. Standard errors are clustered by match. We repeat it with a doubly robust method built on boosted trees, always fitted on other matches [9].

We left out what happens after the decision, because going may cause it. We can't adjust for what the data doesn't record, like a coach's instructions, so we added two checks that should come back near zero if the comparison is fair [10]. The first is whether the attack had gained 10 meters or more in the five seconds *before* the pass. The second repeats the comparison for defenders 16 to 35 meters away, who can't arrive by the touch.

### What Was Set in Advance

We picked every definition using 50 NWSL matches, wrote them down with our hypotheses, and only then ran the analysis on the 205 matches behind every result below: 111 from the NWSL and all 94 from the WSL. (We had used the NWSL events, and tracking from two of these matches, for an earlier question.)

A league counted as confirmed if its adjusted interval was entirely below zero, and if the ground gained before the pass didn't show a gap in that same direction. The far defenders were only a warning light, because they can still arrive within the five seconds.

The first two blocks of Table 1 were planned. Everything we added after seeing them, including Sections 4.3 and 4.4, is exploratory. We also fixed a timing mistake in our code that had counted some late progress, which took the combined gap from −4.1 to −3.4. The definitions didn't change (`corrections.md`).

## Results

### Main Result

In both leagues the attack played through less often when the defender went, and both meet the rule, the NWSL only just (Table 1).

\begin{table}[H]
\centering\small
\caption{Going minus holding on the 205 test matches, in percentage points, with 95\% intervals. When defenders in reach held, the attack played through 32\% of the time in both leagues.}
\begin{tabular}{@{}lrlrl@{}}
\toprule
 & \multicolumn{2}{c}{NWSL} & \multicolumn{2}{c}{WSL} \\
\cmidrule(lr){2-3}\cmidrule(l){4-5}
 & Gap & 95\% interval & Gap & 95\% interval \\
\midrule
\multicolumn{5}{@{}l}{\textit{Set in advance}} \\
\quad Raw, no adjustment & −1.8 & & −2.9 & \\
\quad \textbf{Adjusted (main result)} & \textbf{−2.5} & \textbf{[−4.9, −0.1]} & \textbf{−4.2} & \textbf{[−7.0, −1.5]} \\
\quad Boosted trees & −3.8 & [−6.4, −1.2] & −6.2 & [−9.2, −3.3] \\
\quad Out of reach & +1.1 & [−3.8, +6.0] & −2.8 & [−8.7, +3.1] \\
\quad Shot against, defending third & −1.8 & [−6.4, +2.8] & −0.1 & [−4.7, +4.5] \\
\addlinespace
\multicolumn{5}{@{}l}{\textit{Checks, should be near zero}} \\
\quad Ground gained before the pass & +4.9 & [+2.5, +7.3] & +7.9 & [+5.1, +10.6] \\
\quad Too far away to arrive & −3.9 & [−11.3, +3.5] & −11.7 & [−20.3, −3.1] \\
\addlinespace
\multicolumn{5}{@{}l}{\textit{Exploratory}} \\
\quad Stricter version & −2.0 & [−4.6, +0.7] & −3.7 & [−6.6, −0.8] \\
\quad Same defender, same receiver & −2.8 & [−5.3, −0.3] & −3.2 & [−5.9, −0.4] \\
\quad Could get within 3 m & −5.4 & [−8.4, −2.3] & −5.8 & [−8.7, −2.8] \\
\midrule
Passes in reach & 7,333 & & 7,009 & \\
\bottomrule
\end{tabular}
\end{table}

It's a modest gap. A team holds in reach about 17 times a match on camera and gets played through on about 6 of those. If the whole gap came from the decision, always going would save less than one. Two hypotheses failed: going in the defending third didn't cut shots, and we couldn't show a smaller gap out of reach.

### Testing the Result

**Other choices.** The gap survives most other ways of measuring it (Figure 2). The clearest exception is the first three seconds, where there's no gap overall.

**The same player.** Center backs may hold where midfielders go, and some defenders are better. Adding her position changes almost nothing. Comparing each defender and each receiver only with themselves gives −3.0 [−4.9, −1.1] for both leagues together.

**A stricter version.** Some holds were defenders backing off, and those who went were often already drifting that way, by 1.1 standard deviations. The stricter version drops those holds and the cases too close to count as going, and controls for how everyone was moving. We had written that we'd cut the claim back if either interval touched zero. The NWSL's does, so the claim we stand behind is the WSL's. The leagues may not differ, though (1.8 points [−1.8, +5.4]). Among defenders nearly standing still, the gap for both together includes zero too (−1.8 [−4.3, +0.6]).

**The checks.** Neither came back at zero. Defenders who went were more often facing an attack that had just gained ground. That passes our rule, because it points the other way, and controlling for it changes little where we could measure it (−4.1 to −3.9).

The far defenders are the bigger problem. In the WSL their gap is −11.7, larger than the main result. Her position doesn't explain it (−10.3), so that failure is unexplained.

The timing, also exploratory, is mixed. Before a far defender could have arrived at 5 m/s, there's no sign of a gap (+1.3 [−1.8, +4.4]), but the attack gets through that early on only 6% of holds, so a bias of nearly 2 points could be hiding. At 3 m/s, closer to real speeds, the leagues point opposite ways, with the WSL at −6.0 [−13.0, +1.0]. By ten seconds after the touch, the gap is about the same whether she could nearly arrive (−8.5) or was too far away (−9.0). That could be her arriving in the end, or defenders going at moments that were already better, and we can't separate the two. We'd also said we would credit the individual defender only if the gap faded with distance, and we couldn't show that (−2.7 points [−8.2, +2.4]). So we call the result an association.

A hidden factor as strong as distance, the strongest thing we measured, would cut the combined gap from 3.4 to 2.5 points [11]. At twice that, the interval would include zero.

![Both leagues together, with 95% intervals. The shaded band is the main result. In the second group, only running speed and the 3-second window were planned. The last red check was added later.](go2_checks.pdf){width=92%}

### How Close Is Close Enough

Within reach, the closer she could get, the wider the gap (Figure 3). When she could get within 3 meters it is over 5 points in both leagues, and the stricter version barely moves it (−5.6 and −5.4). From 3 to 6 meters short, the group on its own shows no gap (+0.1 [−3.1, +3.3]).

![The adjusted gap by how close she could get, with a 95% band for both leagues together. Each league's own band is in the tool. Bars count passes. Exploratory.](go3_distance.pdf){width=98%}

This doesn't hang on one of our choices. We redid the 3-meter result 1,458 ways, changing the speeds, the cut-off, the controls, and what counts as played through (5 to 15 meters, in 4 to 6 seconds). With both leagues together the gap was below zero every time, and so was the whole interval in 1,449. In the NWSL alone the interval was below zero in 1,282. These all reuse the same matches, so they can't confirm it.

We noticed 3 meters in the results, and it's only a round number: when we resampled the matches, the best cut-off moved anywhere from −0.8 meters (arriving early) to 7.8. From 3 to 6 meters short, going came with *more* attacks getting past within three seconds (+6.3 points [+3.8, +8.9]). Boosted trees agree only in the NWSL, so it's just a lead.

### Where the Attack Gets Through

After the main result, we wrote down a guess that going would open the space she left. We didn't find it (Figure 4). Out of 100 holds, about 14 were played through on the defender's own side and 18 on the other. When she went, her side dropped by 4.6 points [3.1, 6.1] and the other barely moved (+1.4 [−0.2, +3.0]).

![Where the attack got through, for defenders starting at least 2 m to one side. "Her side" is the side she started on, not the exact spot she left. The left side combines both leagues. Exploratory.](go4_side.pdf){width=94%}

Controlling for runners she could see coming left the drop at 4.5 points. But when we split by her lane instead, far defenders show the same pattern, so this is where the attack got through, not proof that she's the reason.

## Practical Application

**On the grass.** Going has the most support when the defender can nearly get there (Table 2).

\begin{table}[H]
\centering\small
\caption{The farthest she can start and still get within 3 meters at 5 m/s.}
\begin{tabular}{@{}lcccc@{}}
\toprule
Pass takes & 0.5 s & 1.0 s & 1.5 s & 2.0 s \\
\midrule
Starting distance & 5.5 m & 8 m & 10.5 m & 13 m \\
\bottomrule
\end{tabular}
\end{table}

Five meters a second is a yardstick. Defenders in this group who went closed at about 2.7 m/s and were typically 4 meters away at the touch.

**In the film room.** The offline page `tool/go_or_hold.html` does the math and keeps a clip list (Figure 5).

1. Pause when the pass is hit. Find the nearest defender who isn't already closing in.
2. Could she have got within 3 meters? If she held, tag it. Expect around 11 a match for each team.
3. Let it run for five seconds. Did they get 10 meters past the receiver, and on which side?

![The tool with three made-up clips. The first is on screen.](go5_tool.png){width=98%}

Look for close holds that were played through, goes that were always going to be late, and one side giving way again and again. A hold isn't automatically a mistake, and most weren't played through.

**What it doesn't say.** The true effect could be smaller, or zero. We can't show that turning holds into presses would help, or that going prevents shots. It can't rank teams: between random halves of a team's matches, go rates barely agreed. Nor could we find a situation where holding was reliably better, out of five we tested.

## Limitations

- **Completed passes, on camera.** Balls won before the touch are missing, and so are the 26% of passes where we couldn't see both players.
- **Travel time isn't known at release.** Predicting it gives a similar gap (−4.6).
- **One season per league.** The 3-meter pattern needs new matches. That test is written (`next_test.md`), but too few are out.

## Conclusion

When a defender could nearly get there, going while the ball traveled came with being played through less often in both leagues, and we didn't find the hole it's supposed to leave behind her. How much of that is the decision itself, we can't say: the NWSL evidence is thin, and the far defenders suggest that some of it is players picking their moments. But a press that never happened isn't in any count of presses. Tracking data can find it. The video and the player have to explain it. So stop the tape when the pass is hit, and ask why she held.

## References {-}

\small

1. FIFA Training Centre. On the training ground with Roger Schmidt: Part 2. July 1, 2025.
2. Merckx, S., Robberechts, P., Euvrard, Y., & Davis, J. Measuring the effectiveness of pressing in soccer. MLSA Workshop, 2021.
3. Lee, M., Jo, G., Hong, M., Bauer, P., & Ko, S.-K. exPress: Contextual valuation of individual players within pressing situations in soccer. MIT Sloan Sports Analytics Conference, 2025.
4. Almona, D., & Rayce, N. Forced Turnover: Evaluating pressing effectiveness in soccer. Carnegie Mellon University, 2025.
5. Song, Y., Torricelli, M., & Klein, B. Structural pressure networks and the collective resolution of high-pressing sequences in football. arXiv:2611.39934, 2026.
6. Bekkers, J. Pressing Intensity: An intuitive measure for pressing in soccer. arXiv:2501.04712, 2025.
7. Narizuka, T., et al. Quantifying defensive pressure on the ball carrier in soccer based on minimum arrival time. arXiv:2606.09452, 2026.
8. Harrison, T. Pressing the ball reception can improve high press efficiency. Cambio de Juego, September 12, 2025.
9. Chernozhukov, V., et al. Double/debiased machine learning for treatment and structural parameters. *The Econometrics Journal*, 21(1), 2018.
10. Lipsitch, M., Tchetgen Tchetgen, E., & Cohen, T. Negative controls: A tool for detecting confounding and bias in observational studies. *Epidemiology*, 21(3), 2010.
11. Cinelli, C., & Hazlett, C. Making sense of sensitivity: Extending omitted variable bias. *Journal of the Royal Statistical Society: Series B*, 82(1), 2020.
