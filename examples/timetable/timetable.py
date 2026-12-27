"""Plans a conference with as few time slots as possible, and says if that is proven.

In: rooms with seats, and up to 100 talks, each with a speaker, groups and seats.
Out: a list of slots. Two talks clash if they share the speaker or a group, and then
they can't be in one slot. If several plans are equally short, it gives the first one
that it finds, which is always the same one.

This is graph coloring (talks that clash can't have the same color) with a limit of
rooms for each color. Nobody knows a method that is exact and always fast. So the
program

1. makes a simple first plan,
2. works out a number of slots that no plan can beat, the bound,
3. searches for a plan with one slot fewer, until there is none or the steps are used
   up.

A step is one try to put a talk in a slot. Steps are counted, and not seconds, so every
computer gives the same answer. The steps can grow exponentially with the talks, which
is why they have a limit. One step takes time that grows with talks times slots. The
memory grows with talks times talks.
"""

import argparse
import sys
import tomllib
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

CONFERENCE = Path(__file__).parent / "conference.toml"
STEPS = 20_000
MOST_TALKS = 100


class CannotRead(Exception):
    """The file isn't a conference that the program understands."""


class Impossible(Exception):
    """No plan exists, however many slots it has."""


@dataclass(frozen=True)
class Talk:
    title: str
    speaker: str
    groups: tuple[str, ...]
    seats: int


@dataclass(frozen=True)
class Answer:
    plan: list[list[tuple[str, Talk]]]  # For each slot, the rooms with their talks.
    bound: int  # No plan has fewer slots than this.
    greedy: int  # The slots of the first plan.
    steps: int

    @property
    def proven(self) -> bool:
        return len(self.plan) == self.bound


# Reading the file


