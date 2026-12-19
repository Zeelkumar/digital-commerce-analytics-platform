# Digital Commerce Analytics

[![View Live Dashboard](https://img.shields.io/badge/View_Live_Dashboard-6742B7?style=for-the-badge&logo=googleanalytics&logoColor=white)](https://zeelkumar.github.io/digital-commerce-analytics-platform/)

[Open the interactive web dashboard](https://zeelkumar.github.io/digital-commerce-analytics-platform/) · [Run the project](RUNBOOK.md) · [Data quality notes](VALIDATION.md)

The browser version uses a fixed, aggregated snapshot. The screenshots below show the separate Power BI report. Both use the same 92-day analysis window.

**Zeelkumar Patel** · BigQuery SQL · Python · pandas · Excel · Power BI · DAX

Where do shoppers leave the purchase journey, and how much revenue comes from people who buy again? I analyzed 4,295,584 events from the Google Merchandise Store’s obfuscated GA4 sample, covering November 1, 2020 through January 31, 2021. All revenue figures are in USD.

![Power BI sales overview showing weekly revenue, device mix and monthly performance](assets/commerce/sales.webp)

## Findings and decisions

**The largest drop occurred before adding to cart.** Of 77,020 sessions with a product view, 62,640 had no subsequent add-to-cart event. This is an ordered session funnel. A shopper may have added or purchased a different product. I would check event tracking and stock availability first, then test clearer size selection and a more visible cart button. The primary metric would be view-to-cart rate, with completed purchases per viewing session as a guardrail.

| Ordered step within one session | Sessions | Advanced from prior step |
|---|---:|---:|
| Viewed a product | 77,020 | — |
| Added to cart | 14,380 | 18.67% |
| Began checkout | 5,187 | 36.07% |
| Purchased | 2,778 | 53.56% |

**Repeat buyers accounted for a disproportionate share of sales.** Within the 92-day window, 436 of 3,692 buyers (11.81%) generated $75,759 (24.70% of validated revenue). I would test a follow-up offer against a holdout group and compare 30-day repurchase rates using equal observation windows.

**December had the most validated revenue.** December produced $157,859 from 2,299 orders. Conversion fell from 1.59% in December to 0.94% in January. I would compare channel mix and returning visitors before attributing the change to the site. There were no validated orders for November 1–10 or January 31, even though those dates had purchase sessions. I would investigate order coverage before drawing seasonal conclusions.

**How reliable are the revenue totals?** I kept validated orders and item sales separate. The net difference was only $79, but 830 orders differed at the item level. The absolute differences sum to $917. This is why I use order revenue for executive reporting and item revenue for product rankings.

## Explore the report

| View | Question |
|---|---|
| [Shopping journey](assets/commerce/journey.webp) | Where do sessions leave the funnel? |
| [Product performance](assets/commerce/products.webp) | Which items and categories generate revenue? |
| [Customer retention](assets/commerce/retention.webp) | How many visitors return in later months? |
| [Acquisition and geography](assets/commerce/acquisition.webp) | How do first-user acquisition media compare across devices? |
| [December filter example](assets/commerce/december.webp) | How do traffic, sales and conversion change for a single month? |

## Data flow

```mermaid
flowchart LR
  A[GA4 public sample] --> B[BigQuery SQL]
  B --> C[Python and pandas]
  C --> D[Quality checks]
  D --> E[Excel reporting]
  D --> F[11 model tables]
  F --> G[Power BI and DAX]
```

The model separates sessions, orders, purchase items and product activity. Five dimensions describe date, device, geography, first-user acquisition and product. Two snapshot tables support customer segments and retention. A separate stage table controls funnel order.

[Review all 40 DAX measures](MEASURES.md) · [Metric definitions and validation](VALIDATION.md)

## Source and scope

[Google’s GA4 sample documentation](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset) · BigQuery source table pattern — `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`, with table suffixes from `20201101` through `20210131`. The source is obfuscated. One person can appear under multiple pseudonymous identifiers. Findings describe this sample and period. The screenshots preserve the report views without distributing the underlying workbook.
