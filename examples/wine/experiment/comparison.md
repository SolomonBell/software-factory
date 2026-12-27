# Which model is best?

Guess how much alcohol a wine has from 12 other lab measurements

The score is average error in percentage points of alcohol. Lower is better. **You pick the winner.** This page only compares.

|  | Model | Settings | Score | On kept-aside data | Training | Size | answers per second | largest error |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | support vectors (`0479e2986c`) | C 1, gamma 0.03, model vectors | 0.4156 (0.3528 to 0.4897) | 0.4488 (0.4319 to 0.4706) | 1.0 s | 13 KB | 4.767e+04 | 1.209 |
| 2 | nearest neighbors (`9120082d58`) | model neighbors, neighbors 7 | 0.4162 (0.3237 to 0.5228) | 0.4548 (0.4334 to 0.4655) | 1.1 s | 26 KB | 2.363e+04 | 1.331 |
| 3 | nearest neighbors (`df90c81ef8`) | model neighbors, neighbors 14 | 0.4163 (0.3001 to 0.5082) | 0.4584 (0.4442 to 0.4723) | 1.1 s | 26 KB | 2.512e+04 | 1.327 |
| 4 | nearest neighbors (`af24ec71df`) | model neighbors, neighbors 10 | 0.418 (0.3125 to 0.5047) | not tested | 1.2 s | 26 KB | 2.177e+04 | 1.248 |
| 5 | support vectors (`2075617525`) | C 1, gamma 0.1, model vectors | 0.4192 (0.3698 to 0.4883) | not tested | 1.0 s | 13 KB | 4.791e+04 | 1.2 |
| 6 | support vectors (`214e832ffb`) | C 0.3, gamma 0.1, model vectors | 0.4197 (0.3605 to 0.4953) | not tested | 1.1 s | 13 KB | 4.745e+04 | 1.228 |
| 7 | random forest (`742fb1b517`) | model forest, trees 200 | 0.421 (0.3827 to 0.5055) | not tested | 1.2 s | 2 MB | 2855 | 1.297 |
| 8 | random forest (`a6a4716e79`) | model forest, trees 500 | 0.4236 (0.3802 to 0.5155) | not tested | 1.5 s | 5 MB | 1217 | 1.288 |
| 9 | support vectors (`485a95eaff`) | C 3, gamma 0.03, model vectors | 0.4256 (0.3485 to 0.5034) | not tested | 1.0 s | 13 KB | 4.905e+04 | 1.248 |
| 10 | nearest neighbors (`c0b0304364`) | model neighbors, neighbors 20 | 0.4262 (0.318 to 0.5219) | not tested | 1.1 s | 26 KB | 2.412e+04 | 1.351 |

17 more did worse and aren't shown.

The numbers under "answers per second" and "largest error" are averages over the repeats in training. A single repeat can be higher or lower.

**Too close to call:** the scores of `9120082d58`, `df90c81ef8`, `af24ec71df`, `2075617525`, `214e832ffb`, `742fb1b517`, `a6a4716e79`, `485a95eaff`, `c0b0304364`, `8ca238cc34` and 15 more overlap with those of the first model. The order between them can be luck.

**Repeat by repeat:** each line compares the training scores of two models that had the same seed.

- `0479e2986c` was better than `9120082d58` in 3 of 5 repeats
- `0479e2986c` was better than `df90c81ef8` in 4 of 5 repeats
- `0479e2986c` was better than `af24ec71df` in 4 of 5 repeats
- `0479e2986c` was better than `2075617525` in 3 of 5 repeats
- `0479e2986c` was better than `214e832ffb` in 4 of 5 repeats
- `0479e2986c` was better than `742fb1b517` in 4 of 5 repeats
- `0479e2986c` was better than `a6a4716e79` in 4 of 5 repeats
- `0479e2986c` was better than `485a95eaff` in 3 of 5 repeats
- `0479e2986c` was better than `c0b0304364` in 4 of 5 repeats
- `0479e2986c` was better than `8ca238cc34` in 4 of 5 repeats

This only means something if the project uses the seed in the same way for every choice, such as to pick the part of the data that gives the score. This page can't check that. `0479e2986c` is in first place because of these same scores, so it is likely to win more often. Even a win in every repeat can be luck.

The score on kept-aside data is the one to trust. It comes from data that was used for nothing else. If it is much worse than the first score, the model partly learned its examples by heart. All repeats of the final test used the same kept-aside data. So the range of these scores doesn't show how much luck there is in which data was kept aside.

## Where the best ones make mistakes

Each mistake is shown once for each model, with the number of repeats that named it. A count at the end, such as "(3 times)", doesn't make it another mistake. A repeat names at most ten mistakes, so the other repeats may have made it too.

- `0479e2986c`: weak wine guessed too high, in 5 of 5 repeats (6 to 9 times each)
- `0479e2986c`: strong wine guessed too low, in 5 of 5 repeats (3 to 4 times each)
- `0479e2986c`: medium wine guessed too low, in 5 of 5 repeats (1 to 2 times each)
- `0479e2986c`: medium wine guessed too high, in 4 of 5 repeats (1 time each)
- `9120082d58`: weak wine guessed too high, in 5 of 5 repeats (8 to 10 times each)
- `9120082d58`: medium wine guessed too high, in 5 of 5 repeats (2 to 4 times each)
- `9120082d58`: strong wine guessed too low, in 5 of 5 repeats (1 to 3 times each)
- `9120082d58`: medium wine guessed too low, in 5 of 5 repeats (1 time each)
- `df90c81ef8`: weak wine guessed too high, in 5 of 5 repeats (9 to 10 times each)
- `df90c81ef8`: strong wine guessed too low, in 5 of 5 repeats (3 to 5 times each)
- `df90c81ef8`: medium wine guessed too high, in 5 of 5 repeats (1 to 3 times each)
- `df90c81ef8`: medium wine guessed too low, in 3 of 5 repeats (1 time each)

## What was done

- 27 of 27 choices of settings on the list have a score, with 5 trainings each.
- All trainings together took 2.4 minutes of at most 30 minutes.

## What was never tried

- alpha: anything from 0.01 to 1000 except 0.1, 1, 10, 30, 100
- neighbors: anything from 1 to 50 except 3, 5, 7, 10, 14, 20
- C: anything from 0.01 to 100 except 0.3, 1, 3
- gamma: anything from 0.001 to 1 except 0.01, 0.03, 0.1, 0.3
- trees: anything from 10 to 1000 except 50, 200, 500
- Not every mix of the settings above, and nothing outside the plan.
