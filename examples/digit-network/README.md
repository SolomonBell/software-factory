# Example: a small neural network that reads digits

**The network is as good as a simple model, as far as 360 pictures can tell.** On average, it
read about 3 fewer of them right. So the simple model is the better choice: it is ready-made and
learns much faster.

It was built with the help of two of the factory's [specialists](../../docs/specialists.md#the-list):
the neural network builder and the image model builder.

## What came out

Both models learned from the same 1,437 pictures of handwritten digits, and then read the same 360
that were kept aside. Each picture has 8 by 8 dots. The network was trained ten times with other
random numbers. The simple model, called support vectors, draws borders between the digits. It has
no chance in it, so once is enough.

| Model | Right | Share |
| --- | --- | --- |
| Support vectors | 345 of 360 | 95.8% |
| Network, average of 10 trainings | 341.8 of 360 | 94.9% |
| Network, lowest | 339 of 360 | 94.2% |
| Network, highest | 346 of 360 | 96.1% |

The advantage of the network is **-0.89 points**, with a range from -2.22 to +0.44.
Below 0 means that the network is behind. The range says how much this can change with other pictures
of the same kind: in 95 of 100 cases, it is between these two values. It includes 0, so the
difference can be luck. For it, the program drew 360 of these pictures at random, with repetition,
10,000 times. The rule for "as good" was fixed before this test.

## What a neural network does here

It is a long calculation with 38,282 numbers that start at random. Small filters of 3 by 3 dots
slide over the picture and look for strokes. A second layer of filters looks for combinations of
strokes, and the last part turns them into ten values, one for each digit. The largest value is the
answer. After each 32 pictures, the program works out which way each number has to move to make the
mistakes smaller, and moves it a little. It goes through the pictures 20 times. Each time, 29 of
the 1,437 are left out by chance.

Before the real training, the program checks this calculation, and that the network can learn ten
pictures by heart. If not, it stops.

## Where it is wrong

These are the most common mix-ups, as times per training on average:

| Mix-up | Times |
| --- | --- |
| 4 read as 9 | 3.0 |
| 3 read as 8 | 2.1 |
| 3 read as 5 | 2.0 |
| 8 read as 1 | 1.6 |
| 1 read as 9 | 1.4 |

<img src="wrong.svg" width="480" alt="12 pictures of single digits, 8 by 8 grey dots each, that the network read wrong in at least 9 of 10 trainings. Really 8, read as 1. Really 0, read as 4. Really 4, read as 9, three times. Really 9, read as 8. Really 9, read as 5. Really 3, read as 2. Really 3, read as 5, twice. Really 1, read as 9. Really 7, read as 8.">

These are the 12 worst of the 17 pictures that at least 5 of 10 trainings read wrong. Claude, the AI
that built this, looked at them. The 0 and the 1 look clear, and the three 4s can be read too. The 8
and the two 3s that were read as 5 are hard, even if you know the answer. The support vectors gave
a wrong answer for the first ten too, so both models mostly fail on the same pictures.

This is how many of each digit were read right:

| Digit | Right, network on average | Right, support vectors | Pictures |
| --- | --- | --- | --- |
| 0 | 33.5 | 34 | 35 |
| 1 | 34.6 | 36 | 36 |
| 2 | 34.8 | 35 | 35 |
| 3 | 32.0 | 32 | 37 |
| 4 | 34.0 | 34 | 37 |
| 5 | 37.0 | 37 | 37 |
| 6 | 36.6 | 37 | 37 |
| 7 | 35.0 | 36 | 36 |
| 8 | 29.5 | 30 | 33 |
| 9 | 34.8 | 34 | 37 |

## What to be careful about

- **These 360 pictures were looked at before.** [The other digits example](../digits/README.md)
  tested three choices of support vectors on them, and their scores of about 96% were known when
  this one was planned. No network was tested on them before, and no setting here was chosen with
  them.
- **The simple model had more searching behind it.** Its three settings come from that earlier
  search, which used only the 1,437 pictures. The network had four choices. The best one has the
  most filters and the largest steps that were tried, so a larger network may be better.
- **The range is probably too narrow.** The pictures come from 13 people, and nobody knows who wrote
  which. So the same person can be in both parts.
- **Ten trainings only show the luck of the start.** They say nothing about other pictures.
- **It always answers,** also for something that isn't a digit.
- No graphics card, no Mac, no Windows and no photo of a real page was tried.

**Why not PyTorch,** the usual tool for this? On Linux, its normal installation downloads about 3 GB,
mostly for graphics cards. Here the network is written by hand with numpy, which is small and enough
for tiny pictures.

## Do it yourself

Use the main folder of this repo for all commands. On a Mac or Linux, make a separate place for the
packages, and install what the example needs (about 220 MB, free):

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r examples/digit-network/requirements.txt
```

On Windows, the first two lines are `py -m venv .venv` and `.venv\Scripts\activate`.

To check the network and compare the settings, without the 360 pictures:

```sh
python examples/digit-network/train.py
```

To do that and the final test, first delete `examples/digit-network/result.json` in your copy.
Otherwise the program refuses, because the final test is meant to be done once:

```sh
python examples/digit-network/train.py --final
```

It took 57 seconds with the final test and 39 without it (Linux, Python 3.13, one core of a 2.1 GHz
Intel Xeon). A second run on the same computer gave exactly the same files. Another kind of computer
may give slightly different scores, which wasn't tried.

To see the saved result and draw the pictures again, without any package:

```sh
python examples/digit-network/scoring.py
```

## The files

| File | What it does |
| --- | --- |
| `train.py` | Checks the network, compares the settings, and does the final test with `--final` |
| `network.py` | The network and how it learns. You don't start it yourself |
| `scoring.py` | Decides which pictures are for what, which settings win, and counts the mistakes |
| `result.json` | The saved result with every answer. `train.py` writes it |
| `wrong.svg` | The drawing. The program writes it, so don't change it by hand |
| `requirements.txt` | The packages, with exact versions. The factory itself doesn't need them |
