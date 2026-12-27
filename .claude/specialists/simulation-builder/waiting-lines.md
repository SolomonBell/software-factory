---
use: People or things wait for something, such as at a counter, a machine or a server.
---

1. Write down who comes and how often, how long the service takes, how many can be served at once,
   who is next, and what happens when somebody waits too long or there is no room.
2. Don't use only averages. The spread makes the waiting. For arrivals that don't know of each
   other, draw the time to the next one from an exponential distribution. For the service, use
   measured times if there are any.
3. Work with events and not with small time steps: keep a list sorted by time, take the first,
   change the state, and add new events. Break ties by a fixed rule, and say which.
4. Known case first: one counter, exponential arrivals (rate a) and service (rate b, with a < b).
   In the long run, the average wait before the service is a / (b × (b - a)). The program must come
   close to it, and closer with more people.
5. If more come than can be served, and all stay and there is room for all, the line grows forever,
   and there is no average for the long run. Show how it grows instead. If people leave or the room
   is limited, there is an average. Give the share that left or was turned away next to it.
6. A day that begins empty and ends: simulate whole days, and take each day as one result. The
   people of one day aren't independent of each other.
7. Report the average, the wait that 9 of 10 stay below, the longest line, and how busy the
   counters are. Few averages say how bad the worst hour is.
8. Compare two plans with the same arrivals and service times, one day at a time, and give the
   difference with its range.
9. Check in each run: whoever came is served, waiting or gone, and nobody is served twice at the
   same time.
