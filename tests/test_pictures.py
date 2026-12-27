import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import commit

from software_factory import pictures
from software_factory.cli import main
from software_factory.git import GitError
from software_factory.pictures import PNG, PictureError, publish


@pytest.fixture
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp("pictures")


def picture(folder, name, content=b"one"):
    path = folder / name
    path.write_bytes(PNG + content)
    return path


def online_file(root, link):
    """What GitHub has at the version and path that a link names."""
    found = re.search(
        r"\(https://github\.com/ada/app/raw/([0-9a-f]{40})/([^)]+)\)", link
    )
    github = git_text(root, "remote", "get-url", "origin").decode().strip()
    return git_text(github, "show", f"{found[1]}:{found[2]}")


def git_text(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, stdout=-1).stdout


def test_each_picture_gets_a_title_and_a_link_that_works(online, folder):
    # A name and content like these are changed by git unless it is told not to.
    commit(online, ".gitattributes", "*.png text\n")
    first = picture(folder, "result-phone.png", b"a\r\nb\xff")
    text = publish(
        online, "ada/app", 7, [first, picture(folder, "result-computer.png")]
    )
    parts = text.split("\n\n")
    assert parts[0::2] == ["**Result phone**", "**Result computer**"]
    assert parts[1].startswith("![Result phone](https://github.com/ada/app/raw/")
    assert online_file(online, parts[1]) == PNG + b"a\r\nb\xff"
    assert online_file(online, parts[3]) == PNG + b"one"


def test_new_pictures_replace_the_old_ones_but_old_links_still_work(online, folder):
    other = publish(online, "ada/app", 8, [picture(folder, "b.png")])
    old = publish(
        online, "ada/app", 7, [picture(folder, "a.png"), picture(folder, "c.png")]
    )
    new = publish(online, "ada/app", 7, [picture(folder, "a.png", b"two")])
    assert online_file(online, new) == PNG + b"two"
    assert online_file(online, old.split("\n\n")[1]) == PNG + b"one"
    assert online_file(online, other) == PNG + b"one"
    github = git_text(online, "remote", "get-url", "origin").decode().strip()
    names = git_text(github, "ls-tree", "-r", "--name-only", pictures.REF).split()
    assert names == [b"7/a.png", b"8/b.png", b"vercel.json"]


def test_other_tasks_keep_their_pictures_from_any_folder(online, folder):
    first = publish(online, "ada/app", 1, [picture(folder, "a.png")])
    commit(online, "src/work.txt", "saved\n")
    second = publish(online / "src", "ada/app", 2, [picture(folder, "a.png")])
    newest = re.search("[0-9a-f]{40}", second)[0]
    again = re.sub("[0-9a-f]{40}", newest, first)
    assert online_file(online, again) == PNG + b"one"


def test_the_work_in_progress_is_left_alone(online, folder):
    commit(online, "work.txt", "saved\n")
    (online / "work.txt").write_text("not saved\n")
    before = git_text(online, "status", "--porcelain", "--branch")
    publish(online, "ada/app", 7, [picture(folder, "a.png")])
    assert git_text(online, "status", "--porcelain", "--branch") == before


def test_two_tasks_publishing_at_once_both_count(online, folder, monkeypatch):
    real, seen = pictures._other_folders, []
    file = picture(folder, "a.png")
    publish(online, "ada/app", 1, [file])

    def slow(root, parent, number):
        found = real(root, parent, number)
        if not seen:
            seen.append(publish(root, "ada/app", 8, [file]) if number != 8 else None)
        return found

    monkeypatch.setattr(pictures, "_other_folders", slow)
    text = publish(online, "ada/app", 7, [file])
    assert online_file(online, text) == PNG + b"one"
    assert online_file(online, text.replace("/7/", "/8/")) == PNG + b"one"


def test_publishing_gives_up_if_others_are_always_faster(online, folder, monkeypatch):
    real, tries = pictures._other_folders, []
    file = picture(folder, "a.png")
    publish(online, "ada/app", 1, [file])

    def always_late(root, parent, number):
        found = real(root, parent, number)
        if number == 7:
            tries.append(publish(root, "ada/app", 8, [file]))
        return found

    monkeypatch.setattr(pictures, "_other_folders", always_late)
    with pytest.raises(PictureError, match="kept changing, so no picture was added"):
        publish(online, "ada/app", 7, [file])
    assert len(tries) == pictures.TRIES


def test_many_runs_in_one_folder_at_once_all_count(online, folder):
    file = picture(folder, "a.png")
    with ThreadPoolExecutor() as pool:
        texts = list(
            pool.map(lambda n: publish(online, "ada/app", n, [file]), range(1, 5))
        )
    assert [online_file(online, text) for text in texts] == [PNG + b"one"] * 4


def test_a_push_that_fails_for_another_reason_is_reported(online, folder):
    git_text(online, "remote", "set-url", "--push", "origin", str(folder / "gone"))
    with pytest.raises(GitError):
        publish(online, "ada/app", 7, [picture(folder, "a.png")])


@pytest.mark.parametrize(
    ("name", "content", "problem"),
    [
        ("My picture.png", PNG, "use only small letters"),
        ("notes.txt", PNG, "use only small letters"),
        ("fake.png", b"<svg>", "not a PNG picture"),
        ("huge.png", PNG + b"0" * pictures.MAX_BYTES, "larger than 5 MB"),
        ("missing.png", None, "no such file"),
    ],
)
def test_files_that_are_no_usable_pictures_are_refused(
    online, folder, name, content, problem
):
    if content is not None:
        (folder / name).write_bytes(content)
    good = picture(folder, "good.png")
    with pytest.raises(PictureError, match=problem):
        publish(online, "ada/app", 7, [good, folder / name])
    assert git_text(online, "ls-remote", "origin") == b""


def test_two_pictures_with_one_name_are_refused(online, folder):
    (folder / "sub").mkdir()
    files = [picture(folder, "a.png"), picture(folder / "sub", "a.png")]
    with pytest.raises(PictureError, match="two pictures have this name"):
        publish(online, "ada/app", 7, files)


def test_the_command(online, folder, capsys, monkeypatch):
    monkeypatch.chdir(folder)  # File names count from here, not from the project.
    picture(folder, "a.png")
    assert main(["pictures", "ada/app", "7", "a.png", "--root", str(online)]) == 0
    assert online_file(online, capsys.readouterr().out) == PNG + b"one"
    assert main(["pictures", "ada/app", "7", "b.png", "--root", str(online)]) == 1
    assert "error: b.png: no such file" in capsys.readouterr().err


def test_the_repo_must_have_an_owner(online, folder):
    with pytest.raises(PictureError, match="write the repo as OWNER/REPO"):
        publish(online, "app", 7, [picture(folder, "a.png")])
