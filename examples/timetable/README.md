# Example: a conference with as few time slots as possible

A small conference has 16 talks and 4 rooms. In which room and at what time should each talk be, so
that nobody has to be in two places at once? And how short can the conference be?

A time slot is a part of the day in which several talks happen at once, each in its own room. The
program looks for a plan with as few slots as possible, and says if a shorter one can't exist.
**The conference, its people, its talks and its rooms are made up.**

It was built with the help of the algorithm solver, one of the factory's
[specialists](../../docs/specialists.md#the-list).

## What came out

**6 slots are enough, and 5 are not.** A simple way to plan, which puts each talk into the first
slot where it fits, needs 8. This is the program's whole answer:

```text
Slot 1
  Big hall  Painting a sunrise        Ada Applebee   100 of 150 seats  painters
  Library   Lullabies that work       Dan Dandelion   70 of  80 seats  singers, parents
  Studio    Bread without a recipe    Cleo Cloud      50 of  60 seats  bakers

Slot 2
  Big hall  Cakes from the garden     Dan Dandelion  120 of 150 seats  bakers, gardeners
  Library   Songs for an exam week    Ben Biscuit     50 of  80 seats  singers, students

Slot 3
  Big hall  A choir for beginners     Gus Gumboot    120 of 150 seats  singers, students
  Library   Cycling with a child      Ben Biscuit     40 of  80 seats  cyclists, parents
  Studio    The patient sourdough     Eve Eggplant    40 of  60 seats  bakers

Slot 4
  Big hall  Paint your own bike       Dan Dandelion  100 of 150 seats  cyclists, painters
  Library   Songs for tomatoes        Ben Biscuit     30 of  80 seats  gardeners, singers
  Studio    Moving out of home        Finn Firefly    20 of  60 seats  parents, students

Slot 5
  Big hall  Baking with children      Dan Dandelion  100 of 150 seats  bakers, parents
  Library   Cheap bikes for students  Cleo Cloud      70 of  80 seats  cyclists, students
  Studio    Sing louder               Hana Honeybee   30 of  60 seats  singers

Slot 6
  Big hall  Collecting seeds by bike  Eve Eggplant    70 of 150 seats  gardeners, cyclists
  Library   How to take notes         Cleo Cloud      70 of  80 seats  students

Slots in this plan              6
Slots in the first plan         8
No plan can have fewer than     6
Steps of the search            46

Proven: no plan with fewer than 6 slots exists.
```

The smallest room, the Attic, stays empty. That is fine, because only the number of slots counts.

## How it works

1. **Clash.** Two talks clash if they have the same speaker, or if one group wants to hear both.
   They can't be in the same slot. In each slot, the largest talk gets the largest room, the second
   largest the second, and so on. If that doesn't fit, no other way does.
2. **First plan.** Each talk goes into the first slot that works, or else into a new one. This is
   quick, but often not the shortest plan.
3. **Bound.** This is a number of slots that no plan can beat. For example, five talks that all
   clash with each other need five slots. Here the bound starts at 5.
4. **Search.** The program looks for a plan with one slot fewer. It starts with the talk that has
   the fewest slots left. When a talk has no slot left, it goes back and tries something else. If
   nothing is left to try, the shortest plan is proven.
5. **Steps.** One step is one try to put a talk into a slot. After 20,000 steps the program stops,
   shows its best plan and says that a shorter one may exist.

If a talk fits in no room, there is no plan. The program then names the talk, its seats and the
seats of the largest room.

## Why 5 slots are not enough

You can check this by hand:

- Five talks need more than 80 seats, so they only fit in the Big hall. With 5 slots, each slot has
  exactly one of them.
- "Lullabies that work" can't be with three of these five, because Dan Dandelion gives them too. It
  can't be with "A choir for beginners", because singers want both. So it is with "Painting a
  sunrise", and takes the Library.
- Students want to hear five talks, so each slot has one of these too, also this one. But none can
  be there:
  - "A choir for beginners" is in the Big hall in another slot.
  - "How to take notes" and "Cheap bikes for students" need 70 seats, and no such room is left.
  - "Songs for an exam week" clashes with the lullabies because of the singers, and "Moving out of
    home" because of the parents.

So a plan with 5 slots can't work.

## How much slower it gets with more talks

`measure.py` made 20 random conferences of each size, with 10 rooms and many small groups. That makes
them hard. "Middle" is the value halfway when you sort all 20 by size:

| Talks | Middle steps | Most steps | Proven |
| --- | --- | --- | --- |
| 10 | 4 | 17 | 20 of 20 |
| 20 | 20 | 47 | 20 of 20 |
| 30 | 30 | 95 | 20 of 20 |
| 40 | 40 | 722 | 20 of 20 |
| 50 | 50 | 1,314 | 20 of 20 |
| 60 | 60 | 1,143 | 20 of 20 |

Each of these took less than 0.1 seconds on an ordinary computer (Linux, Python 3.13, one 2.1 GHz
processor core). The steps are the same each time, but the seconds aren't.

The size alone doesn't tell how hard a conference is. The middle one with 60 talks needed only 60
steps, one for each talk, but the hardest one with 50 needed more than a thousand.

With more clashes it gets much harder. We also tried 15 conferences with 100 talks and 8 to 30
groups for each talk, once, with a small program that isn't in this folder. 10 of them reached the
limit of 20,000 steps without a proof. The slowest took 2.4 seconds.

## What it doesn't show, and what it isn't for

- **Large conferences.** It refuses more than 100 talks.
- **A real event, unless a person checks the plan.** It doesn't know wishes, breaks, talks of
  different lengths or times when a speaker can't come.
- **Speakers who want to listen.** The program only knows that they can't give two talks at once.
- **What people really want.** It takes it that everybody in a group wants to hear all of its talks,
  and that the number of seats is right.
- **The nicest plan.** Many plans can be equally short. It shows the first one that it finds.

## Do it yourself

You need Python 3.11 or newer, and nothing else. Use the main folder of this repo:

```sh
python examples/timetable/timetable.py
```

It took about 0.1 seconds, makes no connection to the internet and gives the same answer each time.
Windows and Mac weren't tried.

To see an answer without a proof, stop the search after 5 steps:

```sh
python examples/timetable/timetable.py --steps 5
```

It then shows the plan with 8 slots, and this is the last line:

```text
Not proven: the search stopped at its limit of 5 steps. A shorter plan may exist, but none with fewer than 5 slots.
```

To plan your own conference, copy `conference.toml`, change the copy in a text editor, and put its
name behind the command:

```sh
python examples/timetable/timetable.py my-conference.toml
```

If something in the file is wrong, the program stops and says what. It also stops if two names
differ only in capitals or spaces, because they may be the same person.

To measure the steps again, also with the seconds:

```sh
python examples/timetable/measure.py --seconds
```

## The files

| File | What it does |
| --- | --- |
| `conference.toml` | The rooms and talks. TOML is a simple format for settings, which you can read and change |
| `timetable.py` | Reads the file, makes the plan and says if it is proven |
| `measure.py` | Counts the steps for random conferences of different sizes |
