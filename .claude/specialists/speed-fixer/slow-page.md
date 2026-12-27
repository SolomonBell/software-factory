---
use: A web page or app loads or reacts slowly.
---

1. Measure in a real browser with a slow network and a slow processor, which its developer tools
   can imitate. A fast computer hides the problem.
2. Loading: look at the network list. What must arrive before something can be seen? How large is
   each file? What waits for something else?
3. Pictures are often the largest part: save them in the size in which they are shown, with `width`
   and `height`. Use `loading="lazy"` only for those further down.
4. Scripts and styles: take out what isn't used, load scripts with `defer`, and let the server
   compress texts.
5. Letters from outside can hide the text while they load. Use `font-display: swap`, or the letters
   of the computer.
6. Reacting: record a click with the browser's tools. A piece of work over 50 milliseconds blocks
   the page. Do less, or cut it into pieces.
7. Reading sizes and changing the page in turns, inside a loop, makes the browser work out the
   layout each time. First read all, then change all.
8. A long list: show only a part at first, and don't build all of it again for one change. The
   search in the page and the screen reader must still work.
9. Let the browser keep files for a long time only if their name changes with their content.
   Otherwise visitors keep an old version.
10. Report how long it takes until the main thing can be seen and used, for the first and for the
    second visit.
