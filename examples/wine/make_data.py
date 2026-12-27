"""Writes the wines that come with scikit-learn to two files, without a download.

Each line is one wine: 12 lab measurements, then its alcohol in percent.
"""

from pathlib import Path

import numpy
from sklearn.datasets import load_wine
from sklearn.model_selection import train_test_split

DATA = Path(__file__).parent / "data"
KEPT_ASIDE = 38  # For the final test only.


def main() -> None:
    measurements, grower = load_wine(return_X_y=True)
    # Alcohol is the first column. As the number to predict, it goes last.
    rows = numpy.roll(measurements, -1, axis=1)
    # The wines are sorted by grower. So they are shuffled, and each grower has about
    # the same share in both files.
    learn, kept = train_test_split(
        rows, test_size=KEPT_ASIDE, random_state=0, stratify=grower
    )
    DATA.mkdir(exist_ok=True)
    for name, part in (("train.csv", learn), ("test.csv", kept)):
        with (DATA / name).open("w", encoding="utf-8", newline="\n") as file:
            numpy.savetxt(file, part, fmt="%g", delimiter=",")
        print(f"wrote {len(part)} wines to {DATA / name}")


if __name__ == "__main__":
    main()
