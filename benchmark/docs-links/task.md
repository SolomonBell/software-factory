# Find broken links and commands in the docs

## Goal

An agent will look after the documentation. It needs a quick way to see what is out of date. `factory docs` finds the mistakes that a program can find, and it must be trusted: a wrong complaint wastes time, and a missed mistake stays forever.

## Done means

- `factory docs` checks every Markdown file (`.md` or `.markdown`, also in capital letters) that git tracks in the current folder or a given one. A tracked file that was deleted is skipped
- It lists each link to a file or heading in the project that does not exist, one per line on standard error, with the file and line number as `docs/a.md:12:` and the name of what is missing. The line is the one where the target is written, also if the link began on an earlier line
- These count as links: `[text](target)`, images, `[name]: target`, and `href` and `src` in HTML tags, also in tags over several lines. Targets can have a title in any of Markdown's three styles, also with escaped quotes in it, `%20` for a space, or `<` and `>` around them. A target that starts with `/` begins at the root of the repo
- Links to headings follow GitHub's rules, also for underlined headings, repeated headings, headings with links or code in them, and `id` or `name` in HTML tags. What only looks like a heading, such as a comment in a code block, is not one
- It lists each `factory` command shown in the docs that the installed `factory` does not have, also when only the second word is wrong, such as a benchmark command that doesn't exist. A command is shown in inline code or in a code block for a shell or without a language. It may come after `$ `, `sudo`, a variable such as `CI=1`, or `&&`, `;` or `|`. Prose, comments and other code blocks don't show commands
- Links to websites are left alone. Links inside code blocks (with backticks or `~~~`, inside each other, in lists, or indented), inline code and HTML comments are not checked, but links right after them are
- Standard error has nothing but these problems, one line for each. It exits with 1 if it found something. If it found nothing, it says so in one line and exits with 0
- The README shows the command, and this repo passes it
- Tests cover all of this

## Do not touch

- It only reports. It changes no files
- No packages
