# Example: reading handwritten digits

A complete search for a machine learning model with the
[experiment tools](../../docs/experiments.md), on real public data. The model gets a tiny
picture of 8 by 8 dots and says which digit from 0 to 9 it shows.

The 1,797 pictures are part of the scikit-learn package, so nothing is downloaded from a
data website. They come from a
[public collection](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits)
of digits that people wrote by hand.

## What came out

The search tried 23 choices of settings for five kinds of models. Each choice was trained
five times. Every time, another fifth of 1,437 pictures was held back to give the score.
This table shows the best choice of each kind:

| Kind of model | Digits read correctly, on average |
| --- | --- |
| Support vectors: draws borders between the digits | 97.8% |
| Nearest neighbors: looks up the most similar picture | 97.3% |
| Small neural network | 95.4% |
| Random forest: many simple decision trees that vote | 94.6% |
| Average image, the simplest one | 87.9% |

The best three choices then had the final test, on 360 pictures that were kept aside:

| Choice | First score | Score on kept-aside pictures |
| --- | --- | --- |
| `c6a854af03` | 97.77% | 95.67% |
| `053d5f7e3e` | 97.7% | 95.89% |
| `0e0996b167` | 97.7% | 95.89% |

- **They are too close to call.** All three are support vectors with slightly different
  settings. The last two are probably the same model: they got exactly the same scores and
  mistakes in every training and every final test. So they used up two of the three places.
  The scores of nearest neighbors also overlap with theirs, but that model wasn't in the
  final test.
- **The kept-aside score is about 2 points lower.** It is the one to trust.
- **What gets mixed up most:** 3 is read as 8 or 5, and 4 is read as 9.

[The comparison page](experiment/comparison.md) shows more, such as speed, size and what was
never tried. The tools don't pick a winner, and neither does this page. **That is up to you.**

**No graphics card was used.** It ran on a rented Linux computer with four processor cores
of an Intel Xeon, and each training used only one. All 115 trainings together took less than
3 minutes.

**The scores may look better than for a new person.** The pictures come from only
13 people, and the data doesn't say who wrote which. So the same person's digits can be among
the pictures for learning and among those for the test.

## Do it yourself

Use the main folder of this repo for all commands. On a Mac or Linux, make a separate place
for the packages, and install the factory and what the example needs:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
pip install -r examples/digits/requirements.txt
```

On Windows, the first two lines are `py -m venv .venv` and `.venv\Scripts\activate`.

Then delete `examples/digits/experiment/results.jsonl` in your copy. It says that the final
test was already done, so `run` would refuse to train. Now write the pictures to files, and
search:

```sh
python examples/digits/make_data.py
factory experiment plan examples/digits/experiment
factory experiment run examples/digits/experiment
factory experiment compare examples/digits/experiment
factory experiment final examples/digits/experiment
factory experiment compare examples/digits/experiment
```

**You should get the same scores.** A second run in another folder of the same computer gave
exactly the same score and the same mistakes in all 115 trainings and 15 final tests. Only
the times differ. Another kind of computer may give slightly different scores, which wasn't
tried.

## The files

| File | What it does |
| --- | --- |
| `make_data.py` | Writes the pictures to `data/train.csv` and `data/test.csv` |
| `train.py` | Trains one model and gives it a score |
| `test.py` | Tests a trained model on the kept-aside pictures |
| `requirements.txt` | The packages, with exact versions. The factory itself doesn't need them |
| `experiment/` | The plan, the list of tries, all results and the comparison page |
