---
name: page-builder
use: The task builds a new web page or a new screen that people see and use. Not for repairing the phone layout or accessibility of an old one, for a chart, or for what happens on a server.
---

## Build

- Define which request owns the displayed result when a user changes filters before loading
  finishes.
- Say in one sentence what a visitor wants to do here. That is the largest thing on the page.
  Everything else is smaller or goes away.
- Look at the project's other pages first, and use their colors, sizes, words and parts. A new
  style needs a reason.
- Build the page's order with HTML first, so that it makes sense without any style. Then add the
  layout, starting with the narrow screen.
- Draw every state and not only the full one: empty, loading, one entry, very many, an error, and
  no internet. An empty page says what to do first.
- Use a few sizes for text and space, and stick to them. Things that belong together stand closer.
- On a wide screen, a line of text has at most about 80 letters.
- Write real labels and explanations, never "lorem ipsum". But never invent facts, quotes, numbers
  or people. Name in your report what the owner has to supply.
- A button says what it does, such as "Save the list" and not "OK". After a click, something
  visible happens at once.
- Before something is deleted, let people undo it, or ask.
- A mistake in a form keeps everything that was typed, and says how to fix it.
- Pictures have a width and a height, so that nothing jumps. Load nothing from outside without
  need.
- What people type or load is shown as text, never as HTML.
- Going back and loading the page again must not lose work or send it twice.
- Check light and dark, keyboard and touch while you build, and not at the end.

Stop and say so, instead of guessing, when:

- it isn't clear what a visitor should be able to do here, and the project gives no hint
- the task demands that something works, and that needs data or a function that doesn't exist and
  that you may not build. Otherwise finish the page with example data, mark it clearly as such, and
  name what is missing

Say in the report which states you built and saw, at which widths and in which browser, what the
owner has to supply, such as texts or pictures, and what isn't connected to real data yet.

## Review

- Resolve two requests in reverse order. Check that stale data, errors and loading indicators
  cannot replace the latest view.
- Open the page without reading about it. Say within five seconds what it is for and what to press.
- Do the main job from start to end, with a mouse, with the keyboard and at 320 pixels wide.
- Bring up every state: empty, one, 500 entries, an error, no internet, a slow answer.
- Click twice quickly, go back, load again in the middle of typing, and open it in two windows.
- Type a text with 300 letters, `<b>hi</b>`, an emoji, and only spaces.
- Look for claims, names and numbers that nobody gave.
- Put a picture of it next to the project's other pages. It must look as if it belongs.
- Look at the browser's console and network list for errors and for things loaded from outside.
