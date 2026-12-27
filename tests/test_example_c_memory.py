"""Checks the example in examples/c-memory. Without a C compiler, some tests skip."""

import hashlib
import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
HERE = ROOT / "examples" / "c-memory"
OPTIONS = ["-g", "-O1", "-U_FORTIFY_SOURCE", "-Wall", "-Wextra"]
CHECKED = "-fsanitize=address,undefined"
VALGRIND = ["valgrind", "--leak-check=full", "--error-exitcode=9"]
CHECKSUMS = {
    "cJSON.c": "a2470214ebeeb3ba196b0d221b77357348603f769343e1ae5be06a6630fa7169",
    "cJSON.h": "f1a5e0b21e357eb3abc1de9b2c494410156fe4de323aadb7221fb45b413bcbdc",
    "LICENSE": "a36dda207c36db5818729c54e7ad4e8b0c6fba847491ba64f372c1a2037b6d5c",
}
# Every limit in check.c, and the exact result of the repaired version.
LIMITS = {
    "": "",
    '"': '"',
    '"abc': '"abc',
    '{"a": "b': '{"a":"b',
    '"\\': '"\\',
    '"abc\\': '"abc\\',
    '"abc\\\\': '"abc\\\\',
    '"abc\\"': '"abc\\"',
    "\\": "\\",
    "1 \\": "1\\",
    "/": "/",
    "1 /": "1/",
    '"a" /': '"a"/',
    "//": "",
    "1 // abc": "1",
    "1 // abc\\x0a": "1",
    "/*": "",
    "/* ": "",
    "/* a": "",
    "/* a *": "",
    "/* a */": "",
    "1 /*": "1",
    "1 /* a *": "1",
    "/*/": "",
    "/**": "",
    "/**/": "",
}
GOOD = {
    ' { "a" : 1 }\t\r\n': '{"a":1}',
    "1 // one\n, 2": "1,2",
    "[1, /* a\nb */ 2]": "[1,2]",
    '"a \\" b" , 1': '"a \\" b",1',
    '"a \\\\" , 1': '"a \\\\",1',
    '"// a", "/* b */"': '"// a","/* b */"',
    '"é ü" , é': '"\\xc3\\xa9 \\xc3\\xbc",\\xc3\\xa9',
    "1 / 2 * 3": "1/2*3",
}


def run(*command):
    env = os.environ | {
        "ASAN_OPTIONS": "symbolize=1",
        "UBSAN_OPTIONS": "halt_on_error=1",
    }
    if "apart" in command:
        env["ASAN_OPTIONS"] = "symbolize=0"  # Many bad texts would take too long.
    return subprocess.run(
        command, env=env, capture_output=True, text=True, errors="replace", timeout=60
    )


def find_compiler(folder):
    """A compiler whose programs run with the address check. A name isn't enough."""
    source, program = folder / "tiny.c", folder / "tiny"
    source.write_text("int main(void) { return 0; }\n", encoding="utf-8")
    for name in ("gcc", "clang", "cc"):
        path = shutil.which(name)
        if path is None:
            continue
        if run(path, CHECKED, str(source), "-o", str(program)).returncode == 0:
            if run(str(program)).returncode == 0:
                return path
    pytest.skip("no C compiler with the address check was found")


