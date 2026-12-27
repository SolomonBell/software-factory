"""A small neural network for pictures of 8 by 8 dots, by hand and with numpy only.

A picture goes through two layers of small filters. Then the largest value of each 2 by
2 square is kept, and two ordinary layers turn those into ten values, one for each
digit. The largest one is the answer.
"""

from collections.abc import Iterable, Iterator

import numpy
from numpy import ndarray

SIDE = 8
UNITS = 64
DIGITS = 10
BATCH = 32
ROUNDS = 20
SHIFTS = [(down, right) for down in range(3) for right in range(3)]

# Weights and biases of the four layers, in turns.
Values = list[ndarray]


class CannotLearn(Exception):
    """The training went wrong, or a check of the network failed."""


def start(width: int, chance: numpy.random.Generator, kind=numpy.float32) -> Values:
    """Random weights, small enough that no layer makes its input much larger."""
    kept = (SIDE // 2) ** 2 * 2 * width
    layers = [(9, width), (9 * width, 2 * width), (kept, UNITS), (UNITS, DIGITS)]
    values = []
    for inputs, outputs in layers:
        weights = chance.normal(size=(inputs, outputs)) * numpy.sqrt(2 / inputs)
        values += [weights.astype(kind), numpy.zeros(outputs, kind)]
    return values


def size(values: Values) -> int:
    return sum(each.size for each in values)


def windows(layer: ndarray) -> ndarray:
    """For each dot, the 3 by 3 dots around it next to each other. Outside is 0."""
    count, high, wide, depth = layer.shape
    framed = numpy.zeros((count, high + 2, wide + 2, depth), layer.dtype)
    framed[:, 1:-1, 1:-1] = layer
    copies = [
        framed[:, down : down + high, right : right + wide] for down, right in SHIFTS
    ]
    return numpy.concatenate(copies, axis=3)


def windows_back(gradient: ndarray) -> ndarray:
    """The way back: each dot gets the sum of its nine places in windows()."""
    count, high, wide, depth = gradient.shape
    depth //= 9
    framed = numpy.zeros((count, high + 2, wide + 2, depth), gradient.dtype)
    for number, (down, right) in enumerate(SHIFTS):
        part = gradient[..., number * depth : (number + 1) * depth]
        framed[:, down : down + high, right : right + wide] += part
    return framed[:, 1:-1, 1:-1]


def squares(layer: ndarray) -> ndarray:
    """The same values, with each 2 by 2 square on the axes 2 and 4."""
    count, high, wide, depth = layer.shape
    return layer.reshape(count, high // 2, 2, wide // 2, 2, depth)


def forward(values: Values, pictures: ndarray) -> tuple[ndarray, list[ndarray]]:
    """The ten raw values of each picture, and what the way back needs."""
    weights1, bias1, weights2, bias2, weights3, bias3, weights4, bias4 = values
    seen1 = windows(pictures.reshape(-1, SIDE, SIDE, 1))
    layer1 = numpy.maximum(seen1 @ weights1 + bias1, 0)
    seen2 = windows(layer1)
    layer2 = numpy.maximum(seen2 @ weights2 + bias2, 0)
    largest = squares(layer2).max(axis=(2, 4))
    flat = largest.reshape(len(pictures), -1)
    layer3 = numpy.maximum(flat @ weights3 + bias3, 0)
    return layer3 @ weights4 + bias4, [seen1, layer1, seen2, layer2, flat, layer3]


def error(raw: ndarray, digits: ndarray) -> tuple[float, ndarray]:
    """Softmax and cross entropy in one: the average error, and its gradient."""
    # Without the largest value, exp() can't become too large.
    raw = raw - raw.max(axis=1, keepdims=True)
    sums = numpy.log(numpy.exp(raw).sum(axis=1, keepdims=True))
    logs = raw - sums
    rows = numpy.arange(len(digits))
    gradient = numpy.exp(logs)
    gradient[rows, digits] -= 1
    return float(-logs[rows, digits].mean()), gradient / len(digits)


def gradients(
    values: Values, pictures: ndarray, digits: ndarray
) -> tuple[float, Values]:
    """The error, and in which direction each value makes it larger."""
    raw, (seen1, layer1, seen2, layer2, flat, layer3) = forward(values, pictures)
    wrong, back = error(raw, digits)
    _, _, weights2, _, weights3, _, weights4, _ = values
    found = [layer3.T @ back, back.sum(axis=0)]
    back = (back @ weights4.T) * (layer3 > 0)
    found = [flat.T @ back, back.sum(axis=0), *found]
    back = back @ weights3.T
    # Only the largest value of a square had a say. Equal ones share the gradient.
    groups = squares(layer2)
    winners = groups == groups.max(axis=(2, 4), keepdims=True)
    shares = winners / winners.sum(axis=(2, 4), keepdims=True, dtype=back.dtype)
    count, high, _, wide, _, depth = groups.shape
    back = (shares * back.reshape(count, high, 1, wide, 1, depth)).reshape(layer2.shape)
    back = back * (layer2 > 0)
    found = [*filter_gradients(seen2, back), *found]
    back = windows_back(back @ weights2.T) * (layer1 > 0)
    return wrong, [*filter_gradients(seen1, back), *found]


def filter_gradients(seen: ndarray, back: ndarray) -> Values:
    outputs = back.shape[-1]
    back = back.reshape(-1, outputs)
    return [seen.reshape(-1, seen.shape[-1]).T @ back, back.sum(axis=0)]


def batches(chance: numpy.random.Generator, count: int) -> Iterator[ndarray]:
    """Each round has a new order. Its last batch is left out if it isn't full."""
    for _ in range(ROUNDS):
        order = chance.permutation(count)
        for first in range(0, count - BATCH + 1, BATCH):
            yield order[first : first + BATCH]


def learn(
    values: Values,
    pictures: ndarray,
    digits: ndarray,
    steps: Iterable[ndarray],
    rate: float,
) -> None:
    """Change the values a little after each batch, with the method called Adam."""
    means = [numpy.zeros_like(each) for each in values]
    squared = [numpy.zeros_like(each) for each in values]
    for step, rows in enumerate(steps, 1):
        wrong, found = gradients(values, pictures[rows], digits[rows])
        if not numpy.isfinite(wrong):
            raise CannotLearn(f"the error in step {step} is not a number")
        for value, gradient, mean, square in zip(
            values, found, means, squared, strict=True
        ):
            mean += (1 - 0.9) * (gradient - mean)
            square += (1 - 0.999) * (gradient * gradient - square)
            ahead = mean / (1 - 0.9**step)
            value -= rate * ahead / (numpy.sqrt(square / (1 - 0.999**step)) + 1e-8)


def train(
    pictures: ndarray, digits: ndarray, width: int, rate: float, seed: int
) -> Values:
    chance = numpy.random.default_rng(seed)
    values = start(width, chance)
    learn(values, pictures, digits, batches(chance, len(digits)), rate)
    return values


def answers(values: Values, pictures: ndarray) -> ndarray:
    return forward(values, pictures)[0].argmax(axis=1)
