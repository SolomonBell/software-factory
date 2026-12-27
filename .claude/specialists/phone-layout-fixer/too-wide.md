---
use: The page scrolls sideways, or something is cut off at the right.
---

1. Open the page 320 pixels wide and run this in the browser. It lists what sticks out although its
   parent doesn't. It measures an element's own text too, because a long word doesn't make its
   element wider:

   ```js
   const wide = document.documentElement.clientWidth;
   const right = (one) => {
     const ends = [one.getBoundingClientRect().right];
     for (const text of one.childNodes) {
       if (text.nodeType !== Node.TEXT_NODE) continue;
       const range = document.createRange();
       range.selectNodeContents(text);
       ends.push(range.getBoundingClientRect().right);
     }
     return Math.max(...ends);
   };
   [document.body, ...document.body.querySelectorAll("*")]
     .filter((one) => right(one) > wide + 1 && right(one.parentElement) <= wide + 1)
     .map((one) => [one.tagName, one.className, Math.round(right(one))]);
   ```

2. These are mostly the cause. If one lies in a box that may scroll by itself, such as one around a
   table, it isn't. An empty list proves nothing while the page's `scrollWidth` is larger than its
   `clientWidth`: then look at `::before` and `::after`. For content that a parent cuts off, look
   for elements whose own `scrollWidth` is larger than their `clientWidth`.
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
