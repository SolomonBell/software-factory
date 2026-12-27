# Example: the waiting line of a cafe

A small cafe has one person at the counter, and guests wait in line. How much shorter is the wait
with a second person? And how sure is that answer?

A program imitates the line on the computer. This is called a simulation. **The cafe and its numbers
are made up:** 24 guests come per hour, and serving one takes 2 minutes, both on average.

It was built with the help of the simulation builder, one of the factory's
[specialists](../../docs/specialists.md#the-list).

## What came out

**A second person saves about 7.5 minutes per guest.** With one person, a guest waits about 8
minutes on average. With two, it is less than half a minute. This is the program's whole answer:

```text
A made-up cafe. Guests per hour: 24. Minutes to serve one: 2.
200 repeats with seed 188. Each leaves out 1000 guests and counts the next 3000.

Minutes of waiting                  one person          two people
  average                         7.87 +- 0.21    0.3764 +- 0.0074
  exact average                          8.000             0.38095
  the exact one is            inside the range    inside the range
  longest, middle repeat                  48.5                9.65
  longest, all repeats                    96.6                20.4

+- is a 95% range. It says how sure the average is, not how long guests wait.
A longest wait is the longest among the 3000 counted guests of one repeat.

A second person saves 7.50 +- 0.20 minutes of waiting on average.
```

- **The range** after `+-` says how sure the average is. "7.87 +- 0.21" means from 7.66 to 8.08. It
  doesn't say how long one guest may wait. That can be much longer.
- **95%** means that about 1 of 20 such ranges misses the true value. So with another seed, "outside
  the range" can appear, and it isn't a mistake. A seed is the number from which the random numbers
  start.
- **The longest waits** are for 3000 guests in a row. With more guests, they would be longer.
  "Middle" is the value halfway when you sort all repeats by their longest wait.

## How it works

1. **Guests.** They come at random times into one line. Some orders are quick, and a few take long.
   The first to come is the first to be served. The wait ends when the serving begins.
2. **The same guests twice.** The program serves the same guests once with one person and once with
   two. They come at the same minutes with the same orders. Otherwise, one case could be luckier,
   with fewer guests or quicker orders. So the difference comes only from the second person.
3. **Many repeats.** One run could be a lucky one, so there are 200, each with new guests.
4. **Without the start.** Each repeat begins with an empty cafe, where nobody has to wait yet. The
   first 1000 guests are left out, until the line is as it usually is.

If guests come faster than they can be served, or exactly as fast, the line grows without end. Then
there is no average, and the program says so. If a person would be more than 90% busy, the
line settles too slowly for these runs, and the program shows no average either.

## Compared with a formula

For this simple line, the exact average is known. First comes the part of the time in which a person
is busy: guests per hour x minutes to serve / 60 / people. That is 0.8 for one person and 0.4 for
two.

```text
one person:  minutes to serve x busy / (1 - busy)                    = 8.000 minutes
two people:  minutes to serve x busy x busy / (1 - busy x busy)      = 0.381 minutes
```

Both are inside the program's ranges. We also tried 500 other seeds, once. The range held the exact
average 476 times for one person and 484 times for two. That is close to the 95% it should be.

The formulas go back to A. K. Erlang. They are in the free lecture notes
["Queueing Systems"](https://iadan.win.tue.nl/queueing.pdf) by Ivo Adan and Jacques Resing (2015),
in sections 4.3 and 5.2. Section 5.2 has the formula for any number of people. For two, it becomes
the one above.

**So the averages alone didn't need a simulation.** The formula is there to check the program. Only
the longest waits come from the simulation alone.

## Do it yourself

You need Python 3.11 or newer, and nothing else. Use the main folder of this repo:

```sh
python examples/waiting-line/waiting_line.py
```

It took about 0.8 seconds on an ordinary computer (Linux, Python 3.13, one 2.1 GHz processor core).
It makes no connection to the internet, and gives the same answer each time. Windows and Mac weren't
tried.

Try other numbers, or other random guests with another seed:

```sh
python examples/waiting-line/waiting_line.py --guests-per-hour 20 --minutes-to-serve 2.5 --seed 7
```

With 40 guests per hour, the line of one person grows without end:

```sh
python examples/waiting-line/waiting_line.py --guests-per-hour 40
```

## What it doesn't show

- **A real cafe.** Both numbers are guesses, and they matter a lot. By the formula, 10% fewer guests
  make 5.1 minutes out of the 8.0 with one person, and 10% more make 14.7. With two people, it stays
  under half a minute.
- **A whole day.** It leaves out rush hours and the empty start in the morning.
- **What guests do.** Here nobody leaves a long line, and nobody comes in a group.
- **Real serving times.** Here they vary a lot. If all orders took about as long, the waits would be
  shorter.
- **An almost empty cafe.** If hardly anybody waits, the range is less reliable.
