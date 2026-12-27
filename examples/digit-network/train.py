"""Trains a small neural network and a simple model on the same handwritten digits.

It chooses the settings of both. With --final, it also does the one final test.
"""

import argparse
import hashlib
import sys
import time

import network
import numpy
import scoring
from network import CannotLearn
from scoring import CannotScore
from sklearn.datasets import load_digits
from sklearn.svm import SVC
from threadpoolctl import threadpool_limits

DATA = "68aea062d35a127749050fa0e52dca09d6569ac08092c925610e0954e172dde2"
FULL = 16  # The number for a dot full of ink.

NETWORKS = [
    {"width": width, "rate": rate} for width in (8, 16) for rate in (0.001, 0.003)
]
# The pictures are divided by 16, so gamma has to be 16 x 16 times as large.
VECTORS = [{"C": 10, "gamma": gamma * FULL * FULL} for gamma in (0.0005, 0.001, 0.002)]


def load() -> tuple[numpy.ndarray, numpy.ndarray]:
    images, digits = load_digits(return_X_y=True)
    rows = numpy.column_stack([images, digits]).astype("uint8").tobytes()
    if len(images) != scoring.PICTURES or hashlib.sha256(rows).hexdigest() != DATA:
        raise CannotScore("these aren't the pictures that this example was made for")
    pictures = (images / FULL).astype(numpy.float32)
    # Nothing may change the pictures on the way.
    pictures.flags.writeable = False
    digits.flags.writeable = False
    return pictures, digits


def make_reader(pictures: numpy.ndarray, digits: numpy.ndarray):
    """The one function that gives pictures to either model.

    It returns the answers, and a fingerprint of everything that the model got.
    """

    def read(candidate, seed, learn, check) -> tuple[list[int], str]:
        got = pictures[learn], digits[learn], pictures[check]
        if "width" in candidate:
            values = network.train(*got[:2], **candidate, seed=seed)
            answers = network.answers(values, got[2])
        else:
            answers = SVC(**candidate).fit(*got[:2]).predict(got[2])
        # Afterwards, so that a model that changes its pictures is noticed.
        mark = hashlib.sha256()
        for part in got:
            mark.update(part.tobytes())
        return answers.tolist(), mark.hexdigest()

    return read


def check_gradients() -> float:
    """Compare the gradients with what really happens after a tiny change."""
    chance = numpy.random.default_rng(0)
    pictures, digits = chance.random((4, 64)), chance.integers(0, 10, 4)
    values = network.start(4, chance, numpy.float64)
    for bias in values[1::2]:
        bias += chance.normal(size=bias.shape) / 10
    _, found = network.gradients(values, pictures, digits)
    tiny, largest = 1e-5, 0.0
    for value, gradient in zip(values, found, strict=True):
        flat = value.reshape(-1)  # Shares its memory with value.
        for place in chance.permutation(flat.size)[:60]:
            before, errors = flat[place], []
            for change in (tiny, -tiny):
                flat[place] = before + change
                errors.append(
                    network.error(network.forward(values, pictures)[0], digits)[0]
                )
            flat[place] = before
            real = (errors[0] - errors[1]) / (2 * tiny)
            largest = max(largest, abs(real - gradient.reshape(-1)[place]))
    if not largest < 1e-6:
        raise CannotLearn(f"a gradient is wrong by {largest:.2g}")
    return largest


def check_by_heart(
    pictures: numpy.ndarray, digits: numpy.ndarray, width: int, rate: float
) -> tuple[float, float]:
    """Learn one picture of each digit by heart: the error before and after."""
    known = digits[: scoring.LEARNING].tolist()
    ten = [known.index(digit) for digit in range(network.DIGITS)]
    pictures, digits = pictures[ten], digits[ten]
    values = network.start(width, numpy.random.default_rng(0))
    before, _ = network.error(network.forward(values, pictures)[0], digits)
    if not 2 < before < 3.5:
        raise CannotLearn(f"the error at the start is {before:.2f}, not about 2.3")
    everything = numpy.arange(len(ten))
    network.learn(values, pictures, digits, [everything] * 200, rate)
    after, _ = network.error(network.forward(values, pictures)[0], digits)
    right = int((network.answers(values, pictures) == digits).sum())
    if right != len(ten) or not after < 0.01:
        raise CannotLearn(
            f"it can't learn ten pictures by heart: {right} right, error {after:.3f}"
        )
    return before, after


