# Metric definitions and validation

| Metric | Calculation | Result |
|---|---|---:|
| Session conversion | 4,848 sessions with a purchase event / 360,129 sessions | 1.35% |
| Ordered funnel completion | 2,778 sessions completing all steps / 77,020 viewing sessions | 3.61% |
| Average order value | $306,678 / 4,436 validated orders | $69.13 |
| Repeat buyer rate | 436 repeat buyers / 3,692 buyers | 11.81% |
| Item revenue reconciliation | $306,599 item revenue − $306,678 order revenue | −$79 |

## Why the totals differ

The event extract has 5,692 purchase events. The purchase quality check flagged 906 rows without transaction IDs and 335 excess rows under repeated IDs. Of 4,451 distinct IDs, 4,436 became validated orders. Revenue at the raw event level was $362,165. Order reporting uses $306,678 after validation. The difference is a data-quality adjustment and does not measure lost sales.

All 4,436 validated orders have matching item records. The 13,176 matched item rows contain 19,411 units. Product reporting uses item revenue, preserving the $79 gap for investigation. View and cart rows count item records and can include multiple items per event.

## Interpreting retention

Month zero is the first observed month. Of 79,421 November visitors, 4,638 returned in December (5.84%). Of 99,664 December visitors, 2,515 returned in January (2.52%). January has no observable following month. Read individual month offsets. The matrix grand total pools unequal follow-up periods with the 100% starting month and has no single retention horizon.

## Checks

Seven pipeline tests passed in the recorded run, covering event reconciliation, session grain, sequential funnel ordering, transaction grain, dimension integrity, purchase reconciliation and rejected transactions. The source workbook checksum matched the validation record. The December acquisition screenshot shows 2,115 purchase sessions, 2,299 orders and 1.59% conversion. Session and order counts measure different units.
