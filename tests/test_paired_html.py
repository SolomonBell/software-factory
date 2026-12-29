import json

import pytest
from test_paired import SPEC, trials

from software_factory import paired


def render(root, spec, rows, *flags):
    study = root / "study.json"
    data = root / "saved.jsonl"
    study.write_text(json.dumps(spec))
    data.write_text("\n".join(map(json.dumps, rows)))
    paired.main([str(study), str(data), "--html", *flags])


@pytest.mark.parametrize(
    "marker", [{"simulated": True}, {"model": "fixture"}, {"study": "synthetic"}]
)
def test_private_offline_view(tmp_path, capsys, marker):
    secret = "<script>alert('private-marker')</script>"
    spec = (
        SPEC
        | dict(study=secret, model=secret, tasks={secret: "private-marker", "b": "2"})
        | marker
    )
    rows = trials(spec)
    rows[0].update(outcome="fail", tokens=None, prompt=secret)
    render(tmp_path, spec, rows)
    html = capsys.readouterr().out
    assert "Simulated results" in html and "2 distinct tasks" in html
    assert "<strong>1</strong>Wins" in html and "<strong>1</strong>Ties" in html
    assert "<strong>0</strong>Losses" in html
    assert "1 / 2" in html and "<td>Unknown</td>" in html
    assert "+50.00 percentage points" in html and "1.0000" in html
    assert all(x not in html for x in ("private-marker", "<script", "https:", "http:"))
    assert "default-src 'none'" in html


def test_no_discordant_pairs_and_legacy_status(tmp_path, capsys):
    rows = trials()
    for row in rows:
        del row["plan_id"]
    render(tmp_path, SPEC, rows, "--legacy")
    html = capsys.readouterr().out
    assert "Unavailable (all tasks tied)" in html
    assert "Legacy assignment unverified" in html
    assert "Origin unverified" in html


@pytest.mark.parametrize("flags", [[], ["--remaining"]])
def test_reject_incomplete_study_before_rendering(tmp_path, capsys, flags):
    with pytest.raises(SystemExit):
        render(tmp_path, SPEC, trials()[:-1], *flags)
    assert not capsys.readouterr().out
