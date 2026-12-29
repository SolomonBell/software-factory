---
name: accessibility-fixer
use: The task makes a web page usable for people who can't see it well or can't use a mouse, such as with a screen reader, by keyboard or with stronger contrast. Not for a phone's screen size or a new design.
---

## Build

- When a dialog closes after deleting its opener, move focus to a surviving control in the same
  workflow.
- Follow the points below only for what the task is about. Write other finds in the report.
- Use the page with the keyboard alone first: Tab, Shift+Tab, Enter, Space, Escape and the arrow
  keys. Write down where you get stuck or lose sight of where you are.
- Use the browser's own elements: `button`, `a`, `label`, `select`, `dialog`, headings and lists.
  They bring the keyboard and the screen reader's words along. Add `role` or `aria-` only for what
  no element can do. A wrong one is worse than none.
- Every field has a `label` that belongs to it. A placeholder isn't a label.
- Every button and link has a name that makes sense alone, also if it shows only an icon.
- A picture that says something has `alt` text with its meaning. One for decoration has `alt=""`.
- Headings go down step by step, with one `h1`. The page says its language with `lang`.
- Contrast is at least 4.5 to 1 for text. For large text, from 24 pixels or 18.7 in bold, 3 to 1 is
  enough, and also for icons, the edges of fields and the mark of the keyboard. Work it out for the
  light and the dark colors, also for hints and disabled text that people need.
- Never say something with color alone, such as a red field for a mistake.
- The mark that shows where the keyboard is stays visible. Never remove `outline` without a
  replacement.
- After a dialog closes or an entry is deleted, put the keyboard's focus on a sensible place. In an
  open dialog, it doesn't leave.
- A message that appears without a new page needs `role="status"`, or `role="alert"` if it is
  urgent. The element must be there before the text comes in.
- A message about a mistake in a field belongs to it: `aria-invalid="true"` on the field, and
  `aria-describedby` with the id of the message.
- Respect `prefers-reduced-motion`.
- Say in your report if no real screen reader was used.

Stop and say so, instead of guessing, when:

- a color of the project's brand is too weak, and only another color would help
- a picture's meaning isn't clear from the page, so you would have to make up its `alt` text
- only another way of using the page would help, such as a list in place of dragging. Suggest it

Say in the report what you did with the keyboard only, the contrast before and after as numbers,
and what nobody tried.

## Review

- Delete the last item by keyboard. Check where focus lands and whether the empty state is
  announced once.
- Do the page's main job by keyboard only, from start to end, and always see where you are.
- Read the browser's accessibility tree. Each control has the right role, name and state, such as
  checked or open, also after you changed it.
- Work out the contrast yourself from the colors that the browser shows, in light and in dark.
- Make a mistake in a form. The message must say what is wrong, and belong to its field.
- Zoom to 200 and 400 percent. Nothing may be lost.
- No text in the change may claim that the page is "fully accessible". Automatic checks find only
  part of the problems.
- An older problem outside the task isn't a reason to send the work back. Name it.
