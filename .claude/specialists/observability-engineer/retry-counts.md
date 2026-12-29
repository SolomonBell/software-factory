---
use: A dashboard counts both jobs and attempts.
---

1. Give job A two attempts, a timeout followed by success. Give B one failed attempt and C one
   ongoing attempt.
2. Expect four attempts, three jobs, two completed jobs and one completed success. The
   completed-job success fraction is 1/2.
3. Deliver A's success twice with the same event identity. Shuffle receipt order while
   preserving event times. The logical totals should stay fixed.
4. Remove all terminal events. Display an unknown fraction with zero completed jobs. Do not
   display a zero success rate.
