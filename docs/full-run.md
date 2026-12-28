# The full run

Written on 2026-12-28, before it started.

- Every fault and both worker tests, 5 times, with seeds 1 to 5. That is 8 x 5 x 5 = 200 runs with faults or without, and 5 x 5 = 25 worker runs.
- The approaches, the faults and the 8 claims stay as they are in [the seven faults](faults.md) and [wrong order and double emails](order-and-emails.md). A claim holds only if it is true for all 5 seeds.
- A run where the sender falls behind is thrown away and started again with the same seed. Every other run counts, whatever it shows.
- Seed 1 was used while building, so 4 of the 5 seeds are new.

**An open question.** With crashes, work first doubled 0, 1, 8, 20 and 0 events in our earlier runs. We predicted 0 to 2. The runs now record when each doubled event was tried and credited.
