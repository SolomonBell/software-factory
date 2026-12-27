---
use: The task is about contrast, colors, dark mode or larger text.
---

1. List every pair of text and background that the page really shows, light and dark, also on
   hover, focus, chosen, visited and disabled. Take the colors from the browser with
   `getComputedStyle`. Only for visited links, browsers hide the real color from it, so read that
   in the style sheet. A color that lets something shine through, or `opacity`, must first be mixed
   with what lies behind.
2. Work out the contrast by code, with the formula of WCAG, and not by eye. Black on white is 21
   and a color on itself is 1. Test your code with these two.
3. The limits are 4.5 for text, 3 for large text, icons that mean something and the edges of
   fields. Don't round up: 4.49 isn't enough.
4. Change a weak color as little as needed: keep its tone and make it darker or lighter. Change it
   where the project defines it, and then check all pairs that use it.
5. Text on a picture or a gradient needs a plain area behind it. Otherwise measure at the weakest
   place.
6. Look at the page in gray. Everything that color says must also be there as a word, a sign or a
   shape.
7. Set the text of the browser to 200 percent, and the zoom to 400 percent in a window 1280 pixels
   wide. Nothing may be cut off, overlap or need sideways scrolling, except tables, pictures and
   code.
8. Try `forced-colors: active` too, which the browser's tools can imitate. Borders and marks that
   are only a background or a shadow disappear there.
