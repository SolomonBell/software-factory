---
use: Things move by forces, such as a ball, a planet or a spring.
---

1. Write the equations with units, and which way is up. Name what is left out, such as air or spin.
2. Choose the method: for swinging and circling things without friction, one that keeps the energy
   near its value, such as velocity Verlet or leapfrog. For forces that depend on the speed, such
   as air, Runge-Kutta of order 4, or a tested solver of a library.
3. Choose the step from the fastest thing: at least about 50 steps for each swing. Halve it, and
   compare the result. The error must shrink as the method promises: to about a quarter for Verlet,
   to about a sixteenth for Runge-Kutta 4.
4. Known cases: a fall without air, `0.5 * g * t²`; a small swing, `2π * sqrt(l / g)`; a circle
   around a heavy thing.
5. Watch the total energy and momentum over a long time, and show how far they drift. With
   friction, the energy may only fall.
6. Collisions: find the moment of the contact within the step, or fast things go through thin
   walls. Move them apart afterwards, and end the bouncing below a small speed.
7. Forces that grow without limit when two things come close need a smaller step there or a
   smallest distance. Say which.
8. A fixed step for the calculation, and the screen draws whatever is newest.
9. If tiny differences at the start grow large, as with three bodies, don't show one path as the
   truth. Say how long it can be trusted.
