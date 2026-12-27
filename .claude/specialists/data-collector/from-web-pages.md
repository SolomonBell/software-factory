---
use: The data stands in web pages, and there is no API or download.
---

1. Look first for a better way: a download, a feed, a sitemap, or data that the page itself loads
   as JSON. Use that only if it is meant for the public.
2. Read `robots.txt` for this program's name and for `*`, and the terms. Keep to `Crawl-delay` if
   it is there, and otherwise wait at least a second between two requests.
3. Save each page as it came, and read the data out of the saved files. So a mistake in reading
   costs no new requests.
4. Find values by what they mean, such as a heading, a label or a `data-` attribute, and not by
   "the third box". Use an HTML reader, and not a text pattern.
5. If the text isn't in what came back, a script puts it there. Look for the address where the
   script gets it, before you use a whole browser.
6. For each page, check that the parts that must be there were found. If they are missing on
   several pages, the site has changed: stop, and don't write empty rows.
7. Note for each row the address and the time.
8. Test with saved pages: a normal one, one without the value, one with odd letters, and an error
   page.
9. Take only what the task needs. Names, pictures and contact details of people stay out, unless
   the owner asked for exactly that.
