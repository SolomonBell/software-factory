# Example: a messy table of penguins, a chart of it and a model

Three programs work with real public data. The first one turns a raw table into a clean one. The
second draws a chart from the clean table. The third trains a small model that
[guesses the sex of a penguin](#can-a-model-tell-the-sex) from its measurements, and checks how
good the guesses are.

**Only want the results?** [This one-page report](report.md) sums them up.

It was built with the help of five of the factory's [specialists](../../docs/specialists.md#the-list):
the data cleaner, the chart maker, the table model builder, the model checker and, for the report,
the report writer.

## What sets the species apart

<img src="bills.svg" width="520" alt="A dot chart of the bills of 342 penguins, with the length from left to right and the depth from bottom to top. Most Adelie penguins are on the left, with short bills. Most Gentoos are at the bottom right, with long and thin bills. Most Chinstraps are at the top right, with long and thick bills. The groups overlap a little.">

Each mark is one penguin. The depth of a bill is its height from top to bottom, so a thick bill
is a deep one. "Long" and "thick" mean more than the middle one of all these penguins, which is
44.45 mm for the length and 17.3 mm for the depth. The middle one is the value that you find
halfway when you sort them all by size.

| Species | Penguins | Middle length | Middle depth | Fit the title |
| --- | --- | --- | --- | --- |
| Adelie | 151 | 38.8 mm | 18.4 mm | 148 |
| Chinstrap | 68 | 49.55 mm | 18.45 mm | 51 |
| Gentoo | 123 | 47.3 mm | 15.0 mm | 105 |

**How the two measurements were chosen.** The table has four sizes of each penguin, so there are
six pairs. For each pair, the program looks for the penguin that is most similar to each one. If
that is a penguin of another species, the pair mixes them up. Fewer mix-ups are better. Before
that, each size is divided by how much it varies, so that grams don't count more than millimeters.

| Pair | Mixed up, of 342 |
| --- | --- |
| bill length and bill depth | 19 |
| bill length and flipper length | 20 |
| bill length and body mass | 30 |
| flipper length and body mass | 96 |
| bill depth and body mass | 101 |
| bill depth and flipper length | 107 |

The first two are too close to call. Bill length with flipper length would do about as well. What
helps most is the bill length, which is in all three of the best pairs.

**What the chart doesn't show:**

- The species overlap a little, so the bill alone doesn't always tell the species.
- Two penguins without any measurement are left out.
- Four times, two penguins lie on exactly the same spot and look like one darker mark.
- These are the penguins that were measured in this study, and not all penguins.

## The data

The table has 344 rows and 17 columns. Researchers measured penguins of three species near
Palmer Station in Antarctica, in the years 2007 to 2009. It comes inside the Python package
`palmerpenguins`, so nothing is downloaded from a data website.

- **Source:** Horst AM, Hill AP, Gorman KB (2020).
  [palmerpenguins: Palmer Archipelago (Antarctica) penguin data](https://allisonhorst.github.io/palmerpenguins/).
  <https://doi.org/10.5281/zenodo.3960218>
- **First used in:** Gorman KB, Williams TD, Fraser WR (2014). Ecological Sexual Dimorphism and
  Environmental Variability within a Community of Antarctic Penguins (Genus Pygoscelis). PLoS ONE
  9(3): e90081. <https://doi.org/10.1371/journal.pone.0090081>
- **License of the data:** [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Everybody may
  use and change it without asking. The [project of the data](https://github.com/allisonhorst/palmerpenguins#license)
  and the description of the Python package both say so.
- **License of the Python package:** its code has another license, MIT.

## What was wrong

| In the raw table | How many | What the program does |
| --- | --- | --- |
| Long column names with spaces and brackets, such as `Culmen Length (mm)` | 17 columns | Short names, such as `bill_length_mm`. "Culmen" is the upper edge of the bill |
| Gaps written as the text `NA` | 336 values | Leaves the value empty. That is the only sign for a gap |
| Long species names, with `Penguin` in one and `penguin` in the others | 344 values | `Adelie`, `Gentoo` or `Chinstrap` |
| Sex in capital letters | 333 values | `male` or `female` |

The gaps are in these columns:

| Column | Gaps |
| --- | --- |
| `bill_length_mm` | 2 |
| `bill_depth_mm` | 2 |
| `flipper_length_mm` | 2 |
| `body_mass_g` | 2 |
| `sex` | 11 |
| `delta_15_n` | 14 |
| `delta_13_c` | 13 |
| `comments` | 290 |

In `comments`, a gap only means that nobody wrote a remark. The two `delta` columns are
measurements from the blood, which say something about what a penguin eats.

**Some of the expected mess wasn't there.** All 344 dates already looked like `2007-11-11`.
There were no spaces around values and no equal rows. The program checks these things anyway,
and its report says 0.

## What came out

This is the program's report:

```text
Rows in                                     344
  removed: exact copy of an earlier row       0
Rows out                                    344
Changed by each rule
  columns renamed                            17
  values with spaces around them removed      0
  NA turned into an empty value             336
  species shortened                         344
  sex written in small letters              333
  dates changed                               0
```

The raw file was the same before and after. Cleaning the clean table again gave exactly the same
file, with 0 for every rule.

**The program doesn't guess.** An unknown word, a date in another format, a text in place of a
number, or a size of 0 or less stops it. It then names the row and writes nothing. For example,
`03/04/2008` can be a day in March or in April. It can't notice every mistake: a size that is far
too large would pass.

## What was left alone

- **No row was removed.** One row is one penguin in one year of the study.
- **Penguins that may be the same.** There are only 190 different IDs for the 344 rows, because
  the IDs were used again in other years. 60 pairs of rows have the same species and ID. In 28 of
  these pairs, the sex or the island differs. So an ID alone doesn't say which bird it is, and
  nothing was merged. Together, `study` and `id` are different in every row.
- **Two rows without any measurement:** `N2A2` in study `PAL0708` and `N38A2` in study `PAL0910`.
  Their remark says "Adult not sampled."
- **Two columns with only one value:** `region` and `stage`. A model can't learn from them.
- **Very small and very large penguins.** They weigh from 2700 to 6300 grams, which is possible.
- **The text of every number.** Five `delta` values have a long tail, such as
  `8.3945900000000009`. It probably comes from a computer's rounding.

The only thing that was left out is the Latin name, because each species has just one:

| Species | Latin name in the raw table | Rows |
| --- | --- | --- |
| `Adelie` | Pygoscelis adeliae | 152 |
| `Gentoo` | Pygoscelis papua | 124 |
| `Chinstrap` | Pygoscelis antarctica | 68 |

**A program that uses this table** has to decide what to do with the gaps, the two empty rows and
the columns with one value. The next part says what the model does.

## Can a model tell the sex?

Male and female penguins look alike, but males are often a little larger. The researchers found
out the sex with a blood test. The model tries it without blood. Imagine a person who has a grown
penguin in the hand, knows its species and has just measured it. One row is one penguin in one
year, and the answer is `male` or `female`.

**What the model gets:** `species`, `bill_length_mm`, `bill_depth_mm`, `flipper_length_mm` and
`body_mass_g`.

**What is left out:**

| Columns | Why |
| --- | --- |
| `id`, `sample` | They give part of the answer away. Of the 166 birds with an ID that ends in `A1`, 141 are female. Of the 167 with `A2`, 143 are male. Every `A1` has an odd sample number. A new penguin has no such number |
| `delta_15_n`, `delta_13_c` | They need blood, and with blood you can test the sex itself |
| `comments` | Some talk about the test of the sex |
| `study`, `region`, `stage`, `island`, `egg_date`, `clutch_complete` | They aren't measurements of the body |

**Rows without a sex.** The sex is unknown in 11 of the 344 rows: 6 Adelies and 5 Gentoos. Nobody
can check a guess for them, so they are left out, and 333 rows stay. The two rows without any
measurement are among the 11, so no gap had to be filled. If a gap comes up in another table, the
model fills it with the middle value of the rows that it learns from.

**Why whole nests stay together.** The same bird can be in the table in several years. If a model
learns from a bird and is then tested on it, the score looks too good. The ID can't prevent that,
because the birds 1 and 2 of a nest may have swapped numbers in another year. So all rows with the
same species and nest number are on the same side. If a bird moved to another nest number, nobody
can notice.

About a quarter of the rows was kept aside for one final test: 85 rows from 38 nests. The model
learns from the other 248 rows, from 102 nests.

### Which model

Three models were compared on the 248 rows. These were cut into five parts. Each model learned
from four parts and was checked on the fifth, until each part had its turn. That was repeated with
ten different cuts, which gives 50 scores for each model:

| Model | Average right | Lowest | Highest |
| --- | --- | --- | --- |
| Simplest guess: always the more common sex | 0.502 | 0.480 | 0.511 |
| Linear model: adds up the measurements, each with its own weight | 0.908 | 0.809 | 1.000 |
| Random forest: 300 decision trees that vote | 0.897 | 0.780 | 0.981 |

A score of 0.908 means that about 91 of 100 guesses were right.

**The two real models are too close to call.** The linear model was better in 24 of the 50 cuts,
the forest in 13, and 13 were equal. The rule was fixed before the final test: take the linear
model, because it is simpler, unless the forest is better in at least 40. So the linear model won.

### Where it is wrong

Each bird was guessed ten times, once for each way to cut the rows:

| Species | Real sex | Wrong in training | Birds |
| --- | --- | --- | --- |
| Adelie | female | 60 of 540 | 54 |
| Adelie | male | 66 of 540 | 54 |
| Chinstrap | female | 31 of 250 | 25 |
| Chinstrap | male | 19 of 250 | 25 |
| Gentoo | female | 28 of 440 | 44 |
| Gentoo | male | 23 of 460 | 46 |

- **Adelie:** it takes males for females about as often as females for males.
- **Chinstrap:** it more often takes a female for a male.
- **Gentoo:** the same, but the difference is small. It is wrong least often for this species.

These counts come from few birds. Only 30 were ever guessed wrong, and 19 of them all ten times.
So one bird can add ten mistakes, and the small differences may be luck.

**What the wrong ones share.** All 30 were read one by one. They are mostly males with small sizes
and females with large ones. For each size, we looked if the bird is nearer to the middle one of
the other sex in its species. That is true for at least two of the four sizes in 26 of these 30
birds, but only in 54 of all 248. This was counted once with a small program that isn't in this
folder.

### The final test

The linear model learned from all 248 rows and then guessed the 85 that were kept aside:

| | Right | Share |
| --- | --- | --- |
| Linear model | 78 of 85 | 0.918 |
| Simplest guess | 43 of 85 | 0.506 |

With other nests, the share could easily be anywhere from 0.854 to 0.967. For this range, the
program put together 38 nests by drawing from the 38 at random, and the same one could come up
again. It did that 10,000 times, and in 95 of 100 cases, the share was in this range.

| Species | Real sex | Wrong in the final test |
| --- | --- | --- |
| Adelie | female | 1 of 19 |
| Adelie | male | 1 of 19 |
| Chinstrap | female | 1 of 9 |
| Chinstrap | male | 1 of 9 |
| Gentoo | female | 2 of 14 |
| Gentoo | male | 1 of 15 |

These are seven mistakes in all, which is too few to say which kind is the most common. For
Chinstraps, there were only 18 birds.

The code was finished before this test, and nothing about the model was changed after it. You can
run the test again, because the same model gives the same answers. But if you change the model
because of this score, the 85 rows are no longer a fair test.

### Can it be luck?

- **Compared with the simplest guess:** the linear model was better in all 50 cuts.
- **With shuffled answers:** the sexes were dealt out to the penguins at random, 100 times, and the
  model was trained again. Now there is nothing to learn. It got 0.482 on average, from 0.288 to
  0.700 in 500 scores. Even the best of them is below the lowest real score, 0.809. So the model did
  learn something from the measurements.
- **In the final test:** even the low end of the range, 0.854, is far above the simplest guess.
- **The 50 scores aren't 50 separate tests,** because they share the same birds.

### What it can't do, and what nobody checked

- It only knows grown penguins of these three species, near one research station, in three years.
  Nobody checked other places, other years, young birds or other people's way of measuring.
- It always answers, also for another species or an impossible size, and doesn't say when it is
  unsure. Nobody checked how sure it is, or which measurement counts most.
- It doesn't show why males and females differ.
- Don't use it where a wrong answer matters. The blood test is the way to know.

## Do it yourself

You need Python 3.12 or newer. With an older one, such as 3.11, the install stops with an error.
`python3 --version` shows which one you have.

Use the main folder of this repo for all commands. On a Mac or Linux, make a separate place for the
packages, and install what the example needs:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r examples/penguins/requirements.txt
```

On Windows, the first two lines are `py -m venv .venv` and `.venv\Scripts\activate`. Windows
wasn't tried.

Then clean the table:

```sh
python examples/penguins/clean.py
```

The clean table is now in `examples/penguins/data/penguins.csv`. To see that a second cleaning
changes nothing, clean that file into another one:

```sh
python examples/penguins/clean.py --from examples/penguins/data/penguins.csv --to examples/penguins/data/again.csv
```

`--from` and `--to` also work alone. The program refuses to write over the table that it reads.

To draw the chart again from the clean table, and to see the numbers from above:

```sh
python examples/penguins/chart.py
```

It writes `examples/penguins/bills.svg`, and the same table always gives the same file. If the
title isn't true for a table, the program stops and draws nothing. It also has `--from` and `--to`.

To compare the models:

```sh
python examples/penguins/train.py
```

To do that and the final test:

```sh
python examples/penguins/train.py --final
```

Each of the two takes about 20 seconds on an ordinary computer (Linux, Python 3.13, one 2.1 GHz
processor core). Two runs on the same computer gave exactly the same text. Another kind of computer
may give slightly different scores.

## The files

| File | What it does |
| --- | --- |
| `clean.py` | Cleans the table and prints the report. It uses only what comes with Python |
| `chart.py` | Compares the pairs of measurements and draws the chart. It also uses only what comes with Python |
| `bills.svg` | The chart. The program writes it, so don't change it by hand |
| [`report.md`](report.md) | What the penguins showed, on one page. Written by hand from the output of the programs |
| `train.py` | Compares the models, and does the final test with `--final`. It needs scikit-learn |
| `rows.py` | Decides what the model gets, how the rows are split, which model wins, and counts the mistakes. `train.py` uses it, and you don't start it yourself |
| `requirements.txt` | The packages with the table and the models and what they bring along, with exact versions. The factory itself doesn't need them |
