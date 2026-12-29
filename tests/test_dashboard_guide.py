"""Exercise the dashboard guide with local commands and real jq."""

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
  case "$*" in
    "api --paginate "*state=all*) echo '[1]' ;;
    *) return 2 ;;
  esac
  case "$3" in */bad/*) return 1 ;; esac
  [ "$FAIL" = yes ] && return 1
  echo '[2]'
}
factory() {
  case "$1" in
    projects) echo 'me/bad, priority 1'; echo 'me/good, priority 2' ;;
    dashboard)
      shift
      if [ "$1" = --projects ]; then shift; fi
      [ "$1" = --pulls ] && [ "$3" = --out ] && cat "$2" > "$4" ;;
    *) return 2 ;;
  esac
}
"""


@pytest.mark.parametrize("multiple", [False, True])
@pytest.mark.parametrize("fail", ["no", "yes"])
def test_dashboard_export_cleanup(tmp_path, multiple, fail):
    blocks = re.findall(r"```sh\n(.*?)```", guide_part("dashboard"), re.S)
    single, projects = [block for block in blocks if "gh api --paginate" in block]
    block = projects if multiple else single
    assert "/tmp/dashboard" not in block
    result = subprocess.run(
        ["sh", "-c", STUBS + block],
        cwd=tmp_path,
        env={"PATH": os.environ["PATH"], "TMPDIR": str(tmp_path), "FAIL": fail},
        text=True,
        capture_output=True,
    )
    if fail == "yes" and not multiple:
        assert result.returncode != 0 and not list(tmp_path.iterdir())
        return
    assert result.returncode == 0, result.stderr
    page = tmp_path / "page.html"
    assert list(tmp_path.iterdir()) == [page]
    expected = {} if fail == "yes" else {"me/good": [1, 2]}
    assert json.loads(page.read_text()) == (expected if multiple else [1, 2])
    if multiple:
        assert "me/bad" in result.stderr
