"""Trains one model on the digits and saves it with its score.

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
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import KFold
from sklearn.neighbors import KNeighborsClassifier, NearestCentroid
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import MinMaxScaler
from sklearn.svm import SVC
from threadpoolctl import threadpool_limits

DATA = Path(__file__).parent / "data"
MODEL = "model.joblib"
BLOCKS = 5  # One for each repeat of the plan.
SHOWN = 3  # Mix-ups to report.


def main() -> None:
    chosen = json.loads(Path(os.environ["FACTORY_SETTINGS"]).read_text())
    seed = chosen["seed"]
    images, digits = load(DATA / "train.csv")
    # The seed says which block of neighboring images is held out for the score.
    learn, check = list(KFold(BLOCKS).split(images))[seed]
    model = make_model(chosen["settings"], seed)
    # One processor core, so that the number of cores can't change a score.
    with threadpool_limits(1):
        model.fit(images[learn], digits[learn])
        joblib.dump(model, Path(os.environ["FACTORY_MODEL"], MODEL))
        report(model, images[check], digits[check])


def load(path: Path) -> tuple[numpy.ndarray, numpy.ndarray]:
    rows = numpy.loadtxt(path, delimiter=",", dtype=int)
    return rows[:, :-1].astype(float), rows[:, -1]


def make_model(settings: dict, seed: int):
    match settings["model"]:
        case "average":
            return NearestCentroid()
        case "neighbors":
            return KNeighborsClassifier(settings["neighbors"])
        case "vectors":
            return SVC(C=settings["C"], gamma=settings["gamma"])
        case "forest":
            return RandomForestClassifier(settings["trees"], random_state=seed)
        case "network":
            return make_pipeline(
                MinMaxScaler(),
                MLPClassifier((settings["neurons"],), max_iter=1000, random_state=seed),
            )
    raise ValueError(f"unknown model {settings['model']}")


def report(model, images: numpy.ndarray, digits: numpy.ndarray) -> None:
    """Write how well the model reads these images."""
    begin = time.perf_counter()
    answers = model.predict(images)
    seconds = time.perf_counter() - begin
    result = {
        "score": round(100 * float((answers == digits).mean()), 2),
        "details": {"answers per second": round(len(digits) / seconds)},
        "mistakes": mix_ups(digits, answers),
    }
    Path(os.environ["FACTORY_RESULT"]).write_text(json.dumps(result))


def mix_ups(digits: numpy.ndarray, answers: numpy.ndarray) -> list[str]:
    """The most common ones first, and the smaller digit first if equally common."""
    pairs = zip(digits.tolist(), answers.tolist(), strict=True)
    counts = Counter((digit, answer) for digit, answer in pairs if digit != answer)
    order = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [
        f"{digit} read as {answer} ({count} {'time' if count == 1 else 'times'})"
        for (digit, answer), count in order[:SHOWN]
    ]


if __name__ == "__main__":
    main()
