# Method and predictions

Written on 2026-12-28, before the first run of either experiment.

## How it is measured

A fake payment company signs and sends events, waits 2 seconds for an answer and tries again up to 8 times over about a minute. Its list of sent events is the truth. After everything has settled, each event is compared with the `credits` table:

- **Lost:** never credited
- **Doubled:** credited more than once

`credits` has no unique rule on the event ID on purpose, so that a mistake in our code shows up in the count.

A crash stops the process at once. No cleanup code runs.

## Experiment 1: crash at every step

Ten events are sent. The process is killed at one named step of the fifth event, then started again. The steps are listed in `receiver/crash.py`.

| Approach | Killed when | Prediction |
|---|---|---|
| Work first | work started, nothing saved | correct |
| Work first | work saved, not answered | **1 doubled** |
| Answer first | received, not answered | correct |
| Answer first | answered, work not saved | **1 lost** |
| Answer first | answered, work saved | correct |
| Inbox | at any of its 5 steps | correct |

## Experiment 2: crash at random moments

About 2,000 events arrive over 20 seconds, 100 per second. Each takes 0.2 seconds of work. The power is cut 5 times, which kills every process of the approach at the same moment.

At any moment about 100 x 0.2 = 20 events are being worked on. So:

- **Answer first** should lose about 20 events per crash, about 100 per run.
- **Work first** should lose none. It should double very few: only events killed in the short gap between saving and answering.
- **Inbox** should lose none and double none, in every run.

**The rule:** the claim "answering before saving loses events" holds if, in every run, answer first loses at least one event and the inbox loses none.

## What this does not show

- Zero lost events is not proof that it can never happen. The number of crashes matters more than the number of events.
- The database itself is not killed.
- The work is a short wait and one saved row. Emails and calls to other companies can still happen twice. That comes in a later milestone.
- A real sender retries for hours or days. Here that is squeezed into about a minute.
