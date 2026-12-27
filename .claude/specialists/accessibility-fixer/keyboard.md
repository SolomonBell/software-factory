---
use: Something can't be reached or used without a mouse, or the page has its own menus, tabs or dialogs.
---

1. Go through the page with Tab and write down each stop. The order must follow the page, and
   nothing that is hidden may be a stop. Never use a `tabindex` above 0.
2. Replace each clickable `div` or `span` with a `button`, or with an `a` if it leads to an
   address. A button gets Enter and Space for free.
3. A key that is held down repeats, and people press twice. Ignore `event.repeat` where that would
   do harm, and check that a second press on a new page or dialog can't delete or send something.
4. Dialog: use `<dialog>` with `showModal()`. It keeps the keyboard inside and closes with Escape.
   Before Escape throws away typed text, ask or keep it. Afterwards, the focus goes back to the
   button that opened it.
5. When the element with the focus goes away, such as a deleted row, put the focus on the next row.
   If none is left, put it on the heading of the list, which needs `tabindex="-1"` for that.
   Otherwise the focus falls back to the top of the page.
6. Own widgets, such as tabs or a menu: follow the pattern with the same name in the ARIA Authoring
   Practices. One Tab stop for the whole widget, and arrow keys inside. If a normal list of buttons
   does it, use that.
7. A shortcut with a single letter can clash with a screen reader and with typing. Leave it out, or
   let people turn it off.
8. The mark of the focus: `:focus-visible { outline: 3px solid ...; outline-offset: 2px }`, with a
   contrast of 3 to 1 against what is around it. Look that no fixed bar covers it.
9. Do the page's main job from start to end with the keyboard only, once with everything going
   right and once with a mistake.
