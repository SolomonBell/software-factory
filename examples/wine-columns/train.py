"""Compares four versions of a small model that guesses the alcohol of a wine.

With --final, it also does the one final test.
"""

import argparse
import hashlib
import sys
import time

import numpy
import rules
from rules import CannotScore
from sklearn.datasets import load_wine
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR
from threadpoolctl import threadpool_limits

DATA = "cbe26fb3f28336737cff950ef45de53ed1612e882456c7cc375a3339e34fc5fc"


def load() -> tuple[numpy.ndarray, numpy.ndarray]:
    """All columns and the alcohol of each wine: first the 140, then the 38."""
    wines = load_wine()
    if tuple(wines.feature_names) != ("alcohol", *rules.COLUMNS):
        raise CannotScore("the measurements of the wines have changed")
    # The same steps as in examples/wine/make_data.py, so the same 38 are kept aside.
    # The grower is only used here, and no model gets it.
    parts = train_test_split(
        numpy.roll(wines.data, -1, axis=1),
        test_size=rules.KEPT_ASIDE,
        random_state=0,
        stratify=wines.target,
    )
    rows = numpy.concatenate(parts).astype("<f8")
    if hashlib.sha256(rows.tobytes()).hexdigest() != DATA:
        raise CannotScore("these aren't the wines that this example was made for")
    measurements, alcohol = rows[:, :-1], rows[:, -1]
    if len({tuple(row) for row in measurements.tolist()}) != len(rows):
        raise CannotScore("two wines have the same measurements")
    new = [rules.new_columns(row) for row in measurements.tolist()]
    return numpy.column_stack([measurements, new]), alcohol


def make_model(settings: rules.Settings, columns: int):
    """Averages and scales are learned inside, so only from the learning wines."""
    if not settings:
        return DummyRegressor()  # Always the average.
    if "alpha" in settings:
        return make_pipeline(StandardScaler(), Ridge(**settings))
    scaled = {**settings, "gamma": settings["gamma"] / columns}
    return make_pipeline(StandardScaler(), SVR(**scaled))


def make_guesser(table: numpy.ndarray, alcohol: numpy.ndarray):
    """The one function that gives wines to a model."""
    places = {name: place for place, name in enumerate(rules.ALL)}

    def guess(columns, settings, learn, check) -> list[float]:
        chosen = table[:, [places[name] for name in columns]]
        model = make_model(settings, len(columns)).fit(chosen[learn], alcohol[learn])
        return model.predict(chosen[check]).tolist()

    return guess


def run(final: bool) -> None:
    if final:
        rules.refuse_twice(rules.RESULT)
    table, alcohol = load()
    guess = make_guesser(table, alcohol)
    known = alcohol.tolist()

    def error(columns, settings, learn, check) -> float:
        guesses = guess(columns, settings, learn, check)
        return rules.average_error([known[i] for i in check], guesses)

    result = rules.compare(error)
    if not final:
        print(rules.comparison(result))
        print(f"The {rules.KEPT_ASIDE} test wines weren't used. --final does that")
        return
    best = rules.winner(result["scores"])
    tested = rules.final(error, guess, best)
    result = {
        "data": DATA,
        **result,
        "winner": best,
        "alcohol": known[rules.LEARNING :],
        "final": tested,
    }
    rules.save(result, rules.RESULT)
    print(rules.show(result))


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Compare four small wine models.")
    parser.add_argument(
        "--final", action="store_true", help="also do the final test, only once"
    )
    options = parser.parse_args(arguments)
    begin = time.perf_counter()
    try:
        # One processor core, so that the number of cores can't change a score.
        with threadpool_limits(1):
            run(options.final)
    except CannotScore as problem:
        sys.exit(f"Stopped: {problem}")
    print(f"It took {time.perf_counter() - begin:.0f} seconds")


if __name__ == "__main__":
    main()
