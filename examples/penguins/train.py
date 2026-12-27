"""Compares models that guess the sex of a penguin, and tests one with --final."""

import argparse
import csv
import random
import sys
from collections.abc import Iterator
from statistics import mean

from rows import (
    FOREST,
    LINEAR,
    CannotTrain,
    Row,
    choose,
    compare,
    count_gaps,
    count_right,
    final_split,
    inputs,
    likely_range,
    mistakes,
    nest,
    read,
    share,
    split,
    with_sex,
    wrong_birds,
)
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

SIMPLEST = "simplest guess"
PARTS, REPEATS, SHUFFLES = 5, 10, 100


def make_model(name: str):
    if name == SIMPLEST:
        return DummyClassifier(strategy="most_frequent")
    # Each step learns only from the rows that the model learns from.
    fill = SimpleImputer(strategy="median")
    if name == LINEAR:
        return make_pipeline(fill, StandardScaler(), LogisticRegression())
    return make_pipeline(fill, RandomForestClassifier(300, random_state=0, n_jobs=1))


def guess(name: str, learn: list[Row], check: list[Row]) -> list[str]:
    model = make_model(name)
    model.fit([inputs(row) for row in learn], [row["sex"] for row in learn])
    return model.predict([inputs(row) for row in check]).tolist()


def cross_check(
    name: str, rows: list[Row], repeats: int
) -> Iterator[tuple[list[Row], list[str]]]:
    """The held-out rows and the guesses for them, for each split."""
    for repeat in range(repeats):
        for part in range(PARTS):
            learn, check = split(rows, PARTS, f"repeat {repeat}", part)
            yield check, guess(name, learn, check)


def spread(scores: list[float]) -> str:
    return f"{mean(scores):.3f}, from {min(scores):.3f} to {max(scores):.3f}"


def show_mistakes(rows: list[Row], guesses: list[str], times: int = 1) -> None:
    for (species, sex), (wrong, total) in mistakes(rows, guesses).items():
        birds = f" ({total // times} birds)" if times > 1 else ""
        print(f"  {species}, really {sex}: {wrong} of {total}{birds}")


def show_comparison(training: list[Row]) -> str:
    """Compare the models on the training part, and give the name of the winner."""
    print(f"\nShare of right answers in {PARTS * REPEATS} splits of the training part:")
    results, scores = {}, {}
    for name in (SIMPLEST, LINEAR, FOREST):
        results[name] = list(cross_check(name, training, REPEATS))
        scores[name] = [share(*result) for result in results[name]]
        print(f"  {name}: {spread(scores[name])}")
    for one, other in ((LINEAR, FOREST), (LINEAR, SIMPLEST), (FOREST, SIMPLEST)):
        better, equal = compare(scores[one], scores[other])
        worse = len(scores[one]) - better - equal
        print(f"  {one} against {other}: {better} better, {equal} equal, {worse} worse")
    winner = choose(scores[LINEAR], scores[FOREST])
    print(f"Winner by the rule: {winner}")
    print(f"\nWrong guesses of the {winner}. It guessed each bird {REPEATS} times:")
    checked = [row for rows, _ in results[winner] for row in rows]
    guesses = [one for _, some in results[winner] for one in some]
    show_mistakes(checked, guesses, REPEATS)
    birds = wrong_birds(checked, guesses).values()
    always = sum(times == REPEATS for times in birds)
    print(f"  Wrong at least once: {len(birds)} birds. Wrong every time: {always}")
    return winner


def show_luck(winner: str, training: list[Row]) -> None:
    """How well the winner does when there is nothing to learn."""
    scores = []
    for number in range(SHUFFLES):
        sexes = [row["sex"] for row in training]
        random.Random(number).shuffle(sexes)
        mixed = [row | {"sex": sex} for row, sex in zip(training, sexes, strict=True)]
        scores += [share(*result) for result in cross_check(winner, mixed, 1)]
    print(f"\nWith the answers shuffled {SHUFFLES} times, in {len(scores)} splits:")
    print(f"  {winner}: {spread(scores)}")


def show_final(winner: str, training: list[Row], test: list[Row]) -> None:
    guesses = guess(winner, training, test)
    low, high = likely_range(test, guesses)
    simplest = count_right(test, guess(SIMPLEST, training, test))
    print("\nFinal test, on the penguins that were kept aside:")
    print(f"  {winner}: {count_right(test, guesses)} of {len(test)} right", end="")
    print(f" ({share(test, guesses):.3f}, likely range {low:.3f} to {high:.3f})")
    print(f"  {SIMPLEST}: {simplest} of {len(test)} right ({simplest / len(test):.3f})")
    print(f"Wrong guesses of the {winner}:")
    show_mistakes(test, guesses)


def describe(rows: list[Row]) -> str:
    return f"{len(rows)} rows from {len(set(map(nest, rows)))} nests"


def run(final: bool) -> None:
    everything = read()
    rows, left_out = with_sex(everything)
    species = ", ".join(f"{name} {left_out[name]}" for name in sorted(left_out))
    training, test = final_split(rows)
    print(f"Rows in the clean table: {len(everything)}")
    print(f"Left out, because the sex is unknown: {left_out.total()} ({species})")
    print(f"Gaps in the measurements of the other rows: {count_gaps(rows)}")
    print(f"Training part: {describe(training)}")
    print(f"Test part, kept aside: {describe(test)}")
    winner = show_comparison(training)
    show_luck(winner, training)
    if final:
        show_final(winner, training, test)


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Guess the sex of a penguin.")
    parser.add_argument(
        "--final", action="store_true", help="also test the winner on the test part"
    )
    options = parser.parse_args(arguments)
    try:
        # One processor core, so that the number of cores can't change a score.
        with threadpool_limits(1):
            run(options.final)
    except (CannotTrain, OSError, UnicodeDecodeError, csv.Error) as problem:
        sys.exit(f"Stopped: {problem}")


if __name__ == "__main__":
    main()
