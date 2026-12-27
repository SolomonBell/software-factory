---
use: The page scrolls sideways, or something is cut off at the right.
---

1. Open the page 320 pixels wide and run this in the browser. It lists what sticks out, the
   outermost first:

   ```js
   const wide = document.documentElement.clientWidth;
   [...document.querySelectorAll("*")]
     .filter((one) => one.getBoundingClientRect().right > wide + 1)
     .map((one) => [one.tagName, one.className, Math.round(one.getBoundingClientRect().right)]);
   ```

2. Take the deepest one that sticks out while its parent doesn't. That is mostly the cause. If the
   parent may scroll by itself, such as a box around a table, it isn't one.
3. Switch single rules off in the browser until the page fits. Now you know the rule, and don't
   have to guess.
4. Repair that rule:
   - a fixed `width`: `max-width: 100%`, or `width: min(100%, 40rem)`
   - a long word or address: `overflow-wrap: anywhere`
   - a child of flex or grid: `min-width: 0`, and `minmax(0, 1fr)` in place of `1fr`
   - a row of buttons: `flex-wrap: wrap`
   - `100vw`: `100%`
   - padding that is added to a full width: `box-sizing: border-box`
   - code or a formula: a box of its own with `overflow-x: auto`
5. Look for the same rule elsewhere on the page.
6. Run step 1 again, also with the longest real content and with larger text.
