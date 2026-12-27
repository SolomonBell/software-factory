# Machine learning experiments

The factory can search for the best model for a project: it tries many models and settings,
records every result and compares the best ones. **You pick the winner.**

These tools are new. Two whole searches were done with real public data, both with small models
that train in seconds:

- [Reading handwritten digits](../examples/digits/README.md), where a higher score is better.
- [Guessing the alcohol of a wine](../examples/wine/README.md). This one predicts a number, so the
  score is an error and lower is better. Its page also lists what was awkward in these tools.

They were never tried with a real project or on a graphics card.

## How it goes

1. **Plan.** Type `/run-experiments` in Claude Code and say what the model should predict.
   Claude writes down what may be tried and for how many hours. You approve that.
2. **Build.** The factory writes the project's training and test programs.
3. **Train.** One command does all trainings on the list. It runs on any computer with the
   project, such as a MacBook, and doesn't need Claude while it works.
4. **Look and repeat.** Claude adds new tries near the best ones, but only inside the plan.
5. **Compare.** The best three are tested on data that was kept aside, and also the simple guess
   if one is marked. You get one page with their scores, speed, size and mistakes. It also says
   how much better the best model is than the simple guess.

No search can try everything. So the page also says what was never tried.

## The files

Each experiment has a folder, such as `experiments/height`:

| File | What it is | Who changes it |
| --- | --- | --- |
| `plan.toml` | The goal, the time limit and everything that may be tried | Only with your OK |
| `tries.toml` | The list of what to try | Claude, inside the plan |
| `results.jsonl` | One line for each training, also failed ones | The program |
| `comparison.md` | The page that helps you decide | The program |
| `models/` | The trained models. They stay on the computer that made them, and only the best three and the simple guess are kept | The program |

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
simple = true                 # optional: the simple guess, see below

[[try]]
name = "forests"
why = "They can learn steps"
settings = { model = "forest", trees = [10, 50, 200] }
```

**The simple guess** is a very simple model that the others have to beat, such as one that always
says the average. If a big model is hardly better than that, it isn't worth much. Mark it with
`simple = true`, and then:

- the page always shows it with its real place, also if it isn't among the best ten
- `final` tests it too, in addition to the best three. If it is one of the best three, nothing is
  tested twice
- the page says in one sentence how much better or worse the first model is

Only one entry can have the mark, and it must stand for one choice of settings, so without a list
of several values. All its trainings must have worked before `final` starts.

**Set the mark before `final`.** Once the final test has started, no other model can join it. If
you mark a choice after that, nothing is tested again. The page then compares only the first
scores, and says why. Without a mark, none of this happens.

The mark is newer than the two examples, so neither has it. It was only tried in tests, not in a
real search yet.

## The commands

```sh
factory experiment plan experiments/height      # check the plan, show what will be tried and guess the time
factory experiment run experiments/height       # do every training that has no result yet
factory experiment compare experiments/height   # show the best models side by side
factory experiment final experiments/height     # test the best three and the simple guess on the kept-aside data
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
- **If a deleted model is needed again,** `run` trains it again. This happens if it becomes one of
  the best three, for example because you ask for more repeats, or if you mark it as the simple
  guess later.
- **When the data changes, everything is trained again,** because old scores can't be
  compared with new ones. The old results stay in the file, and their hours still count.

## How long will it take?

`factory experiment plan` ends with a rough guess, once some trainings are done. This is what it
says for the [digits example](../examples/digits/README.md) with the first 25 of its 115
trainings:

```text
Rough guess: the 90 trainings that are left take about 1.6 minutes.
  Based on 25 finished trainings on the same data: 1 second on average, the shortest 0.9 seconds, the longest 1.3 seconds.
  Other settings can take much longer.
  It fits: 29.6 minutes of the plan's 30 minutes are left.
```

It takes the average time of the finished trainings, times the number of trainings that are left.
If that doesn't fit in the hours of the plan, it says about how many trainings would fit.
When the hours are used up, `plan` still shows the guess. It helps you decide how many more hours
to allow.

**It is only a guess.** The other 90 trainings of the example really took 2 minutes, not 1.6. The
forests and networks came later, and the longest training took 2.7 seconds, not 1.3. With bigger
models, the difference can be far bigger. The guess gets better once each kind of model has been
trained.

