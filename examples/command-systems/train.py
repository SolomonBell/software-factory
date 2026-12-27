"""Trains a small model that guesses from one sentence which system a command is for.

With --final, it also does the one final test. It reads only the saved table.
"""

import argparse
import platform
import sys
import time

import numpy
import rules
import sklearn
from rules import CannotScore
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits

STRONGEST = 12


def make_model(settings: rules.Settings):
    """Counts words and pairs of words. The list of words is learned inside too."""
    return make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2)),
        LogisticRegression(max_iter=2000, **settings),
    )


def guess(settings, sentences, groups, others) -> list[str]:
    """The one function that gives sentences to a model."""
    return make_model(settings).fit(sentences, groups).predict(others).tolist()


def strongest_words(rows: list[rules.Row], settings: rules.Settings) -> dict:
    """The words that speak most for each group, from the learning part only."""
    blocks, _ = rules.split(rows)
    learn = sorted(row for block in blocks for row in block)
    model = make_model(settings)
    model.fit([rows[row][1] for row in learn], [rows[row][2] for row in learn])
    names = model[0].get_feature_names_out()
    return {
        str(group): names[numpy.argsort(-weights)[:STRONGEST]].tolist()
        for group, weights in zip(model[1].classes_, model[1].coef_, strict=True)
    }


def show_learning(rows: list[rules.Row], scores: list[dict], best: list[str]) -> str:
    """The choices, and the best one next to the two simple ways."""
    blocks, _ = rules.split(rows)
    order = [row for block in blocks for row in block]
    real = [rows[row][2] for row in order]
    ways = {
        "chosen": best,
        rules.RULE: [rules.word_rule(rows[row][1]) for row in order],
        rules.ALWAYS: [rules.USUAL] * len(order),
    }
    lines = [rules.show_choices(scores)]
    for name, guesses in ways.items():
        share, average = rules.right(real, guesses), rules.average_right(real, guesses)
        lines.append(f"  {name}: {share:.3f}, {average:.3f}")
    return "\n".join(lines)


def run(final: bool, begin: float) -> None:
    if final:
        rules.refuse_twice(rules.RESULT)
    rows = rules.read_table()
    scores, best = rules.compare(guess, rows)
    settings = rules.pick(scores)
    print(show_learning(rows, scores, best))
    if not final:
        print(f"Chosen: {settings}")
        print("The test part wasn't used. --final does that")
        return
    guesses = rules.final(guess, rows, settings)
    result = {
        "table": rules.table_checksum(),
        "versions": {
            "python": platform.python_version(),
            "scikit-learn": sklearn.__version__,
            "numpy": numpy.__version__,
        },
        "choices": scores,
        "settings": settings,
        "words": strongest_words(rows, settings),
        "guesses": {name: rules.pack(all_) for name, all_ in guesses.items()},
        "seconds": round(time.perf_counter() - begin, 1),
    }
    rules.save(result, rules.RESULT)
    print(rules.show(result, rows))


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Train the small model and score it.")
    parser.add_argument(
        "--final", action="store_true", help="also do the final test, only once"
    )
    return parser


def main(arguments: list[str] | None = None) -> None:
    options = make_parser().parse_args(arguments)
    begin = time.perf_counter()
    try:
        # One processor core, so that the number of cores can't change a score.
        with threadpool_limits(1):
            run(options.final, begin)
    except CannotScore as problem:
        sys.exit(f"Stopped: {problem}")
    print(f"It took {time.perf_counter() - begin:.0f} seconds")


if __name__ == "__main__":
    main()
