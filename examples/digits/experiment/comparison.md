# Which model is best?

Read a handwritten digit from a small picture

The score is percent of digits read correctly. Higher is better. **You pick the winner.** This page only compares.

|  | Model | Settings | Score | On kept-aside data | Training | Size | answers per second |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | support vectors (`c6a854af03`) | C 10, gamma 0.0005, model vectors | 97.77 (97.21 to 98.61) | 95.67 (95.28 to 96.11) | 1.0 s | 351 KB | 2.949e+04 |
| 2 | support vectors (`053d5f7e3e`) | C 10, gamma 0.001, model vectors | 97.7 (96.86 to 98.61) | 95.89 (95.56 to 96.11) | 1.1 s | 398 KB | 3.011e+04 |
| 3 | support vectors (`0e0996b167`) | C 100, gamma 0.001, model vectors | 97.7 (96.86 to 98.61) | 95.89 (95.56 to 96.11) | 1.0 s | 398 KB | 2.942e+04 |
| 4 | support vectors (`171a6611ac`) | C 10, gamma 0.002, model vectors | 97.43 (96.18 to 98.61) | not tested | 1.1 s | 481 KB | 2.316e+04 |
| 5 | support vectors (`70b7ae29a6`) | C 10, gamma 0.0003, model vectors | 97.42 (96.53 to 98.26) | not tested | 1.1 s | 324 KB | 3.562e+04 |
| 6 | support vectors (`71dfacb55a`) | C 100, gamma 0.0003, model vectors | 97.42 (96.53 to 98.26) | not tested | 1.0 s | 324 KB | 3.467e+04 |
| 7 | support vectors (`b42a9416ba`) | C 1, gamma 0.001, model vectors | 97.36 (95.49 to 98.26) | not tested | 1.1 s | 403 KB | 2.677e+04 |
| 8 | nearest neighbors (`fe529be505`) | model neighbors, neighbors 1 | 97.29 (94.79 to 98.61) | not tested | 1.1 s | 599 KB | 4.247e+04 |
| 9 | nearest neighbors (`024b899d31`) | model neighbors, neighbors 3 | 96.94 (94.44 to 98.96) | not tested | 1.0 s | 599 KB | 4.222e+04 |
| 10 | support vectors (`7e94bafcea`) | C 10, gamma 0.0001, model vectors | 96.8 (95.83 to 98.26) | not tested | 1.0 s | 285 KB | 3.908e+04 |

13 more did worse and aren't shown.

**Too close to call:** the scores of `053d5f7e3e`, `0e0996b167`, `171a6611ac`, `70b7ae29a6`, `71dfacb55a`, `b42a9416ba`, `fe529be505`, `024b899d31`, `7e94bafcea`, `ff835f97c2` and 8 more overlap with those of the first model. The order between them can be luck.

**Probably the same model:** `053d5f7e3e` and `0e0996b167` got exactly the same score and mistakes in every repeat. They differ only in C, so it seems to make no difference here.

The score on kept-aside data is the one to trust. It comes from data that was used for nothing else. If it is much worse than the first score, the model partly learned its examples by heart.

## Where the best ones make mistakes

Each mistake is shown once for each model, with the number of repeats that named it. A count at the end, such as "(3 times)", doesn't make it another mistake. A repeat names at most ten mistakes, so the other repeats may have made it too.

- `c6a854af03`: 3 read as 8, in 4 of 5 repeats (3 to 4 times each)
- `c6a854af03`: 4 read as 9, in 4 of 5 repeats (3 times each)
- `c6a854af03`: 3 read as 5, in 4 of 5 repeats (2 to 3 times each)
- `c6a854af03`: 4 read as 8, in 1 of 5 repeats (3 times each)
- `c6a854af03`: 3 read as 7, in 1 of 5 repeats (2 times each)
- `c6a854af03`: 8 read as 1, in 1 of 5 repeats (3 times each)
- `053d5f7e3e`: 3 read as 8, in 5 of 5 repeats (2 to 4 times each)
- `053d5f7e3e`: 4 read as 9, in 4 of 5 repeats (3 times each)
- `053d5f7e3e`: 3 read as 5, in 4 of 5 repeats (2 to 3 times each)
- `053d5f7e3e`: 4 read as 8, in 1 of 5 repeats (3 times each)
- `053d5f7e3e`: 3 read as 7, in 1 of 5 repeats (2 times each)
- `0e0996b167`: 3 read as 8, in 5 of 5 repeats (2 to 4 times each)
- `0e0996b167`: 4 read as 9, in 4 of 5 repeats (3 times each)
- `0e0996b167`: 3 read as 5, in 4 of 5 repeats (2 to 3 times each)
- `0e0996b167`: 4 read as 8, in 1 of 5 repeats (3 times each)
- `0e0996b167`: 3 read as 7, in 1 of 5 repeats (2 times each)

## What was done

- 23 of 23 choices of settings on the list have a score, with 5 trainings each.
- All trainings together took 2.4 minutes of at most 30 minutes.

## What was never tried

- neighbors: anything from 1 to 15 except 1, 3, 5, 9
- C: anything from 0.1 to 100 except 1, 10, 100
- gamma: anything from 0.0001 to 0.01 except 0.0001, 0.0003, 0.0005, 0.001, 0.002, 0.003
- trees: anything from 10 to 1000 except 50, 200, 500
- neurons: anything from 8 to 512 except 32, 64, 128
- Not every mix of the settings above, and nothing outside the plan.
