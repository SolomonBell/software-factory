"""The files of a small web page that needs no build step and no packages."""

TEST = "node --test"

# Ordinary scripts, not modules: browsers refuse to load modules when a page is
# opened straight from a folder.
INDEX = """\
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{name}</title>
    <link rel="stylesheet" href="style.css">
    <script src="greet.js" defer></script>
    <script src="app.js" defer></script>
  </head>
  <body>
    <main>
      <h1>{name}</h1>
      <form>
        <label for="person">Your name</label>
        <input id="person" name="person" type="text" autocomplete="name" required>
        <button type="submit">Say hello</button>
        <output for="person"></output>
      </form>
    </main>
  </body>
</html>
"""

STYLE = """\
:root {
  color-scheme: light dark;
  --background: #ffffff;
  --text: #1f2933;
  --border: #6b7280;
  --accent: #1d4ed8;
  --on-accent: #ffffff;
}

@media (prefers-color-scheme: dark) {
  :root {
    --background: #12161c;
    --text: #e6e9ee;
    --border: #9ca3af;
    --accent: #93c5fd;
    --on-accent: #12161c;
  }
}

* {
  box-sizing: border-box;
}

body {
  margin: 0;
  background: var(--background);
  color: var(--text);
  font: 1rem/1.5 system-ui, sans-serif;
}

main {
  max-width: 40rem;
  margin: 0 auto;
  padding: 1.5rem 1rem;
  overflow-wrap: anywhere;
}

h1 {
  margin-top: 0;
  line-height: 1.2;
}

form {
  display: grid;
  gap: 0.75rem;
}

/* iPhones zoom in on a field whose text is smaller than 1rem. */
input,
button {
  width: 100%;
  min-height: 3rem;
  padding: 0.5rem 0.75rem;
  border: 1px solid var(--border);
  border-radius: 0.5rem;
  font: inherit;
}

input {
  background: var(--background);
  color: var(--text);
}

button {
  border-color: var(--accent);
  background: var(--accent);
  color: var(--on-accent);
  cursor: pointer;
}

:focus-visible {
  outline: 3px solid var(--accent);
  outline-offset: 2px;
}
"""

GREET = """\
// A small example. Replace it with your own code.
function greet(name) {
  return `Hello, ${name}!`;
}
"""

APP = """\
// Connects the page to the code in greet.js.
const form = document.querySelector("form");

form.addEventListener("submit", (event) => {
  event.preventDefault(); // Stay on this page.
  const field = form.elements.person;
  field.value = field.value.trim();
  if (!form.reportValidity()) return; // The name was only spaces.
  form.querySelector("output").textContent = greet(field.value);
});
"""

GREET_TEST = """\
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInThisContext } from "node:vm";

// greet.js is an ordinary script, so load it the way a page does.
runInThisContext(readFileSync(new URL("../greet.js", import.meta.url), "utf8"));

test("greet uses the name", () => {
  assert.equal(greet("Ada"), "Hello, Ada!");
});
"""

