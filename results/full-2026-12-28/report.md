# Full run

## Claims

| # | Claim | Holds | Every run |
|---|---|---|---|
| 1 | Answering before saving loses events | yes | seed 1: answer first lost 94, inbox lost 0; seed 2: answer first lost 108, inbox lost 0; seed 3: answer first lost 103, inbox lost 0; seed 4: answer first lost 97, inbox lost 0; seed 5: answer first lost 94, inbox lost 0 |
| 2 | "Have I seen this ID?" is not enough | yes | seed 1: check first doubled 99, inbox doubled 0; seed 2: check first doubled 101, inbox doubled 0; seed 3: check first doubled 100, inbox doubled 0; seed 4: check first doubled 100, inbox doubled 0; seed 5: check first doubled 100, inbox doubled 0 |
| 3 | The inbox answers fast even when the work is slow | yes | seed 1: 3 ms; seed 2: 3 ms; seed 3: 2 ms; seed 4: 91 ms; seed 5: 57 ms |
| 4 | An inbox alone cannot fix a long outage | yes | seed 1: inbox lost 449, inbox and compare lost 0; seed 2: inbox lost 439, inbox and compare lost 0; seed 3: inbox lost 486, inbox and compare lost 0; seed 4: inbox lost 465, inbox and compare lost 0; seed 5: inbox lost 453, inbox and compare lost 0 |
| 5 | Bad events do not hold up the others | yes | seed 1: 253 ms without, 254 ms with; seed 2: 253 ms without, 253 ms with; seed 3: 254 ms without, 254 ms with; seed 4: 254 ms without, 255 ms with; seed 5: 253 ms without, 253 ms with |
| 6 | An event may be out of date | yes | seed 1: trusting the event left 63 wrong, lock then ask 0; seed 2: trusting the event left 70 wrong, lock then ask 0; seed 3: trusting the event left 81 wrong, lock then ask 0; seed 4: trusting the event left 77 wrong, lock then ask 0; seed 5: trusting the event left 75 wrong, lock then ask 0 |
| 7 | Asking without a lock is not enough | yes | seed 1: 23 wrong; seed 2: 26 wrong; seed 3: 17 wrong; seed 4: 25 wrong; seed 5: 22 wrong |
| 8 | Only an ID stops double emails | yes | seed 1: 44 sent twice without the ID, 0 with it; seed 2: 31 sent twice without the ID, 0 with it; seed 3: 16 sent twice without the ID, 0 with it; seed 4: 23 sent twice without the ID, 0 with it; seed 5: 19 sent twice without the ID, 0 with it |

## Results

225 runs, seeds 1, 2, 3, 4, 5. Mean, with the lowest and highest run.

| Fault | Work first | Answer first | Check first | Inbox | Inbox and compare |
|---|---|---|---|---|---|
| No fault | correct | correct | correct | correct | correct |
| Duplicates | doubled 100 (99 to 101) | doubled 100 (99 to 101) | doubled 100 (99 to 101) | correct | correct |
| Lost answers | doubled 100 (99 to 101) | doubled 100 (99 to 101) | correct | correct | correct |
| Crashes | doubled 2 (0 to 7) | lost 99 (94 to 108) | doubled 0.4 (0 to 1) | correct | correct |
| Slow work | doubled 1019 (970 to 1123) | correct | doubled 1097 (970 to 1509) | correct | correct |
| Long outage | lost 479 (461 to 508) | lost 481 (464 to 507) | lost 482 (464 to 510) | lost 458 (439 to 486) | correct |
| Bad events | correct | correct | correct | correct | correct |
| Our own mistake | lost 420 (401 to 438) | lost 420 (401 to 438) | lost 420 (400 to 438) | lost 420 (400 to 438) | correct |

Seconds until the slowest 1% of payments were credited, mean of the runs:

| Fault | Work first | Answer first | Check first | Inbox | Inbox and compare |
|---|---|---|---|---|---|
| No fault | 0.20 | 0.20 | 0.20 | 0.25 | 0.25 |
| Duplicates | 0.20 | 0.20 | 0.21 | 0.28 | 0.29 |
| Lost answers | 0.22 | 0.23 | 0.32 | 0.30 | 0.33 |
| Crashes | 1.14 | 0.85 | 1.15 | 6.33 | 6.37 |
| Slow work | 4.73 | 3.01 | 4.03 | 10.62 | 10.62 |
| Long outage | 7.97 | 7.98 | 8.12 | 12.73 | 20.10 |
| Bad events | 0.20 | 0.20 | 0.20 | 0.25 | 0.25 |
| Our own mistake | 8.02 | 7.96 | 7.98 | 9.96 | 19.65 |

| The worker | Customers wrong, of 500 |
|---|---|
| trust-the-event | 73 (63 to 81) |
| ask-the-sender | 23 (17 to 26) |
| lock-then-ask | 0 |

| The worker | Receipts sent twice |
|---|---|
| without-id | 27 (16 to 44) |
| with-id | 0 |
