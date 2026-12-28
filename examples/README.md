# The examples

Each folder here is one finished piece of work that the factory built. Each has its own README
with the results, how sure they are, and what nobody tried.

| Example | What it shows | Built with | What you need to try it |
| --- | --- | --- | --- |
| [Penguins](penguins/README.md) | A messy table, cleaned and drawn, a model that guesses the sex of a penguin, and [a one-page report](penguins/report.md) | Data cleaner, chart maker, table model builder, model checker, report writer, package updater | Python 3.12, packages |
| [Library](library/README.md) | A database, moved to a better structure without losing anything | Database designer, SQL writer | Python 3.11 |
| [Library page](library-page/README.md) | The small library in the browser, with a search and the late books | API builder, page builder | Python 3.11, a browser |
| [Library sign-in](library-login/README.md) | The same page, where only signed-in staff can return a book. An example to learn from, not ready for a real website | Login builder, secret keeper | Python 3.11, a browser |
| [Conference](timetable/README.md) | A plan with as few time slots as possible, and the proof | Algorithm solver | Python 3.11 |
| [Cafe](waiting-line/README.md) | A waiting line, imitated with one and with two people serving | Simulation builder | Python 3.11 |
| [Chat](chat/README.md) | A tiny chat between windows on one computer | Network builder, parallel code builder, bug hunter | Python 3.11 |
| [Old C library](c-memory/README.md) | A real memory mistake in C, made visible and repaired | C memory fixer | Linux, a C compiler, `patch`, Valgrind |
| [Search: handwritten digits](digits/README.md) | A whole search for the best model, for small pictures | [Experiment tools](../docs/experiments.md) | Python 3.11, packages, the `factory` command |
| [Search: strength of a wine](wine/README.md) | A whole search for a model that predicts a number | [Experiment tools](../docs/experiments.md) | Python 3.11, packages, the `factory` command |
| [Commands](command-systems/README.md) | 4,000 sentences about terminal commands, and a small model that guesses which system each one is for. It is right for about 64 of 100 | Data collector, text model builder | Python 3.11, packages |
| [Digit network](digit-network/README.md) | A small neural network, which wasn't better than a simple model | Neural network builder, image model builder | Python 3.11, packages |
| [Wine columns](wine-columns/README.md) | Four versions of a small model, and an honest answer: nothing helped more than luck | Feature maker, model tuner | Python 3.11, packages |
| [Newer versions](newer-versions/README.md) | A question to a real online service: which packages in a list have a newer version? | Service connector | Python 3.11, the internet |

"Built with" names the [specialists](../docs/specialists.md) that helped. A newer Python works too.

## Before you start

All examples were tried on Linux only. Use the main folder of this repo for every command.

An example that needs packages has a file `requirements.txt` with exact versions. Everything in it is
free. The packages of one example take about 220 to 270 MB. First make a separate place for the packages. On a Mac or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
```

On Windows, in Command Prompt:

```bat
py -m venv .venv
.venv\Scripts\activate
```

Then run the `pip install` line of the example. The penguins need newer versions of some packages than
the others. So run that line again when you come back to an example.