def read(path: Path) -> tuple[dict[str, int], list[Talk]]:
    """The seats of each room, and the talks."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as problem:
        raise CannotRead(f"{path} can't be read: {problem.strerror}") from None
    except UnicodeDecodeError:
        raise CannotRead(f"{path} is not a text in UTF-8") from None
    except (ValueError, RecursionError) as problem:
        raise CannotRead(f"{path} is not right TOML: {problem}") from None
    check_keys("the file", data, {"rooms", "talks"})
    rooms, talks = data["rooms"], data["talks"]
    if not isinstance(rooms, dict):
        raise CannotRead("rooms must be a part that starts with [rooms]")
    for name, seats in rooms.items():
        check_text("the name of a room", name)
        check_seats(f"room {name!r}", seats)
    if not isinstance(talks, list):
        raise CannotRead("each talk must be a part that starts with [[talks]]")
    if len(talks) > MOST_TALKS:
        raise CannotRead(f"{len(talks)} talks are too many, the limit is {MOST_TALKS}")
    talks = [read_talk(number, talk) for number, talk in enumerate(talks, 1)]
    check_names(talks)
    return rooms, talks


def read_talk(number: int, data: object) -> Talk:
    where = f"talk {number}"
    if not isinstance(data, dict):
        raise CannotRead(f"{where} must be a part that starts with [[talks]]")
    check_keys(where, data, {"title", "speaker", "groups", "seats"})
    check_text(f"the title of {where}", data["title"])
    where = f"talk {number}, {data['title']!r}"
    check_text(f"the speaker of {where}", data["speaker"])
    if not isinstance(data["groups"], list):
        raise CannotRead(f'the groups of {where} must be a list like ["painters"]')
    for group in data["groups"]:
        check_text(f"each group of {where}", group)
    check_seats(where, data["seats"])
    return Talk(data["title"], data["speaker"], tuple(data["groups"]), data["seats"])


def check_keys(where: str, data: dict, wanted: set[str]) -> None:
    problems = [f"missing: {key}" for key in sorted(wanted - data.keys())]
    problems += [f"unknown: {key!r}" for key in data if key not in wanted]
    if problems:
        raise CannotRead(f"{where} has something wrong: {'; '.join(problems)}")


def check_text(what: str, text: object) -> None:
    if not isinstance(text, str) or not text.strip() or not text.isprintable():
        raise CannotRead(f"{what} must be a text on one line, not {text!r}")


def check_seats(where: str, seats: object) -> None:
    # For Python, true is a whole number too.
    if not isinstance(seats, int) or isinstance(seats, bool) or seats < 1:
        raise CannotRead(
            f"the seats of {where} must be a whole number of at least 1, not {seats!r}"
        )


def check_names(talks: list[Talk]) -> None:
    titles = set()
    for talk in talks:
        if talk.title in titles:
            raise CannotRead(f"two talks have the title {talk.title!r}")
        titles.add(talk.title)
    check_spelling("speakers", (talk.speaker for talk in talks))
    check_spelling("groups", (group for talk in talks for group in talk.groups))


def check_spelling(what: str, names: Iterable[str]) -> None:
    """Two ways to write one name would hide a clash."""
    seen: dict[str, str] = {}
    for name in names:
        # A computer can save the letter é in two ways. This makes them the same.
        plain = unicodedata.normalize("NFKC", "".join(name.split())).casefold()
        if seen.setdefault(plain, name) != name:
            raise CannotRead(
                f"the {what} {seen[plain]!r} and {name!r} look like the same name. "
                "Write it in one way"
            )


# Planning. Talks are numbers here, in the order of the file. A set of talks is one
# whole number, in which bit 5 says if talk 5 is in it. So looking for clashes is fast.


class Conference:
    def __init__(self, rooms: dict[str, int], talks: list[Talk]) -> None:
        self.talks = talks
        # The largest first. Sorting keeps the order of the file for equal ones.
        self.rooms = sorted(rooms.items(), key=lambda room: -room[1])
        self.sizes = [size for _, size in self.rooms]
        self.seats = [talk.seats for talk in talks]
        self.clashes = [0] * len(talks)
        for one, other in combinations(range(len(talks)), 2):
            if clash(talks[one], talks[other]):
                self.clashes[one] |= 1 << other
                self.clashes[other] |= 1 << one

    def by_seats(self, slot: list[int]) -> list[int]:
        return sorted(slot, key=lambda talk: (-self.seats[talk], talk))

    def largest_that_fits(self, slot: list[int]) -> int:
        """How many seats one more talk in this slot may need. 0 if no room is left.

        The largest talk gets the largest room, the second largest the second, and so
        on. That is right because if any way to use the rooms works, this one does too:
        when a larger talk has a smaller room than another talk, the two can swap, and
        both still fit.

        For one more talk, the smallest talks move down by one room each, as long as
        they still fit. The room that this frees is the largest that can be free.
        """
        free = len(slot)
        if free >= len(self.sizes):
            return 0
        for talk in reversed(self.by_seats(slot)):
            if self.seats[talk] > self.sizes[free]:
                break
            free -= 1
        return self.sizes[free]

    def with_rooms(self, slot: list[int]) -> list[tuple[str, Talk]]:
        pairs = zip(self.rooms, self.by_seats(slot), strict=False)
        return [(name, self.talks[talk]) for (name, _), talk in pairs]


def clash(one: Talk, other: Talk) -> bool:
    return one.speaker == other.speaker or not set(one.groups).isdisjoint(other.groups)


def solve(rooms: dict[str, int], talks: list[Talk], steps: int = STEPS) -> Answer:
    check_possible(rooms, talks)
    conference = Conference(rooms, talks)
    best = first_plan(conference)
    greedy, bound, used = len(best), lower_bound(conference), 0
    while len(best) > bound:
        shorter, more, finished = search(conference, len(best) - 1, steps - used)
        used += more
        if shorter is not None:
            best = shorter
        elif finished:
            bound = len(best)  # Nothing shorter exists.
        else:
            break
    plan = [conference.with_rooms(slot) for slot in best]
    return Answer(plan, bound, greedy, used)


def check_possible(rooms: dict[str, int], talks: list[Talk]) -> None:
    """If each talk fits in some room, a slot for each talk is always a plan."""
    if talks and not rooms:
        raise Impossible("There is no room.")
    largest = max(rooms.values(), default=0)
    problems = [
        f"{talk.title!r} needs {talk.seats} seats, but the largest room has {largest}."
        for talk in talks
        if talk.seats > largest
    ]
    if problems:
        raise Impossible("\n".join(problems))


def first_plan(conference: Conference) -> list[list[int]]:
    """Each talk goes into the first slot that works, or else into a new one.

    This is quick, but often not the shortest plan. It is only where the search starts.
    """
    slots: list[list[int]] = []
    for talk, seats in enumerate(conference.seats):
        for slot in slots:
            if any(conference.clashes[talk] >> other & 1 for other in slot):
                continue
            if seats <= conference.largest_that_fits(slot):
                slot.append(talk)
                break
        else:
            slots.append([talk])
    return slots


def lower_bound(conference: Conference) -> int:
    """A number of slots that no plan can beat. The shortest plan may need more."""
    talks = range(len(conference.talks))
    needed = [clashing_together(conference, talk) for talk in talks]
    for seats in set(conference.seats):
        # Talks that need this much can only be in the rooms that have it.
        large = sum(other >= seats for other in conference.seats)
        rooms = sum(size >= seats for size in conference.sizes)
        needed.append(-(-large // rooms))  # Rounded up.
    return max(needed, default=0)


def clashing_together(conference: Conference, talk: int) -> int:
    """The size of a set of talks that all clash with each other, so each needs a slot.

    It may miss the largest set. Then the bound is lower than it could be, but true.
    """
    clashes, size, left = conference.clashes, 1, conference.clashes[talk]
    while left:
        # max takes the first of equal ones, so the order of the file decides.
        best = max(members(left), key=lambda one: (clashes[one] & left).bit_count())
        left &= clashes[best]
        size += 1
    return size


def members(talks: int) -> list[int]:
    """The talks in a set, in the order of the file."""
    return [talk for talk in range(talks.bit_length()) if talks >> talk & 1]


@dataclass
class Try:
    """A talk in the search, the slots that it hasn't tried yet, and where it is now."""

    talk: int
    slots: list[int]
    now: int | None = None


