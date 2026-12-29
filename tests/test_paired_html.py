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


def test_one_attempt_stays_visible_at_the_study_limit():
    spec = SPEC | dict(repeats=5000, simulated=True)
    rows = trials(spec)
    for row in rows:
        if row["arm"] == "factory":
            row["outcome"] = "fail"
    rows[0]["outcome"] = "timeout"
    rows[1]["outcome"] = "pass"
    rows[2]["outcome"] = "error"

    report = paired.compare(spec, rows)
    html = paired.paired_html.page(report, simulated=True)
    assert "2 distinct tasks" in html
    assert "Pass rate</th><td>99.99%</td><td>0.01%</td>" in html
    assert "Passes</th><td>9,999</td><td>1</td>" in html
    assert "Failures</th><td>0</td><td>9,998</td>" in html
    assert "Timeouts</th><td>1</td><td>0</td>" in html
    assert "Errors</th><td>0</td><td>1</td>" in html


def test_single_timeout_distinguishes_otherwise_perfect_arms():
    spec = SPEC | dict(repeats=1250, simulated=True)
    rows = trials(spec)
    rows[0]["outcome"] = "timeout"
    html = paired.paired_html.page(paired.compare(spec, rows), simulated=True)
    assert "Pass rate</th><td>99.96%</td><td>100.00%</td>" in html
    assert "+0.04 percentage points" in html