PAGE_TEST = r"""import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const site = "http://page.invalid";

// A comment, a script or style with what is in it, or any other opening tag.
const attributes = /(?:=\s*"[^"]*"|=\s*'[^']*'|=(?!\s*["'])|[^>=])*/.source;
const markup = new RegExp(
  "<!--[\\s\\S]*?(?:-->|$)" +
    `|<(script|style)(?![^\\s/>])(${attributes})>([\\s\\S]*?)(?:</\\1\\s*>|$)` +
    `|<([a-z][^\\s/>]*)(${attributes})>`,
  "gi",
);
const attribute = /([^\s/>"'=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g;
const signs = { amp: "&", quot: '"', "#34": '"', apos: "'", "#39": "'" };

// In CSS: a comment, a text in quotes with what is before it, or a bare url(...).
const css = new RegExp(
  /\/\*[\s\S]*?(?:\*\/|$)/.source +
    /|(url\(\s*|@import\s*)?(?:"((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)')/.source +
    /|url\(\s*((?:\\.|[^\s"')\\])+)/.source,
  "gi",
);

function linksInCss(text) {
  const found = [];
  for (const [, before, double, single, bare] of text.matchAll(css)) {
    const link = before ? (double ?? single) : bare;
    if (link) found.push(link.replace(/\\(.)/g, "$1")); // "\ " means a space.
  }
  return found;
}

function linksInAttribute(tag, name, value) {
  if (["src", "href", "xlink:href", "poster"].includes(name)) return [value];
  if (name === "data" && tag === "object") return [value];
  if (name === "style") return linksInCss(value);
  if (["srcset", "imagesrcset"].includes(name)) {
    // Such as "small.png 1x, large.png 2x".
    const links = value.matchAll(/[\s,]*(\S*[^\s,])(?:,+|[^,]*)/g);
    return [...links].map(([, link]) => link);
  }
  // A form can also send to an address on a server, which is not a file.
  const isForm = ["action", "formaction"].includes(name);
  return isForm && /\.html?\b/i.test(value) ? [value] : [];
}

function links(html) {
  const found = [];
  for (const [, block, inBlock, content, other, inOther] of html.matchAll(markup)) {
    const tag = (block ?? other ?? "").toLowerCase();
    const text = inBlock ?? inOther ?? "";
    for (const [, name, double, single, bare] of text.matchAll(attribute)) {
      const value = (double ?? single ?? bare ?? "").replace(
        /&(amp|quot|#34|apos|#39);/g,
        (_, sign) => signs[sign],
      );
      found.push(...linksInAttribute(tag, name.toLowerCase(), value));
    }
    if (tag === "style") found.push(...linksInCss(content));
  }
  return found.map((link) => link.trim());
}

// existsSync would accept wrong capital letters on Windows and most Macs, but a
// web server may not. So compare each part of the path with the real names.
function exists(pathname) {
  try {
    let path = root;
    for (const part of decodeURIComponent(pathname).split("/").filter(Boolean)) {
      if (!readdirSync(path).includes(part)) return false;
      path = join(path, part);
    }
    if (!statSync(path).isDirectory()) return !pathname.endsWith("/");
    return readdirSync(path).includes("index.html");
  } catch {
    return false;
  }
}

function missing(link) {
  // Act as if the page is in a folder, to notice a link that goes above it.
  const folder = "/the-folder-of-this-page/";
  const base = site + folder;
  if (link.startsWith("#") || !URL.canParse(link, base)) return false;
  const { origin, pathname } = new URL(link, base);
  // Web addresses, data: and mailto: links have another origin.
  if (origin !== site) return false;
  if (link.startsWith("/")) return !exists(pathname);
  return !pathname.startsWith(folder) || !exists(pathname.slice(folder.length));
}

test("the page finds its files", () => {
  const html = readFileSync(join(root, "index.html"), "utf8");
  const lost = [...new Set(links(html).filter(missing))];
  const message = `index.html names files that don't exist: ${lost.join(", ")}`;
  assert.ok(lost.length === 0, message);
});
"""

README = """\
# {name}

A small web page in plain HTML, CSS and JavaScript. There is nothing to install
or build.

- `index.html` is the page.
- `style.css` sets how it looks, in light and dark mode.
- `greet.js` has the code that works without a page, so it is easy to test.
- `app.js` connects that code to the page.
- `tests` has the tests. They also check that every file named in `index.html`
  exists, with the same capital letters.

## See the page

Open `index.html` in a browser.

To see it on a phone that uses the same Wi-Fi, run this in the project's folder:

```sh
python -m http.server
```

Then open `http://`, your computer's network address and `:8000` on the phone, for
example `http://192.168.1.20:8000`. Everyone on that network can read the files in
this folder until you stop it with Ctrl+C.

## Run the tests

Needs [Node](https://nodejs.org) 22 or newer.

```sh
{test}
```
"""

GITIGNORE = """\
node_modules/
.env
.DS_Store
"""

VERCELIGNORE = """\
.claude/
.github/
.specialists/
README.md
factory.toml
tests/
"""


def files(name: str) -> dict[str, str]:
    """Each file's path and text. The name must be safe to put in HTML."""
    return {
        "index.html": INDEX.format(name=name),
        "style.css": STYLE,
        "greet.js": GREET,
        "app.js": APP,
        "tests/greet.test.mjs": GREET_TEST,
        "tests/page.test.mjs": PAGE_TEST,
        "README.md": README.format(name=name, test=TEST),
        ".gitignore": GITIGNORE,
        ".vercelignore": VERCELIGNORE,
    }