class Slots:
    """The slots of a plan that isn't finished."""

    def __init__(self, conference: Conference, limit: int) -> None:
        self.conference = conference
        self.limit = limit
        self.waiting = (1 << len(conference.talks)) - 1
        self.slots: list[list[int]] = []
        self.sets: list[int] = []  # The same as slots, but each one as a set.
        self.fits: list[int] = []  # What largest_that_fits says about each slot.

    def put(self, talk: int, slot: int) -> None:
        if slot == len(self.slots):
            self.slots.append([])
            self.sets.append(0)
            self.fits.append(0)
        self.slots[slot].append(talk)
        self.changed(talk, slot)

    def take_back(self, talk: int, slot: int) -> None:
        """Only for the talk that was put in last."""
        self.slots[slot].pop()
        self.changed(talk, slot)
        if not self.slots[slot]:
            del self.slots[slot], self.sets[slot], self.fits[slot]

    def changed(self, talk: int, slot: int) -> None:
        self.waiting ^= 1 << talk
        self.sets[slot] ^= 1 << talk
        self.fits[slot] = self.conference.largest_that_fits(self.slots[slot])

    def that_work(self, talk: int) -> list[int]:
        """The slots that have a place for this talk.

        A slot that is too full now stays so when more talks come in. So leaving it out
        never loses a plan. All unused slots are alike, so only the first one is tried.
        """
        clashes, seats = self.conference.clashes[talk], self.conference.seats[talk]
        both = enumerate(zip(self.sets, self.fits, strict=True))
        found = [
            slot for slot, (inside, fits) in both
            if seats <= fits and not clashes & inside
        ]  # fmt: skip
        if len(self.slots) < self.limit:
            found.append(len(self.slots))
        return found

    def hardest(self) -> Try:
        """The waiting talk with the fewest slots, so that a dead end shows early."""
        best, order = None, None
        for talk in members(self.waiting):
            slots = self.that_work(talk)
            if not slots:
                return Try(talk, slots)
            clashes = (self.conference.clashes[talk] & self.waiting).bit_count()
            # Every talk has the same number of unused slots, so counting one is enough.
            new = (len(slots), -clashes, -self.conference.seats[talk])
            if order is None or new < order:
                best, order = Try(talk, slots), new
        return best


