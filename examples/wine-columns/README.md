# Example: do new columns or better settings help a wine model?

**No, nothing helped more than luck.** The best try, new columns and better settings together, made
the average error only 0.008 smaller, from 0.434 to 0.427 (all numbers are rounded). The real gain can
be anywhere between -0.028 and +0.044, and below 0 means worse. So the model stays as it is.

It was built with the help of two of the factory's [specialists](../../docs/specialists.md#the-list):
the feature maker and the model tuner.

## What a column and a setting are here

The model guesses how much alcohol a wine has, in percent, from 12 lab measurements. It learns from
wines with known alcohol. It is called support vectors, and it can learn curves.

- **A column** is one thing that is known about each wine, such as its color. You can work out new
  columns from the old ones.
- **A setting** is a knob of the model that a person turns before it learns. Here there are three:
  - **C** says how hard the model tries to fit every wine.
  - **gamma** says how close two wines must be to count as similar.
  - **epsilon** says how small an error it ignores.

## What came out

Each model was trained and scored 50 times, each time with another mix of the same wines. The error is in
percentage points of alcohol, so **lower is better**. The lead says how much smaller the error is than
that of the model as it is.

| Model | Average error | Lowest | Highest | Lead | Range of the lead |
| --- | --- | --- | --- | --- | --- |
| Simplest guess: always the average | 0.686 | 0.496 | 0.890 | | |
| Straight line: the simple model | 0.455 | 0.322 | 0.545 | -0.020 | -0.072 to +0.032 |
| **As it is** | 0.434 | 0.321 | 0.585 | | |
| New columns | 0.429 | 0.307 | 0.551 | +0.006 | -0.021 to +0.033 |
| Better settings | 0.433 | 0.306 | 0.554 | +0.002 | -0.031 to +0.034 |
| Both | 0.427 | 0.300 | 0.584 | +0.008 | -0.028 to +0.044 |

- **A case helps more than luck only if its whole range is above 0.** This rule was fixed before the
  first result. No range is above 0.
- **The straight line and the model as it is are too close to call** too.
- **The two groups of new columns alone,** only shown and not judged: 0.430 with just the logarithms,
  and 0.428 with just the ratios.
- **The chosen settings changed a lot.** The most common choice was C 1, gamma 0.3 and epsilon 0.1. It
  won 26 of 50 times with the old columns and 22 of 50 with the new ones. This shows that many
  choices are about equally good.

## The six new columns

Each one uses only the measurements of the same wine, never its alcohol or who grew it.

| Column | How it is worked out | Why it could help |
| --- | --- | --- |
| `log_proline` | logarithm of `proline` | A few wines have very much proline, and doubling it may matter more than adding a fixed amount |
| `log_color_intensity` | logarithm of `color_intensity` | A few wines are very dark, and one step among pale wines may mean more than the same step among dark ones |
| `log_malic_acid` | logarithm of `malic_acid` | Most wines have little of this acid and a few have a lot, so the few would count too much |
| `flavanoids_per_phenol` | `flavanoids` / `total_phenols` | It says which kind of phenols a wine has, and not only how many |
| `color_per_phenol` | `color_intensity` / `total_phenols` | It separates wines that are dark for their phenols from wines that just have a lot of everything |
| `alcalinity_per_ash` | `alcalinity_of_ash` / `ash` | It says how alkaline the ash is for its amount |

A logarithm makes large numbers count less: from 1 to 10 is as far as from 10 to 100. Phenols and
flavanoids are natural substances in the grapes. A measurement of 0 or less stops the program.

## How it was made fair

- **38 of the 178 wines were kept aside** for one final test. Everything above uses the other 140.
- **50 splits:** the 140 wines were shuffled ten times and cut into five parts. Each part was once the
  one that gives the score. All models got the same splits.
- **32 choices of settings in each search.** The search was done again in each split, only with the
  wines that the model learns from. So no choice saw the wines that score it.
- **All six columns were fixed before and stay in,** so there was nothing to choose.
- **The splits share wines,** so the range is made wider for that (the correction of Nadeau and Bengio,
  2003). Four comparisons give luck four chances, so the rule is stricter for that too.
- The search doesn't use `factory experiment`, because that can't search again inside each split.

## The final test

Nothing had helped more than luck, so the model as it is had the final test. It learned from all 140
wines and guessed the 38, once. The two simple ones were tested in the same run, only to compare. The
other three cases were never tested on these wines.

| Model | Average error on the 38 wines |
| --- | --- |
| As it is | 0.446 |
| Straight line | 0.485 |
| Simplest guess | 0.712 |

This is close to the average of the 50 splits. But 38 wines are few, so luck plays a big part here.

## What to be careful about

- **"Not more than luck" doesn't mean "no gain".** A small one can't be seen with 140 wines.
- **These 38 wines were tested before.** [The first wine example](../wine/README.md) scored three
  choices on them: support vectors (0.4488) and two of nearest neighbors (0.4548 and 0.4584). That was
  known when this one was planned, but nothing here was chosen with it.
- **All scores may be a little too good.** Support vectors were taken because they were among the best
  on the same 140 wines there. This hardly touches the comparison of the four cases.
- **A trial on the 140 wines while planning** had shown about what comes out. The columns, settings and
  the rule were written before it and stayed.
- **The list of settings may be too short.** In 17 of 100 searches, the chosen C or gamma was the
  smallest or largest of the list. It wasn't made longer, because it was fixed before the first look.
- All wines are from one region in Italy. No Mac, no Windows and no graphics card was tried.

## The data

The 178 wines are part of the scikit-learn package. **Source:** Aeberhard, S. & Forina, M. (1992).
[Wine](https://archive.ics.uci.edu/dataset/109/wine) [Dataset]. UCI Machine Learning Repository.
<https://doi.org/10.24432/C5PC7J>. **License:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
**Changed here:** alcohol is the number to guess, the grower is left out, the wines are shuffled and
split, and six columns are added. [The first wine example](../wine/README.md#the-data) says more.

## Do it yourself

Use the main folder of this repo for all commands. On a Mac or Linux, make a separate place for the
packages, and install what the example needs (about 220 MB, free):

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r examples/wine-columns/requirements.txt
```

On Windows, the first two lines are `py -m venv .venv` and `.venv\Scripts\activate`.

To compare everything, without the 38 wines:

```sh
python examples/wine-columns/train.py
```

To do that and the final test, first delete `examples/wine-columns/result.json` in your copy.
Otherwise the program refuses, because the final test is meant to be done once:

```sh
python examples/wine-columns/train.py --final
```

Four runs took 30 to 44 seconds, with or without the final test (Linux, Python 3.13, one core of a
2.1 GHz Intel Xeon). The comparison gave the same numbers each time. Another kind of computer may give
slightly different ones, which wasn't tried.

To see the saved result again, without any package:

```sh
python examples/wine-columns/rules.py
```

## The files

| File | What it does |
| --- | --- |
| `train.py` | Trains and compares the models, and does the final test with `--final` |
| `rules.py` | The new columns, the splits, the choice of settings, and what counts as more than luck |
| `result.json` | The saved result with every score and guess. `train.py` writes it |
| `requirements.txt` | The packages, with exact versions. The factory itself doesn't need them |
