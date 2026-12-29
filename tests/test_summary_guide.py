"""Run the two documented summary examples without GitHub or a real log."""

import json
import os
import re
import shutil
import subprocess

import pytest
from conftest import guide_part

pytestmark = pytest.mark.skipif(not shutil.which("jq"), reason="needs jq")

STUBS = """
gh() {
  [ "$1" = api ] && [ "$2" = --paginate ] || return 2
  case "$3" in
    */issues?*) echo '[1]'; echo '[2]' ;;
    */pulls?*) echo '[3]'
      case "$3" in
        */bad/*) return 1 ;;
        *) [ "$FAIL" = yes ] && return 1 ;;
      esac
      echo '[4]' ;;
    *) return 2 ;;
  esac
}
factory() {
  case "$*" in
    projects) printf 'me/bad, priority 1\\nme/good, priority 2\\n' ;;
    summary|"summary --projects") cat ;;
    *) return 2 ;;
  esac
}
"""


def example(root, index, fail="no"):
    blocks = re.findall(r"```sh\n(.*?)```", guide_part("summary"), re.S)
    result = subprocess.run(
        ["sh", "-c", STUBS + blocks[index]],
        cwd=root,
        env={"PATH": os.environ["PATH"], "TMPDIR": str(root), "FAIL": fail},
        text=True,
        capture_output=True,
    )
    assert not list(root.iterdir())
    return result


def test_single_summary_includes_later_pages(tmp_path):
    result = example(tmp_path, 0)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [1, 2, 3, 4]


def test_partial_pull_fetch_cannot_produce_a_summary(tmp_path):
    result = example(tmp_path, 0, fail="yes")
    assert result.returncode != 0 and not result.stdout


@pytest.mark.parametrize("fail", ["yes", "no"])
def test_missing_projects_stay_absent(tmp_path, fail):
    result = example(tmp_path, 1, fail)
    assert result.returncode == 0, result.stderr
    expected = {} if fail == "yes" else {"me/good": [1, 2, 3, 4]}
    assert json.loads(result.stdout) == expected
