---
use: Text from strangers is shown in a web page, a link or an email with HTML.
---

1. List every place where such text goes into the page, and what stands around it: normal text, an
   attribute, a link, a script, a style. Each place needs its own protection.
2. Normal text: let the template escape it, or set `textContent`. Search for the ways around that,
   such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `| safe` and
   `dangerouslySetInnerHTML`.
3. Attribute: always in quotes, and escaped with the quotes too. Never put strangers' text in one
   that runs code, such as `onclick`.
4. Link or picture address: read it with the language's own address parser, and allow only `http:`
   and `https:`. Looking for `javascript:` in the text misses upper case, and tabs inside the word.
5. Data for a script: write it as JSON into a `data-` attribute or into a `<script
   type="application/json">`, and read it from there. In the second one, also write `<` as
   `\u003c`, because `</script>` ends the script even inside a text.
6. If people may use some HTML, use a well-known cleaner with a short list of allowed tags. Never
   write one yourself.
7. Add a `Content-Security-Policy` that allows only the page's own scripts, as a second wall. It
   doesn't replace the steps above. Load every page afterwards and look for blocked files in the
   console.
8. Test with `<img src=x onerror="document.title='hole'">`, and look at the page's title in a real
   browser. Do it for text that comes from the address, from a form and from the database.
