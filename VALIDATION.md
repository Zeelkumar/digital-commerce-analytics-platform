# Data Validation and Quality Assurance

This document describes the validation methods, metric definitions,
reconciliation results, automated tests and known limitations of
the Digital Commerce Analytics Platform.

### Revenue Coverage Investigation

The dataset contains 92 session dates, of which 81 have
validated orders.

An investigation of the remaining 11 dates identified:

- 386 sessions containing purchase events.
- 440 rejected purchase events.
- $28,788 in unvalidated event revenue.
- 100% of rejected events on these dates had missing
  transaction identifiers.

These records were excluded from validated order revenue
to prevent unreliable transaction counting and potential
double-counting.

The affected dates are November 1–10, 2020, and
January 31, 2021.

Revenue comparisons should account for these data
coverage limitations.

### Purchase Event Reconciliation

| Classification | Events | Revenue (USD) |
|---|---:|---:|
| Validated orders | 4,436 | $306,678 |
| Missing transaction IDs | 906 | $31,817 |
| Duplicate transactions | 317 | $21,306 |
| Conflicting revenue | 33 | $2,364 |
| **Total** | **5,692** | **$362,165** |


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

## Order-level reconciliation

The net difference conceals offsetting amounts. Of 4,436 validated orders, 3,606 matched their line totals exactly. For the other 830 (18.71%), individual differences ranged from −$4 to +$4. The sum of absolute differences was $917. The data does not establish a cause. The product transform reports these checks for matched orders separately from order coverage.

## Coverage and attribution

The dashboard contains 92 session dates and 81 validated order dates. November 1–10 and January 31 account for 386 purchase sessions but no validated orders dated to those days. Session dates use the first observed session event. Order dates use the purchase event. Do not assume those sessions correspond one-to-one with excluded transactions. Audit missing IDs and validation status by event date before drawing conclusions.

The product dimension combines ID, name, category and brand. The 6,326 keys with views and 934 keys with validated sales have no exact overlap. Only four distinct raw product IDs occur in both sets. Category paths such as `Home/Apparel/` and sale categories such as `Apparel` also differ. This limits product-level attribution. Review sales and activity as separate distributions. Do not join by name to claim SKU conversion. The 3.61% funnel requires strictly increasing timestamps in one session, without matching product identity. Events tied on timestamps cannot advance the funnel.

The $55,487 difference between raw event revenue and validated revenue is a reconciliation adjustment. The sample does not establish actual financial losses or savings.

The Power BI screenshot includes a pooled 52.68% matrix total. Use month-specific comparisons instead. For example, month-one retention across the two eligible cohorts is (4,638 + 2,515) / (79,421 + 99,664) = 3.99%. January has no month-one follow-up.

