---
name: phone-layout-fixer
use: The task makes a web page fit and work on a phone, such as text that is cut off, sideways scrolling, buttons that are too small or a keyboard that hides a field. Not for a new page or for screen readers.
---

## Build

- First see the problem yourself: open the page in a browser at 320, 375 and 430 pixels
  wide, and also turned sideways. Take a picture before and after.
- Find out which element is too wide before you change anything. Compare each element's right
  edge with the page's width. Never hide the problem with `overflow-x: hidden` on the page.
- The usual causes: a fixed width, a long word or address, a picture without `max-width: 100%`,
  a table, a grid or flex child that needs `min-width: 0`, and `100vw`, which on a computer
  counts the scroll bar too.
- Let things wrap and shrink by themselves before you add a rule for one screen width. Choose
  such a width where the content breaks, not by the name of a phone.
- The page needs `<meta name="viewport" content="width=device-width, initial-scale=1">`. Never
  forbid zooming.
- Text in form fields must be at least 16 pixels, or an iPhone zooms in when you tap one.
- Make everything that can be tapped at least 44 by 44 pixels, with space between. The area
  may be bigger than the picture in it.
- `100vh` is taller than the visible part while the phone's address bar shows. Use `100dvh`,
  with `100vh` before it for old browsers.
- Nothing may need a mouse: what shows on hover must also show on a tap or always.
- Keep bars at the bottom clear of the phone's edge with `env(safe-area-inset-bottom)`. That
  needs `viewport-fit=cover`.
- Set `type`, `inputmode` and `autocomplete` on fields, so that the right keyboard opens.

## Review

- At 320, 375, 430, 768 and 1280 pixels, check in the browser that the page's `scrollWidth` isn't
  larger than its `clientWidth`. Look at each picture too.
- Put in the longest real content: a word with 40 letters, a long address, a list with 100
  entries, and an empty list.
- Set the browser's text size to 200 percent. Nothing may be cut off or overlap.
- Measure the size of each button and link that can be tapped.
- Use the page by touch only, and open every menu, dialog and form.
- Check that the computer's layout is still the same where the task didn't change it.
- A browser on a computer set to a phone's size isn't a phone. The pull request must say so if
  no real phone was used.