def repair(folder):
    """A repaired copy of cJSON.c. The one in examples stays as it is."""
    shutil.copy(HERE / "cJSON.c", folder)
    command = ["git", "apply", "-p0", str(HERE / "minify.patch")]
    env = os.environ | {"GIT_CEILING_DIRECTORIES": str(folder.parent)}
    subprocess.run(command, cwd=folder, env=env, check=True, capture_output=True)
    return folder / "cJSON.c"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The check with the old and the repaired version, with and without -fsanitize."""
    folder = tmp_path_factory.mktemp("c-memory")
    compiler = find_compiler(folder)
    sources = {"old": HERE / "cJSON.c", "new": repair(folder)}
    running = []
    for name, source in sources.items():
        for ending, more in (("", [CHECKED]), ("-plain", [])):
            files = ["-I", str(HERE), str(HERE / "check.c"), str(source), "-lm"]
            command = [compiler, *OPTIONS, *more, *files]
            command += ["-o", str(folder / (name + ending))]
            running.append(subprocess.Popen(command, stderr=subprocess.PIPE, text=True))
    for one in running:
        assert one.communicate(timeout=60)[1] == ""  # Not even a warning.
        assert one.returncode == 0
    names = ("old", "new", "old-plain", "new-plain")
    return {name: str(folder / name) for name in names}


def results(text):
    lines = text.splitlines()
    assert lines[-1].endswith("texts tried")
    return lines[:-1]


@pytest.mark.parametrize("text", ['"', '"\\', "/*"])
def test_each_way_in_is_a_mistake_only_in_the_old_version(built, text):
    old = run(built["old"], "text", text)
    assert old.returncode != 0
    assert "AddressSanitizer: heap-buffer-overflow" in old.stderr
    assert re.search(r"#0 .* in cJSON_Minify ", old.stderr)
    new = run(built["new"], "text", text)
    assert (new.returncode, new.stderr) == (0, "")
    assert new.stdout == f"[{text}] -> [{LIMITS[text]}]\n"


def test_valgrind_sees_it_too_and_nothing_after_the_repair(built):
    if shutil.which("valgrind") is None:
        pytest.skip("Valgrind was not found")
    with ThreadPoolExecutor() as pool:  # Both at once, because it is slow to start.
        bad = pool.submit(run, *VALGRIND, built["old-plain"], "text", '"')
        good = pool.submit(run, *VALGRIND, built["new-plain"], "limits")
    old, new = bad.result(), good.result()
    assert old.returncode == 9
    assert "Invalid read of size 1" in old.stderr
    assert "cJSON_Minify" in old.stderr
    assert new.returncode == 0
    assert "ERROR SUMMARY: 0 errors" in new.stderr
    assert "no leaks are possible" in new.stderr
    assert len(results(new.stdout)) == len(LIMITS)


def test_every_limit_has_the_right_result(built):
    found = run(built["new"], "limits")
    assert (found.returncode, found.stderr) == (0, "")
    expected = [f"[{text}] -> [{result}]" for text, result in LIMITS.items()]
    assert results(found.stdout) == expected


@pytest.mark.parametrize("version", ["old", "new"])
def test_good_texts_have_the_same_right_result_in_both(built, version):
    for text, result in GOOD.items():
        found = run(built[version], "text", text)
        assert (found.returncode, found.stderr) == (0, "")
        assert found.stdout.endswith(f" -> [{result}]\n")


@pytest.mark.parametrize("texts", [("every", "2"), ("random", "224", "100")])
def test_what_the_old_version_handled_rightly_stays_the_same(built, texts):
    old, new = (
        results(run(built[version], "apart", *texts).stdout)
        for version in ("old", "new")
    )
    assert len(old) == len(new) == {"every": 1 + 7 + 7 * 7, "random": 100}[texts[0]]
    pairs = list(zip(old, new, strict=True))
    handled = [pair for pair in pairs if not pair[0].endswith("-> not handled")]
    assert all(before == after for before, after in handled)
    # Enough of both kinds, so that this compares something.
    assert len(handled) > len(old) / 3
    assert len(handled) < len(old)
    assert not [line for line in new if line.endswith("-> not handled")]


def test_many_random_texts_give_no_message(built):
    found = run(built["new"], "random", "1", "100000")
    assert (found.returncode, found.stderr) == (0, "")
    assert found.stdout == "seed 1, 100000 texts tried\n"


def test_without_a_compiler_the_reason_is_told(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", "")
    with pytest.raises(pytest.skip.Exception, match="no C compiler"):
        find_compiler(tmp_path)


def test_the_original_files_are_unchanged():
    for name, expected in CHECKSUMS.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected


def test_the_patch_changes_only_the_one_function(tmp_path):
    def parts(path):
        """The file before, in and after cJSON_Minify."""
        before, start, rest = path.read_text(encoding="utf-8").partition(
            "CJSON_PUBLIC(void) cJSON_Minify(char *json)\n"
        )
        function, end, after = rest.partition("\n}\n")
        assert start and end
        return before, function, after

    old, new = parts(HERE / "cJSON.c"), parts(repair(tmp_path))
    assert (old[0], old[2]) == (new[0], new[2])
    assert old[1] != new[1]


def readme():
    return (HERE / "README.md").read_text(encoding="utf-8")


def test_the_readme_warns_and_says_where_the_files_are_from():
    text = " ".join(readme().replace("\n> ", "\n").split())
    warning = text.index("**Never use this old version in a real program.**")
    assert warning < text.index("## ")
    assert "The makers repaired the mistake long ago" in text
    assert "https://raw.githubusercontent.com/DaveGamble/cJSON/v1.7.10/" in text
    assert "MIT license" in text
    for name, checksum in CHECKSUMS.items():
        assert f"| `{name}` | `{checksum}` |" in text


def test_the_commands_in_the_readme_fit_the_files_and_the_tests():
    text = readme()
    builds = [line.split() for line in text.splitlines() if "gcc -g" in line]
    assert len(builds) == 4
    assert all(line[1 : 1 + len(OPTIONS)] == OPTIONS for line in builds)
    assert sum(CHECKED in line for line in builds) == 2
    assert text.count(" ".join(VALGRIND)) == 2
    for name in re.findall(r"(?<!:)examples/c-memory/([\w.]+)", text):
        assert (HERE / name).is_file()
    # The texts in check.c are the ones that are counted there.
    assert f"tries all {len(LIMITS)} texts" in text


def test_the_example_is_linked():
    main = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "(examples/c-memory/README.md)" in main
    guide = (ROOT / "docs" / "using-it.md").read_text(encoding="utf-8")
    assert "(../examples/c-memory)" in guide