def check_network(pictures: numpy.ndarray, digits: numpy.ndarray) -> None:
    """Stop before the real training if the network has a mistake."""
    print(f"Gradients: at most {check_gradients():.1g} apart from the real ones")
    for settings in NETWORKS:
        before, after = check_by_heart(pictures, digits, **settings)
        print(
            f"Ten pictures by heart, {named(settings)}: all right, "
            f"error {before:.2f} at the start and {after:.4f} at the end"
        )


def named(settings: dict) -> str:
    return ", ".join(f"{name} {value:g}" for name, value in settings.items())


def pick(title: str, candidates: list[dict], read, digits) -> tuple[dict, list[dict]]:
    """The winner, and all choices with how many pictures they read right."""
    print(f"{title}, right of the {scoring.LEARNING} pictures for learning:")
    best, scores = scoring.choose(candidates, read, digits)
    choices = []
    for settings, right in zip(candidates, scores, strict=True):
        choices.append({**settings, "right": right})
        mark = "  <- chosen" if settings is best else ""
        share = scoring.of_all(right, scoring.LEARNING)
        print(f"  {named(settings)}: {share}{mark}")
    return best, choices


def make_result(
    best: tuple[dict, dict], choices: tuple[list, list], read, pictures, digits
) -> dict:
    """Do the final test, and put together everything that is saved."""
    trainings, (simple, simple_mark) = scoring.final(*best, read)
    truth = "".join(map(str, digits[scoring.LEARNING :]))
    answers = ["".join(map(str, each)) for each, _ in trainings]
    return {
        "data": DATA,
        "digits": truth,
        "network": {
            "choices": choices[0],
            "chosen": best[0],
            "values": count_values(best[0]["width"]),
            "fingerprint": trainings[0][1],
            "answers": answers,
        },
        "vectors": {
            "choices": choices[1],
            "chosen": best[1],
            "fingerprint": simple_mark,
            "answers": "".join(map(str, simple)),
        },
        "pictures": {
            str(position): " ".join(
                str(round(FULL * dot)) for dot in pictures[position]
            )
            for position, *_ in scoring.often_wrong(truth, answers)
        },
    }


def count_values(width: int) -> int:
    return network.size(network.start(width, numpy.random.default_rng(0)))


def run(final: bool) -> None:
    if final:
        scoring.refuse_twice(scoring.RESULT)
    pictures, digits = load()
    check_network(pictures, digits)
    read_marked = make_reader(pictures, digits)

    def read(*asked) -> list[int]:
        return read_marked(*asked)[0]

    networks = pick("Network", NETWORKS, read, digits)
    vectors = pick("Support vectors", VECTORS, read, digits)
    print(f"The chosen network learns {count_values(networks[0]['width'])} values")
    if not final:
        print(f"The {scoring.KEPT_ASIDE} test pictures weren't used. --final does that")
        return
    best, choices = zip(networks, vectors, strict=True)
    result = make_result(best, choices, read_marked, pictures, digits)
    scoring.save(result, scoring.RESULT)
    print(scoring.show(scoring.RESULT, scoring.DRAWING))


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Train a network to read digits.")
    parser.add_argument(
        "--final", action="store_true", help="also do the final test, only once"
    )
    options = parser.parse_args(arguments)
    begin = time.perf_counter()
    try:
        # One processor core, so that the number of cores can't change a score.
        with threadpool_limits(1):
            run(options.final)
    except (CannotLearn, CannotScore) as problem:
        sys.exit(f"Stopped: {problem}")
    print(f"It took {time.perf_counter() - begin:.0f} seconds")


if __name__ == "__main__":
    main()
