# Machine learning experiments

The factory can search for the best model for a project: it tries many models and settings,
records every result and compares the best ones. **You pick the winner.**

These tools are new. One whole search was done with real public data:
[reading handwritten digits](../examples/digits/README.md), with small models that train in
seconds. They were never tried with a real project or on a graphics card.

## How it goes

1. **Plan.** Type `/run-experiments` in Claude Code and say what the model should predict.
   Claude writes down what may be tried and for how many hours. You approve that.
2. **Build.** The factory writes the project's training and test programs.
3. **Train.** One command does all trainings on the list. It runs on any computer with the
   project, such as a MacBook, and doesn't need Claude while it works.
4. **Look and repeat.** Claude adds new tries near the best ones, but only inside the plan.
5. **Compare.** The best three are tested on data that was kept aside. You get one page
   with their scores, speed, size and mistakes.

No search can try everything. So the page also says what was never tried.

## The files

Each experiment has a folder, such as `experiments/height`:

| File | What it is | Who changes it |
| --- | --- | --- |
| `plan.toml` | The goal, the time limit and everything that may be tried | Only with your OK |
| `tries.toml` | The list of what to try | Claude, inside the plan |
| `results.jsonl` | One line for each training, also failed ones | The program |
| `comparison.md` | The page that helps you decide | The program |
| `models/` | The trained models. They stay on the computer that made them, and only the best three are kept | The program |

A plan looks like this:

```toml
goal = "Guess a person's height from their shoe size"
score = "average error in cm"
better = "lower"              # or "higher"
hours = 5                     # for all trainings together
minutes_per_training = 20     # optional: a slower one counts as failed
repeats = 3                   # train each choice this many times, to see what is luck
train = "python train.py"
test = "python test.py"
data = ["data/train.csv"]
test_data = ["data/test.csv"] # kept aside for the end

[space]                       # everything that may be tried
model = ["line", "forest"]
trees = { from = 10, to = 500 }
```

And the list of tries. A list of values means that each one is tried:

```toml
[[try]]
name = "simple"
why = "The simplest model, to have something to beat"
settings = { model = "line" }

[[try]]
name = "forests"
why = "They can learn steps"
settings = { model = "forest", trees = [10, 50, 200] }
```

## The commands

```sh
factory experiment plan experiments/height      # check the plan and show what will be tried
factory experiment run experiments/height       # do every training that has no result yet
factory experiment compare experiments/height   # show the best models side by side
factory experiment final experiments/height     # test the best three on the kept-aside data
```

- **You can stop `run` at any time** with Ctrl-C. Start it again and it goes on. Only the
  training that was cut off starts over, and its time isn't counted.
- **A Mac must stay awake.** `caffeinate -i factory experiment run experiments/height` does that
  while its lid is open.
- **A failed training isn't repeated,** unless you add `--again`.
- **Closing the window** also stops the training. If the program crashes or is forced to quit,
  a training can go on working. Look for it in Activity Monitor before you start again.
- **After `final` has started, `run` refuses more training.** Otherwise the search could
  slowly fit the kept-aside data, and its score would no longer be fair. To search on, you
  need new data that is kept aside.
- **If a deleted model becomes one of the best three,** for example because you ask for more
  repeats, `run` trains it again.
- **When the data changes, everything is trained again,** because old scores can't be
  compared with new ones. The old results stay in the file, and their hours still count.

## What the project's programs must do

`train` and `test` can be any commands, in any language. They run in the project's main
folder and learn what to do from three variables:

| Variable | What it holds |
| --- | --- |
| `FACTORY_SETTINGS` | A JSON file with the `settings` of this try and a `seed` for everything random |
| `FACTORY_MODEL` | The folder where `train` saves the model and `test` finds it |
| `FACTORY_RESULT` | The JSON file to write the result to |

The result needs a `score`. It can also have `details` (numbers by name, such as answers per
second) and `mistakes` (up to ten short texts about where the model is wrong):

```json
{"score": 4.2, "details": {"answers per second": 900}, "mistakes": ["Worse for children"]}
```

## What is checked and what isn't

Checked by the program:

- Every try stays inside the plan.
- Training stops when the hours of the plan are used.
- Each result names the commit, the settings and the data that made it. Code that isn't
  committed is refused.
- Kept-aside data can't also be on the list of training data.
- Within one experiment folder, the final test is done once for the same kept-aside data,
  also if the training data changes.

Not checked by a program:

- If kept-aside data is used again in another experiment folder, or as a copy or a slightly
  changed version.
- If the training code reads the kept-aside data anyway. The reviewer is told to look for that.
- If the plan is the one that you approved. `/run-experiments` tells Claude to check.
- If the score itself is worked out correctly.
