# AI judgment — Zippto Night Owl

## Where AI helped
- Drafted the initial project structure, Python module boundaries, dashboard layout and SQL query templates.
- Helped turn the written business definitions into repeatable transformations: timestamp normalization, city standardization, refund linkage, unit economics and experiment metrics.
- Helped generate explanations and a CFO memo outline.

## How every AI-generated result was checked
- Recomputed the raw-row, distinct-order, duplicate, delivered, refund and cancelled counts directly from the supplied CSVs.
- Verified that all refund rows in the cleaned refund set linked to a delivered order through the original `order_id`.
- Checked the UTC/IST logic using the source-system split: `legacy_pos` UTC timestamps are converted to IST; naive `app` timestamps are localized as IST.
- Checked the night boundary explicitly: hours 00, 01, 02 and 03 are night; 04:00 is day.
- Built the full night-enabled-store × calendar-night grid so that store-nights with zero orders still incur the ₹2,300 fixed cost.
- Reconciled city-level net GMV and night contribution totals back to the overall totals.
- Compared experiment arms at assigned-customer level, retained zero-order assigned users, used Welch tests and bootstrap confidence intervals, and inspected weekly treatment-control gaps.

## One place AI was wrong
An early AI-generated version described the novelty analysis as weekly but grouped observations by calendar date. That would have produced a daily trend mislabeled as weekly. The code was corrected to aggregate by ISO week and the output now contains eight weekly observations per experiment arm. The first observed treatment-control night-order gap was about 0.029 night orders per assigned user and had narrowed to approximately zero by the final week.

## Important data limitation
The supplied files do not contain app sessions, impressions or checkout starts. Therefore true conversion cannot be measured. The experiment reports the share of assigned users with at least one delivered order as an explicitly labeled orderer-rate proxy.
