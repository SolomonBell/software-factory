"""Supervise a foreground queue command and restart interrupted work."""

import argparse
import os
import secrets
import signal
import subprocess
import time
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path

from software_factory import queue, runlog, runs, schedule
from software_factory.errors import FactoryError

INTERVAL = 180
MAX_SECONDS = 3 * 60 * 60
ENV = "FACTORY_SUPERVISED_RUN"
_delay = time.sleep


class Lost(FactoryError):
    """The worker must exit without releasing anyone else's claim."""


class Idle(Exception):
    """The command has not taken a task, or the queue already stopped."""


def _owned(entries, run, now):
    if not any(entry.run == run for entry in entries):
        raise Idle
    last = entries[-1]
    if last.run != run or queue.expired(last, now):
        raise Lost("run ownership lost or expired")
    if last.event == runlog.STOP:
        raise Idle


def heartbeat(root, run):
    """Renew inside the log's compare-and-retry loop. Never claim a task."""

    def pulse(entries):
        now = datetime.now(UTC)
        _owned(entries, run, now)
        return runlog.Entry(now, run, "heartbeat")

    try:
        runlog.append(root, pulse)
    except Idle:
        return False
    return True


def _pending(entries, run):
    """Only the last attempt of each project/task pair counts."""
    pending = set()
    for entry in entries:
        if entry.run != run:
            continue
        key = runlog.key(entry.project), entry.task
        if entry.event == runlog.START:
            pending.add(key)
        elif entry.event in runlog.RESULTS:
            pending.discard(key)
    return bool(pending)


def _kill(worker):
    # Do not release a claim while the old process group can still write.
    with suppress(ProcessLookupError):
        os.killpg(worker.pid, signal.SIGKILL)
    worker.wait()


def _attempt(root, command, run, seconds):
    worker = subprocess.Popen(
        command, cwd=root, env=os.environ | {ENV: run}, start_new_session=True
    )
    deadline = time.monotonic() + seconds
    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                _kill(worker)
                return 124
            try:
                code = worker.wait(timeout=min(remaining, INTERVAL))
            except subprocess.TimeoutExpired:
                if time.monotonic() < deadline:
                    heartbeat(root, run)
            else:
                # A coordinator can crash with children still alive.
                _kill(worker)
                return code
    except BaseException:
        _kill(worker)
        raise


def supervise(root, command, retries=2, seconds=MAX_SECONDS):
    """Restart only after work was claimed. The regular queue chooses each task."""
    if os.name != "posix":
        raise FactoryError("supervision requires POSIX process groups")
    if not command or not 0 <= retries <= 4 or not 0 < seconds <= MAX_SECONDS:
        raise FactoryError(
            "need a command, 0–4 retries and a deadline of 1–10800 seconds"
        )
    if "--now" in command:
        raise FactoryError("supervision requires normal schedule limits")
    if ENV in os.environ:
        raise FactoryError("nested supervision is not supported")
    for attempt in range(retries + 1):
        now = datetime.now(UTC)
        hours = schedule.load(root)
        if hours.night_start(now) is None:
            print("Stop: outside working hours")
            return 0
        run = queue.MANAGED + secrets.token_hex(16)
        entries = runlog.read(root)
        queue._check_other_runs(entries, run, now)
        code = _attempt(root, command, run, seconds)
        entries = runlog.read(root)
        if not any(e.run == run for e in entries):
            return code
        if entries[-1].run != run:
            raise Lost("another run took over")
        pending = _pending(entries, run)
        if entries[-1].event != runlog.STOP:
            runs._end(root, run, datetime.now(UTC))
        if code == 75:
            print("Deferred until the next scheduled run")
            return code
        if not pending:
            return code
        # An explicit coordinator stop includes pauses and exhausted attempts.
        if entries[-1].event == runlog.STOP:
            return code
        if attempt == retries:
            raise FactoryError("retry budget exhausted; next scheduled run can resume")
        delay = 30 * 2**attempt
        print(f"Interrupted run {run}. Retry in {delay}s.", flush=True)
        _delay(delay)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--pulse", metavar="RUN", help="renew an existing run after confirming progress"
    )
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--seconds", type=int, default=MAX_SECONDS)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command
    if command[:1] == ["--"]:
        command = command[1:]
    try:
        if args.pulse:
            if command or not heartbeat(args.root.resolve(), args.pulse):
                raise Lost("expected an active run and no command")
            return 0
        return supervise(args.root.resolve(), command, args.retries, args.seconds)
    except queue.Stop as stop:
        print(f"Stop: {stop}")
        return 0
    except (FactoryError, OSError) as error:
        parser.error(str(error))


def _terminate(signum, frame):
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _terminate)
    raise SystemExit(main())
