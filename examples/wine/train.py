"""Trains one model that guesses the alcohol of a wine, and saves it with its score.

`factory experiment run` starts it and says in three variables what to do. They are
explained in docs/experiments.md.
"""

import json
import os
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR
from threadpoolctl import threadpool_limits

DATA = Path(__file__).parent / "data"
MODEL = "model.joblib"
PARTS = 5  # One for each repeat of the plan.
FAR = 0.5  # A guess that is further off counts as a mistake.
MEDIUM = 12.5  # Percent of alcohol. Below this, a wine is weak.
STRONG = 13.5  # From here on, a wine is strong.
KINDS = ("weak", "medium", "strong")


def main() -> None:
    chosen = json.loads(Path(os.environ["FACTORY_SETTINGS"]).read_text())
    seed = chosen["seed"]
    measurements, alcohol = load(DATA / "train.csv")
    # The seed says which part of the wines is held out for the score.
    learn, check = list(KFold(PARTS).split(measurements))[seed]
    model = make_model(chosen["settings"], seed)
    # One processor core, so that the number of cores can't change a score.
    with threadpool_limits(1):
        model.fit(measurements[learn], alcohol[learn])
        joblib.dump(model, Path(os.environ["FACTORY_MODEL"], MODEL))
        report(model, measurements[check], alcohol[check])


def load(path: Path) -> tuple[numpy.ndarray, numpy.ndarray]:
    rows = numpy.loadtxt(path, delimiter=",")
    return rows[:, :-1], rows[:, -1]


def make_model(settings: dict, seed: int):
    match settings["model"]:
        case "average":
            return DummyRegressor()
        case "line":
            return scaled(Ridge(settings["alpha"]))
        case "neighbors":
            return scaled(KNeighborsRegressor(settings["neighbors"]))
        case "vectors":
            return scaled(SVR(C=settings["C"], gamma=settings["gamma"]))
        case "forest":
            return RandomForestRegressor(settings["trees"], random_state=seed)
    raise ValueError(f"unknown model {settings['model']}")


def scaled(model):
    """The measurements have different units. This makes them equally important.

    It learns how from the same wines as the model, never from those for the score.
    """
    return make_pipeline(StandardScaler(), model)


def report(model, measurements: numpy.ndarray, alcohol: numpy.ndarray) -> None:
    """Write how close the model's guesses for these wines are."""
    begin = time.perf_counter()
    guesses = model.predict(measurements)
    seconds = time.perf_counter() - begin
    errors = numpy.abs(guesses - alcohol)
    result = {
        "score": round(float(errors.mean()), 4),
        "details": {
            "largest error": round(float(errors.max()), 4),
            "answers per second": round(len(alcohol) / seconds),
        },
        "mistakes": far_off(alcohol, guesses),
    }
    Path(os.environ["FACTORY_RESULT"]).write_text(json.dumps(result))


def far_off(alcohol: numpy.ndarray, guesses: numpy.ndarray) -> list[str]:
    """The most common ones first, and the weaker wine first if equally common."""
    counts = Counter()
    for real, guess in zip(alcohol.tolist(), guesses.tolist(), strict=True):
        # Rounded, because a computer can turn exactly 0.5 into slightly more.
        off = round(guess - real, 6)
        if abs(off) > FAR:
            kind = (real >= MEDIUM) + (real >= STRONG)
            counts[kind, "high" if off > 0 else "low"] += 1
    order = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [
        f"{KINDS[kind]} wine guessed too {direction} "
        f"({count} {'time' if count == 1 else 'times'})"
        for (kind, direction), count in order
    ]


if __name__ == "__main__":
    main()
