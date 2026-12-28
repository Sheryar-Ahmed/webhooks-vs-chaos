# Seven faults: predictions and rules

Written on 2026-12-28, before the code for these runs existed. The [first two experiments](method.md) covered crashes and three approaches.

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
