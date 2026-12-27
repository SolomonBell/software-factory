import subprocess
import time

import conftest
import pytest


def test_a_start_that_is_written_in_two_parts_is_understood(pipe):
    command = f"(printf started; sleep 0.2; echo; echo late) > '{pipe.path}'"
    with subprocess.Popen(command, shell=True):
        pipe.wait_for_start()
        assert pipe.rest() == "late\n"


@pytest.mark.parametrize("command", ["exit 1", ": > '{}'"])
def test_a_program_that_ends_without_a_start_fails_and_does_not_hang(
    pipe, monkeypatch, command
):
    monkeypatch.setattr(conftest, "PATIENCE", 0.2)
    subprocess.run(command.format(pipe.path), shell=True)
    with pytest.raises(AssertionError, match="no program wrote in the pipe"):
        pipe.wait_for_start()


def test_a_program_that_never_lets_go_fails_and_does_not_hang(pipe, monkeypatch):
    monkeypatch.setattr(conftest, "PATIENCE", 0.2)
    begin = time.monotonic()
    with pipe.path.open("w"), pytest.raises(AssertionError, match="still held"):
        pipe.rest()
    assert time.monotonic() - begin < 10
