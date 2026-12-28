# Seven faults: predictions and rules

Written on 2026-12-28, [before the code for these runs existed](https://github.com/Sheryar-Ahmed/webhooks-vs-chaos/commit/a8c7253430f8baf2dcd22716b9335b33d2822cf5). What happened is at the end. The [first two experiments](method.md) covered crashes and three approaches.

## Two more approaches

- **Check first:** look up the event ID, do the work, save the ID, then answer. This is the usual fix for duplicates.
- **Inbox and compare:** the inbox, plus a job that asks the payment company for its list of events and adds the missing ones. In real life it runs every night. Here it runs once, at the end.

## The faults

Every run has about 2,000 events over 20 seconds, 100 per second, with 0.2 seconds of work each. All approaches get the same events and the same fault at the same moments.

| Fault | What happens |
|---|---|
| Duplicates | 5% of events are sent twice, less than 0.05 seconds apart |
| Lost answers | For 5% of events, the first "got it" never reaches the sender, so it sends them again |
| Crashes | The power is cut 5 times |
| Slow work | For 10 seconds, each job takes 3 seconds. The sender waits only 2 |
| Long outage | The server is off for 12 seconds. The sender gives up on an event after 7.75 seconds |
| Bad events | 5% of events always fail at the end of the work |
| Our own mistake | For 12 seconds, a wrong check rejects every valid event. The sender gives up after 7.75 seconds |

## Predictions for one run

| Fault | Work first | Answer first | Check first | Inbox | Inbox and compare |
|---|---|---|---|---|---|
| Duplicates | 100 doubled | 100 doubled | 100 doubled | correct | correct |
| Lost answers | 100 doubled | 100 doubled | correct | correct | correct |
| Crashes | 0 to 2 doubled | 100 lost | 0 to 2 doubled | correct | correct |
| Slow work | 1,000 doubled | correct | 1,000 doubled | correct | correct |
| Long outage | 425 lost | 425 to 450 lost | 425 lost | 425 lost | correct |
| Bad events | correct | correct | correct | correct | correct |
| Our own mistake | 425 lost | 425 lost | 425 lost | 425 lost | correct |

"Correct" means that every good event is credited exactly once. All numbers are approximate.

Where they come from:

- **Duplicates, check first.** The second copy arrives while the first is still being worked on, so its ID is not saved yet.
- **Slow work.** The sender gives up waiting after 2 seconds, but the server finishes the job anyway. Then the event comes again. About 10 x 100 = 1,000 events arrive in the slow period.
- **Long outage.** An event is lost if all its tries fall inside the 12 seconds, so it must arrive in the first 12 - 7.75 = 4.25 seconds. That is about 425 events.

## The rules

Each claim holds only if it is true in every run.

| # | Claim | Holds if |
|---|---|---|
| 1 | Answering before saving loses events | With crashes, answer first loses at least one event and the inbox loses none |
| 2 | "Have I seen this ID?" is not enough | With duplicates, check first doubles at least one event and the inbox doubles none |
| 3 | The inbox answers fast even when the work is slow | With slow work, the slowest 1% of the inbox's answers in the slow period take under 250 ms. A try that gets no answer counts as 2 seconds |
| 4 | An inbox alone cannot fix a long outage | With a long outage, the inbox loses at least one event, and inbox and compare loses none |
| 5 | Bad events do not hold up the others | With bad events, the slowest 1% of the good events finish at most twice as late as in a run without a fault on the same machine |

Claim 3 is the most likely to fail. Each answer waits for the database to write to disk, and one run in the first experiment already had answers of 187 ms.

## Not covered yet

Events that arrive in the wrong order, emails that go out twice, and a crash of the database itself.

## What happened

Added on 2026-12-28. One run of each fault, with 1,985 events. The [numbers](../results/faults-2026-12-28) come from [this run](https://github.com/Sheryar-Ahmed/webhooks-vs-chaos/actions/runs/52199957918).

| Fault | Work first | Answer first | Check first | Inbox | Inbox and compare |
|---|---|---|---|---|---|
| Duplicates | 99 doubled | 99 doubled | 99 doubled | correct | correct |
| Lost answers | 99 doubled | 99 doubled | correct | correct | correct |
| Crashes | 8 doubled | 93 lost | correct | correct | correct |
| Slow work | 970 doubled | correct | 970 doubled | correct | correct |
| Long outage | 477 lost | 478 lost | 478 lost | 456 lost | correct |
| Bad events | correct | correct | correct | correct | correct |
| Our own mistake | 408 lost | 408 lost | 408 lost | 408 lost | correct |

All five claims held in this run. A run with 5 repeats comes later.

### What did not match

- **Work first doubled 8 events in the crashes, not 0 to 2.** We expected the gap between saving and answering to be tiny. We did not look for the cause. A slow moment on the disk just before a crash would explain it.
- **The long outage lost more than 425.** The prediction forgot that the server also needs time to start again, so the outage is longer than 12 seconds.
- **Claim 3 was not close to failing.** We said it was the most likely to fail. The slowest 1% of answers took 9 ms, and the limit was 250 ms.

### A mistake in the first attempt

In the [first run](https://github.com/Sheryar-Ahmed/webhooks-vs-chaos/actions/runs/52199035806), "our own mistake" lost only 41 to 155 events. The cause was our fake payment company. It could not send about 600 tries per second, so its retries went out late and saved events that should have been lost.

It now uses a faster client and gives up after exactly 2 seconds. A run is thrown away if 1% or more of the tries start over 0.1 seconds late. In the run above, none did.

### What the inbox costs

- **After a crash, some events wait.** A dead worker's events stay reserved until its time runs out, which is 5 seconds here. The slowest event took 10.6 seconds, after two crashes in a row.
- **Slow work builds a queue.** The worker does 50 jobs at a time. With 3-second jobs the slowest event took 10.6 seconds. Answer first has no such limit and took 3, but it keeps all that work in memory.
