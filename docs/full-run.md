# The full run

Written on 2026-12-28, before it started.

- Every fault and both worker tests, 5 times, with seeds 1 to 5. That is 8 x 5 x 5 = 200 runs with faults or without, and 5 x 5 = 25 worker runs.
- The approaches, the faults and the 8 claims stay as they are in [the seven faults](faults.md) and [wrong order and double emails](order-and-emails.md). A claim holds only if it is true for all 5 seeds.
- A run where the sender falls behind is thrown away and started again with the same seed. Every other run counts, whatever it shows.
- Seed 1 was used while building, so 4 of the 5 seeds are new.

**An open question.** With crashes, work first doubled 0, 1, 8, 20 and 0 events in our earlier runs. We predicted 0 to 2. The runs now record when each doubled event was tried and credited.

## What happened

Added on 2026-12-28, from [this run](https://github.com/Sheryar-Ahmed/webhooks-vs-chaos/actions/runs/52202872738). [The report](../results/full-2026-12-28/report.md) has every number.

- **All 8 claims held for all 5 seeds.** No run was thrown away.
- **Claim 3 was closer than the first run suggested.** The slowest 1% of the inbox's answers took 2 to 91 ms while the work was slow. The limit was 250 ms.
- **Trusting the event left 73 of 500 customers wrong,** with 63 to 81 per run. That is about half of our first prediction, for the reason in [wrong order and double emails](order-and-emails.md).
- **Check first also doubled a payment in 2 of the 5 crash runs.** We had only predicted this for a crash at the exact step.

### The open question about doubled payments

Work first doubled 0, 1, 1, 7 and 2 payments with 5 power cuts. The times show why it varies so much. In the run with 7, the first of them was credited 0.074 seconds before the power cut, and none of the 7 was answered. So the server stalled for a moment, and every payment credited during the stall was sent again. In the other runs, the doubled payments were credited within about 5 ms of a cut.

So "the gap is tiny" is only true while nothing stalls. We did not find out what caused the pause.
