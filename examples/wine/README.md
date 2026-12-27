# Example: guessing how strong a wine is

A complete search for a machine learning model that predicts a **number**, with the
[experiment tools](../../docs/experiments.md) and real public data. The model gets 12 lab
measurements of a wine, such as its color and acid, and guesses its alcohol in percent.

The [first example](../digits/README.md) sorts pictures into ten kinds, where a higher score is
better. Here the score says how far off the guesses are, so **lower is better**.

## The data

The 178 wines are part of the scikit-learn package, so nothing is downloaded from a data website.

- **Source:** Aeberhard, S. & Forina, M. (1992). [Wine](https://archive.ics.uci.edu/dataset/109/wine)
  [Dataset]. UCI Machine Learning Repository. <https://doi.org/10.24432/C5PC7J>
- **License:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). You may share and change
  the data if you name the source.
- **Changed here:** the alcohol is the number to predict. The data also says which of three growers
  made each wine. That is left out, so the model can't use it. The wines are shuffled and split
  into two files.

## What came out

The search tried 27 choices of settings: four kinds of models, and a very simple guess. Each
choice was trained five times. Every time, another fifth of 140 wines was held back to give the
score. This table shows the best choice of each kind:

| Kind of model | Average error, lower is better |
| --- | --- |
| Support vectors: can learn curves | 0.416 |
| Nearest neighbors: takes the average of the most similar wines | 0.416 |
| Random forest: the average of many simple decision trees | 0.421 |
| Straight line: adds up the measurements, each with its own weight | 0.443 |
| **The simple guess:** always says the average alcohol | 0.681 |

The error is in percentage points of alcohol. An error of 0.4 means that a guess is off by 0.4 on
average, such as 12.6 instead of 13.0.

The best three choices then had the final test, on 38 wines that were kept aside:

| Choice | First score | Score on kept-aside wines |
| --- | --- | --- |
| `0479e2986c`, support vectors | 0.4156 | 0.4488 |
| `9120082d58`, 7 nearest neighbors | 0.4162 | 0.4548 |
| `df90c81ef8`, 14 nearest neighbors | 0.4163 | 0.4584 |

- **The models are useful.** The worst of the five scores of the best choice (0.490) is still
  better than the best one of the simple guess (0.606).
- **But they are too close to call.** The differences between the four kinds of models are smaller
  than the differences between the five scores of one model. So there is no winner.
- **The kept-aside score is a little worse,** by about 0.04. It is the one to trust.
- **What goes wrong most:** weak wines are guessed too strong, and strong wines too weak. A guess
  that is off by more than 0.5 counts as a mistake here.

[The comparison page](experiment/comparison.md) shows more, such as speed, size and what was
never tried. The tools don't pick a winner, and neither does this page. **That is up to you.**

**No graphics card was used.** It ran on a rented Linux computer with four processor cores
of an Intel Xeon, and each training used only one. All 135 trainings together took less than
3 minutes.

**Don't expect much from it.** There are only 178 wines, all from one region in Italy. Nobody knows
how well it works for other wines. With just 38 wines in the final test, luck plays a big part.

## Do it yourself

Use the main folder of this repo for all commands. On a Mac or Linux, make a separate place
for the packages, and install the factory and what the example needs:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
pip install -r examples/wine/requirements.txt
```

On Windows, the first two lines are `py -m venv .venv` and `.venv\Scripts\activate`.

Then delete `examples/wine/experiment/results.jsonl` in your copy. It says that the final
test was already done, so `run` would refuse to train. Now write the wines to files, and
search:

```sh
python examples/wine/make_data.py
factory experiment plan examples/wine/experiment
factory experiment run examples/wine/experiment
factory experiment compare examples/wine/experiment
factory experiment final examples/wine/experiment
factory experiment compare examples/wine/experiment
```

**How close should a repeat come?** You should get the same scores in training. A second run in
another folder of the same computer gave exactly the same score and the same mistakes in all 135
trainings. Only the times differ. Two things weren't tried:

- **The final test wasn't repeated,** on purpose, so that the kept-aside wines were used only once.
- **Another kind of computer** may give slightly different scores.

## What was awkward in the tools

These are weak spots of the factory's experiment tools that came up here. Two of them are
fixed now, two are fixed only for new searches, one is partly fixed and one is still open.

- **Fixed for new searches: the simple guess isn't on the comparison page.** Its table shows the
  best ten choices, and the simple guess came last of 27. The tools can now
  [mark a simple guess](../../docs/experiments.md#the-files), and then the page always shows it and
  says how much better the first model is. But this search was finished without a mark, so its page
  still doesn't show that.
- **Fixed for new searches: the simple guess has no final test.** Only the best three got one. A
  marked simple guess is now tested too. But this final test was done without a mark and isn't
  repeated. So nothing shows how far off the simple guess is on the kept-aside wines, and 0.45 has
  nothing to be compared with.
- **Fixed: "too close to call" was the only check.** It only looks if the ranges of scores overlap,
  which is true for 25 of the other 26 choices. But all choices were scored on the same five parts
  of the wines. Now the page also says in how many of the five repeats the first choice was better,
  for ten of these 25. That is only a hint and doesn't make one of them the winner.
- **Fixed: the range of the final scores looked too certain.** All five trainings of a choice are tested on
  the same 38 wines. So a range such as 0.432 to 0.471 doesn't show how much luck there is in which
  wines were kept aside. Now the page says that.
- **Partly fixed: "largest error" on the page is an average.** The page shows the average of the five
  trainings for every detail, and now it says so. For the first choice it shows 1.209, but the
  largest error was 1.5165. It still doesn't show that largest value. After the final test, it still
  shows only the details from training.
- **Still open: the mistakes are made for things that can be counted.** "3 read as 8" is a clear mistake, but a
  number is always a bit off. So this example had to make up groups (weak, medium and strong wine)
  and a limit of 0.5.

## The files

| File | What it does |
| --- | --- |
| `make_data.py` | Writes the wines to `data/train.csv` and `data/test.csv` |
| `train.py` | Trains one model and gives it a score |
| `test.py` | Tests a trained model on the kept-aside wines |
| `requirements.txt` | The packages, with exact versions. The factory itself doesn't need them |
| `experiment/` | The plan, the list of tries, all results and the comparison page |
