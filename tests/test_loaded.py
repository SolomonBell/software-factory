import os

import pytest

from software_factory import loaded

SITE = "https://app.test/"


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    return root


def write(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def paths(root, base=SITE):
    """The paths of the loaded files, when nothing is wrong."""
    found, problems = loaded.files(root, base)
    assert problems == []
    return [file.path for file in found]


@pytest.mark.parametrize(
    "html",
    [
        '<script src="a.x"></script>',
        '<link rel="stylesheet" href="a.x">',
        '<link rel="shortcut ICON" href="a.x">',
        '<link rel="apple-touch-icon" href="a.x">',
        '<link rel="mask-icon" href="a.x">',
        '<link rel="manifest" href="a.x">',
        '<link rel="preload" href="a.x">',
        '<link rel="modulepreload" href="a.x">',
        '<link rel="prefetch" href="a.x">',
        '<link rel="preload" as="image" imagesrcset="a.x 1x">',
        '<img src="a.x">',
        "<IMG SRC=a.x>",
        '<img src=" a.x ">',
        '<img srcset="a.x 1x, https://other.test/b.png 2x">',
        '<img srcset="https://other.test/b.png 1x, a.x 2x">',
        '<picture><source srcset="a.x"></picture>',
        '<video src="a.x"></video>',
        '<video poster="a.x"></video>',
        '<video><source src="a.x"></video>',
        '<audio src="a.x"></audio>',
        '<track src="a.x">',
        '<iframe src="a.x"></iframe>',
        '<embed src="a.x">',
        '<input type="image" src="a.x">',
        '<object data="a.x"></object>',
        '<svg><image href="a.x"/></svg>',
        '<svg><image xlink:href="a.x"/></svg>',
        '<svg><use href="a.x#shape"/></svg>',
        '<p style="background: url(&quot;a.x&quot;)">',
        "<style>p { background: url(a.x) }</style>",
        '<style>@import "a.x";</style>',
        '<script type="module">import "./a.x";</script>',
        '<script>import("./a.x");</script>',
        '<img src="/a.x">',
        '<img src="https://app.test/a.x">',
        '<img src=".\\a.x">',
    ],
)
def test_each_kind_of_link_in_a_page(project, html):
    write(project, {"index.html": html, "a.x": ""})
    assert paths(project) == ["a.x"]


@pytest.mark.parametrize(
    "html",
    [
        '<a href="a.x">a</a>',
        '<!-- <img src="a.x"> -->',
        "<style>/* url(a.x) */</style>",
        '<link rel="canonical" href="a.x">',
        '<link href="a.x">',
        '<img src="https://other.test/a.x">',
        '<img src="//other.test/a.x">',
        '<img src="http://app.test/a.x">',
        '<img src="https://app.test:8443/a.x">',
        '<img src="data:image/png;base64,AAAA">',
        '<iframe src="about:blank"></iframe>',
        '<svg><use href="#shape"/></svg>',
        '<img src="">',
        '<img src="http://[broken/a.x">',
        '<img src="https://app.test:port/a.x">',
        '<script src="/_vercel/insights/script.js"></script>',
        '<iframe src="index.html"></iframe>',
        '<script type="application/json">{"a": "import \'./a.x\'"}</script>',
        '<script type="application/json">import "./a.x"</script>',
    ],
)
def test_what_is_not_a_loaded_file_of_this_website(project, html):
    write(project, {"index.html": html})
    assert paths(project) == []


@pytest.mark.parametrize(
    "css",
    [
        "p { background: url(a.x) }",
        "p { background: URL( 'a.x' ) }",
        'p { background: url("a.x") }',
        '@import "a.x";',
        "@import url(a.x) print;",
        "/* it's */ @import 'a.x';",
        'p { content: "it\'s"; background: url(a.x) }',
    ],
)
def test_each_kind_of_link_in_css(project, css):
    page = '<link rel="stylesheet" href="css/style.css">'
    write(project, {"index.html": page, "css/style.css": css, "css/a.x": ""})
    assert paths(project) == ["css/style.css", "css/a.x"]


def test_text_and_comments_in_css_are_not_links(project):
    css = '/* url(b.x) @import "b.x"; */ p { content: "url(b.x)"; mask: url(#id) }'
    write(project, {"index.html": f"<style>{css}</style>"})
    assert paths(project) == []


@pytest.mark.parametrize(
    "script",
    [
        'import "./a.x";',
        "import './a.x'",
        'import { a } from "./a.x";',
        'import{a}from"./a.x";',
        'import a, * as b from "./a.x";',
        'import {\n  a, // the "first"\n  /* b, */\n  c,\n} from "./a.x";',
        'export * from "./a.x";',
        'export { a } from "../js/a.x";',
        'const a = await import("./a.x");',
        "import(`./a.x`).then(run);",
        'import(/* later */ "./a.x", { with: {} });',
        'import "/js/a.x";',
        'const site = "https://app.test"; import("./a.x");',
        "const site = `https://${host}`; import('./a.x');",
        "const slash = /\\//; import('./a.x');",
        "const all = 'src/*'; import('./a.x'); const more = 'b/*/c';",
        "const quote = /[\"']/;\nimport('./a.x');",
    ],
)
def test_each_kind_of_import_in_a_script(project, script):
    page = '<script type="module" src="js/app.js"></script>'
    write(project, {"index.html": page, "js/app.js": script, "js/a.x": ""})
    assert paths(project) == ["js/app.js", "js/a.x"]


@pytest.mark.parametrize(
    "script",
    [
        '// import "./b.x";',
        '/*\n import "./b.x";\n*/',
        "const text = \"import './b.x'\";",
        "const text = `\nimport './b.x';\n`;",
        'import "some-package";',
        'import("./languages/" + name);',
        "import(`./languages/${name}.js`);",
        'this.import("./b.x");',
        'const from = "./b.x";',
        'export const from = "./b.x";',
        'import "https://other.test/b.x";',
    ],
)
def test_what_is_not_an_import_of_this_website(project, script):
    write(project, {"index.html": '<script src="a.js"></script>', "a.js": script})
    assert paths(project) == ["a.js"]


def test_files_that_load_each_other_are_read_once(project):
    write(
        project,
        {
            "index.html": '<script src="a.js"></script><link rel=icon href=a.css>',
            "a.js": 'import "./b.mjs";',
            "b.mjs": 'import "./a.js"; import "./b.mjs";',
            "a.css": '@import "b.css";',
            "b.css": '@import "a.css";',
        },
    )
    assert paths(project) == ["a.js", "a.css", "b.mjs", "b.css"]


def test_the_address_is_the_one_a_browser_asks_for(project):
    html = (
        '<script src="a.js?v=2#top"></script><img src="my%20cat.png">'
        '<img src="my dog.png"><img src="%2e/a%2epng">'
    )
    names = ("a.js", "my cat.png", "my dog.png", "a.png")
    write(project, {"index.html": html} | dict.fromkeys(names, ""))

    found, problems = loaded.files(project, "https://app.test/sub/")

    assert problems == []
    assert [(file.address, file.path) for file in found] == [
        ("https://app.test/sub/a.js?v=2", "a.js"),
        ("https://app.test/sub/my%20cat.png", "my cat.png"),
        ("https://app.test/sub/my dog.png", "my dog.png"),
        ("https://app.test/sub/a.png", "a.png"),
    ]


def test_the_first_base_decides_where_links_start(project):
    html = (
        '<base target="_blank"><base href="files/"><base href="wrong/">'
        '<img src="a.png"><link rel="stylesheet" href="a.css">'
    )
    css = "p { background: url(b.png) }"
    files = {"files/a.png": "", "files/a.css": css, "files/b.png": ""}
    write(project, {"index.html": html} | files)
    assert paths(project) == list(files)


def test_a_base_on_another_website(project):
    html = '<base href="https://other.test/"><img src="a.png">'
    write(project, {"index.html": html})
    assert paths(project) == []


@pytest.mark.parametrize("link", ["demo", "demo/", "demo?a=/b"])
def test_a_folder_means_its_page(project, link):
    html = f'<iframe src="{link}"></iframe>'
    files = {"demo/index.html": '<img src="a.png">', "demo/a.png": ""}
    write(project, {"index.html": html} | files)
    found, problems = loaded.files(project, SITE)
    assert problems == []
    assert [file.path for file in found] == list(files)
    assert found[0].address == SITE + link


def test_a_missing_file_is_a_problem(project):
    css = "p { background: url(font.woff) }"
    html = '<img src="a.png?x=1"><link rel="stylesheet" href="css/a.css">'
    write(project, {"index.html": html, "css/a.css": css})

    found, problems = loaded.files(project, SITE)

    assert [file.path for file in found] == ["css/a.css"]
    assert problems == [
        "index.html loads a.png, which isn't in the project",
        "css/a.css loads css/font.woff, which isn't in the project",
    ]


@pytest.mark.parametrize(
    "link",
    [
        "../secret.css",
        "%2e%2e/secret.css",
        ".%2E/secret.css",
        "..\\secret.css",
        "..%2fsecret.css",
        "..%5csecret.css",
        "a/%2e%2e%2f..%2fsecret.css",
        "/secret.css",
        "link.css",
        "folder/secret.css",
        "%00.css",
        "a" * 5000,
    ],
)
@pytest.mark.parametrize("base", [SITE, SITE + "sub/"])
def test_no_file_outside_the_project_is_read(project, link, base):
    secret = project.parent / "secret.css"
    secret.write_text('@import "found.css";')
    os.symlink(secret, project / "link.css")
    os.symlink(project.parent, project / "folder")
    write(project, {"index.html": f'<link rel="stylesheet" href="{link}">'})

    found, problems = loaded.files(project, base)

    assert found == []
    assert len(problems) == 1
    assert problems[0].startswith("index.html loads ")
    assert "found.css" not in problems[0]


def test_a_link_out_of_a_website_in_a_subfolder(project):
    write(project, {"index.html": '<img src="../a.png">', "a.png": ""})
    found, problems = loaded.files(project, SITE + "sub/")
    assert found == []
    assert problems == [
        "index.html loads /a.png, which is outside the website's folder"
    ]


def test_an_address_with_spaces_in_the_websites_folder(project):
    write(project, {"index.html": '<img src="/my app/a.png">', "a.png": ""})
    assert paths(project, SITE + "my%20app/") == ["a.png"]


def test_a_file_with_broken_letters_is_still_read(project):
    write(project, {"index.html": "", "a.png": ""})
    (project / "index.html").write_bytes(b'\xff<img src="a.png">')
    assert paths(project) == ["a.png"]


@pytest.mark.parametrize(
    "html, title",
    [
        (
            "<title> My\n app &amp; more</title><svg><title>x</title></svg>",
            "My app & more",
        ),
        ("<title>My app", "My app"),
        ("<p>nothing", None),
    ],
)
def test_the_title_of_a_page(html, title):
    assert loaded.title(html) == title
