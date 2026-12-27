---
name: accessibility-fixer
use: The task makes a web page usable for people who can't see it well or can't use a mouse, such as with a screen reader, by keyboard or with stronger contrast. Not for a phone's screen size or a new design.
---

## Build

- Use the page with the keyboard alone first: Tab, Shift+Tab, Enter, Space, Escape and the
  arrow keys. Write down where you get stuck or lose sight of where you are.
- Use the browser's own elements: `button`, `a`, `label`, `select`, `dialog`, headings and
  lists. They bring the keyboard and the screen reader's words along. Add `role` or `aria-`
  only for what no element can do. A wrong one is worse than none.
- Every field has a `label` that belongs to it. A placeholder isn't a label.
- Every button and link has a name that makes sense alone, also if it shows only an icon.
- A picture that says something has `alt` text with its meaning. One for decoration has
  `alt=""`.
- Headings go down step by step, with one `h1`. The page says its language with `lang`.
- Contrast is at least 4.5 to 1 for text, and 3 to 1 for large text, icons and the edges of
  fields. Work it out for the light and the dark colors, also for hints and disabled text that
  people need.
- Never say something with color alone, such as a red field for a mistake.
- The mark that shows where the keyboard is stays visible. Never remove `outline` without a
  replacement.
- After a dialog closes or an entry is deleted, put the keyboard's focus on a sensible place. In
  an open dialog, it doesn't leave.
- A message that appears without a new page needs `role="status"`, or `role="alert"` if it is
  urgent. The element must be there before the text comes in.
- Respect `prefers-reduced-motion`.

## Review

- Do the page's main job by keyboard only, from start to end, and always see where you are.
- Read the browser's accessibility tree. Each control has the right role, name and state, such
  as checked or open, also after you changed it.
- Work out the contrast yourself from the colors that the browser shows, in light and in dark.
- Make a mistake in a form. The message must say what is wrong, and belong to its field.
- Zoom to 200 and 400 percent. Nothing may be lost.
- An automatic check finds only part of the problems. The pull request must not claim that the
  page is "fully accessible", and must say if no screen reader was used.