def search(
    conference: Conference, limit: int, steps: int
) -> tuple[list[list[int]] | None, int, bool]:
    """A plan with at most `limit` slots, the steps, and if the search came to its end.

    It puts in one talk after another. When a talk has no slot left, it goes back and
    moves the talk before it. If it comes back to the start, no such plan exists.
    """
    state, used = Slots(conference, limit), 0
    path: list[Try] = []  # In place of a function that calls itself.
    while state.waiting:
        path.append(state.hardest())
        while True:
            last = path[-1]
            if last.now is not None:
                state.take_back(last.talk, last.now)
                last.now = None
            if last.slots:
                break
            path.pop()
            if not path:
                return None, used, True
        if used == steps:
            return None, used, False
        used += 1
        last.now = last.slots.pop(0)
        state.put(last.talk, last.now)
    return state.slots, used, True


# What a person sees


def show(answer: Answer, rooms: dict[str, int], steps: int) -> str:
    lines = []
    talks = [talk for slot in answer.plan for _, talk in slot]
    room_width = max(map(len, rooms), default=0)
    title_width = max((len(talk.title) for talk in talks), default=0)
    speaker_width = max((len(talk.speaker) for talk in talks), default=0)
    for number, slot in enumerate(answer.plan, 1):
        lines.append(f"Slot {number}")
        for room, talk in slot:
            line = (
                f"  {room:<{room_width}}  {talk.title:<{title_width}}  "
                f"{talk.speaker:<{speaker_width}}  "
                f"{talk.seats:>3} of {rooms[room]:>3} seats  {', '.join(talk.groups)}"
            )
            lines.append(line.rstrip())
        lines.append("")
    slots = len(answer.plan)
    lines += [
        f"Slots in this plan         {slots:>6}",
        f"Slots in the first plan    {answer.greedy:>6}",
        f"No plan can have fewer than{answer.bound:>6}",
        f"Steps of the search        {answer.steps:>6}",
        "",
    ]
    if answer.proven:
        lines.append(f"Proven: no plan with fewer than {slots} slots exists.")
    else:
        lines.append(
            f"Not proven: the search stopped at its limit of {steps} steps. A shorter "
            f"plan may exist, but none with fewer than {answer.bound} slots."
        )
    return "\n".join(lines)


def whole_number(text: str) -> int:
    number = int(text)
    if number < 0:
        raise ValueError
    return number


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Plan a conference with as few time slots as possible."
    )
    parser.add_argument(
        "file", type=Path, nargs="?", default=CONFERENCE, metavar="FILE",
        help="the rooms and talks (default: the made-up conference)",
    )  # fmt: skip
    parser.add_argument(
        "--steps", type=whole_number, default=STEPS, metavar="N",
        help=f"stop the search after so many steps (default: {STEPS})",
    )  # fmt: skip
    options = parser.parse_args(arguments)
    try:
        rooms, talks = read(options.file)
        print(show(solve(rooms, talks, options.steps), rooms, options.steps))
    except CannotRead as problem:
        sys.exit(f"Stopped: {problem}")
    except Impossible as reason:
        print(f"No plan is possible:\n{reason}")


if __name__ == "__main__":
    main()
