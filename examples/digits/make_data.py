"""Writes the digits that come with scikit-learn to two files, without a download.

Each line is one image: 64 numbers from 0 (empty) to 16 (full of ink), then the digit.
"""

from pathlib import Path

import numpy
from sklearn.datasets import load_digits

DATA = Path(__file__).parent / "data"
KEPT_ASIDE = 360  # The last images, for the final test only.


def main() -> None:
    images, digits = load_digits(return_X_y=True)
    # In their own order. Neighboring images were probably written by the same person,
    # and shuffling would put more of them on both sides.
    rows = numpy.column_stack([images, digits]).astype(int)
    DATA.mkdir(exist_ok=True)
    for name, part in (
        ("train.csv", rows[:-KEPT_ASIDE]),
        ("test.csv", rows[-KEPT_ASIDE:]),
    ):
        with (DATA / name).open("w", encoding="utf-8", newline="\n") as file:
            numpy.savetxt(file, part, fmt="%d", delimiter=",")
        print(f"wrote {len(part)} images to {DATA / name}")


if __name__ == "__main__":
    main()
