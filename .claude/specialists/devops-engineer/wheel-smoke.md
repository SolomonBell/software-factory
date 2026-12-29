---
use: A Python wheel contains runtime files.
---

1. Build into an empty directory with the project's pinned tools. Require one wheel and list its
   archive entries.
2. Create a fresh virtual environment outside the checkout. Install from a local wheelhouse with
   network resolution disabled.
3. Change to an empty directory and use isolated Python. Inspect the imported module location
   and exercise a packaged resource.
4. Compare with the source manifest. A missing template should fail even if the command's help
   text still works. Remove only the disposable environment.
