---
use: Input from strangers chooses a file, or strangers upload one.
---

1. Best is to let nobody choose a path: use a number or a random name, and look up the real path.
2. Otherwise join the allowed folder and the name, work out the real path with all links followed,
   and then check that it lies inside the folder. In Python: `path.resolve()` and
   `is_relative_to(folder)`, with the folder resolved too. Comparing the start of the text isn't
   enough, because `/data-secret` starts with `/data`.
3. Open the path that you checked, and not the one that came in.
4. Refuse an empty name, a zero byte and an absolute path. On Windows, also a backslash, a drive
   letter and names such as `CON`.
5. Upload: set the largest size, and stop reading there. Save it under a name of your own, outside
   the folder that the web server shows. Decide what it is by its content and by a list of allowed
   kinds.
6. When people download it, send `X-Content-Type-Options: nosniff`, and `Content-Disposition:
   attachment` for everything that a browser could run, such as HTML and SVG.
7. Archive such as a zip: check the path of each entry as in step 2, refuse links in it, and limit
   how many files and bytes come out. A small zip can hold a huge file.
8. Test with `../x`, `..%2fx`, `/etc/hostname`, a link that leads out of the folder, and a normal
   name with spaces and accents, which must still work.