**To get a first guess,** start `run`, stop it with Ctrl-C after a few trainings and use `plan`.
The finished trainings stay, and their time counts for the hours of the plan. If the hours are
used up before a training on this data is finished, the plan needs more hours first.

- **Used for the guess:** every finished training on the same data, also of settings that you took
  off the list since then.
- **Not used:** trainings that failed, were stopped by the time limit or used older data. The hours
  they took still count. A training that you cut off with Ctrl-C isn't counted at all.
- **Not included in the guess:** the final test, repeating failed trainings with `--again`, and
  training a deleted model again.
- **Another computer** can be faster or slower than the one that made the results.
- **The data must be on this computer.** `plan` reads all of it, to see if it is still the same.
  That can take a while for a lot of data. Before the first training, it doesn't need the data.

The guess changes nothing: `run` does the same trainings in the same order, and stops when the
hours of the plan are used.

## How to read the page

- **"Compared with the simple guess":** how much better or worse the first model of the table is
  than the choice with `simple = true`. If both had the final test, this uses the scores on
  kept-aside data. Otherwise it uses the first scores, which look better than they are. A small
  difference can be luck. After the final test, the first model can even be worse.
- **Mistakes:** the page shows each mistake once for each model, and in how many repeats it was
  found. "3 read as 8, in 5 of 5 repeats (2 to 4 times each)" means that every repeat named it,
  and how often it happened in one repeat. A repeat names at most ten mistakes, so the others may
  have made it too. After the final test, these are the mistakes on the kept-aside data.
- **"Probably the same model":** these choices got exactly the same score and mistakes in every
  repeat. So the setting that differs seems to make no difference. If the project saves no
  mistakes, only the scores were compared, which is a weaker sign. If their final tests differ,
  the page says that they are not the same model.
- **"Too close to call":** the scores of these choices overlap with those of the first model, so
  the order between them can be luck. Below that, the page compares up to ten of them with the first
  model, repeat by repeat. In the wine example, it says "`0479e2986c` was better than `9120082d58`
  in 3 of 5 repeats". It compares only trainings with the same seed, and counts equal scores
  apart. It always uses the scores from training, also after the final test.
- **What that count can't show:** it only means something if the project uses the seed in the same
  way for every choice, and the page can't check that. The first model also has a head start: it
  is in first place because of these same scores. Even a win in every repeat can be luck. The count
  changes no order and doesn't choose what gets the final test.
- **The columns after "Size":** these are the details that the project saved. With several repeats,
  each number is their average in training. So "largest error" isn't the largest error of all
  repeats, and a single repeat can be higher.
- **The range on kept-aside data:** all repeats are tested on the same kept-aside data. So the range
  shows how much the trained models differ. It doesn't show how much luck there is in which data was
  kept aside. The page says so if there are several repeats.

If choices that are probably the same model are among the best three, they use up more than one of the three places in the
final test. The page warns about that before `final`, while you can still change it: add tries
with clearly other settings to `tries.toml`, and `run` again. Only tries that score better push
the others down, and the page says how many of them are needed. The factory doesn't leave out a
choice by itself.

## What the project's programs must do

`train` and `test` can be any commands, in any language. They run in the project's main
folder and learn what to do from three variables:

| Variable | What it holds |
| --- | --- |
| `FACTORY_SETTINGS` | A JSON file with the `settings` of this try and a `seed` for everything random |
| `FACTORY_MODEL` | The folder where `train` saves the model and `test` finds it |
| `FACTORY_RESULT` | The JSON file to write the result to |

**Use the seed in the same way for every choice.** For example, seed 0 always holds back the same
part of the data for the score, whatever the settings are. Otherwise the page's count of who was
better in how many repeats means nothing.

The result needs a `score`. It can also have `details` (numbers by name, such as answers per
second) and `mistakes` (up to ten short texts about where the model is wrong):

```json
{"score": 4.2, "details": {"answers per second": 900}, "mistakes": ["Worse for children"]}
```

If you count how often a mistake happened, write that at the end as "(3 times)", such as
"3 read as 8 (3 times)". Then the page knows that it is the same mistake in each repeat, also if
the count differs.

If the model predicts a number, decide yourself what counts as a mistake. The
[wine example](../examples/wine/README.md) counts guesses that are off by more than 0.5, such as
"strong wine guessed too low (3 times)".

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
