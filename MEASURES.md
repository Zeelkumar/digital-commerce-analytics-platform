# Power BI measures

These formulas come from the project semantic model. Each block is a separate measure. The tables below use their model names.

## fact_sessions

```dax
Sessions =
COUNTROWS(fact_sessions)
```

```dax
Active Customers =
DISTINCTCOUNT(fact_sessions[customer_key])
```

```dax
Page Views =
SUM(fact_sessions[page_views])
```

```dax
Purchase Sessions =
SUM(fact_sessions[purchased])
```

```dax
Session Conversion Rate =
DIVIDE([Purchase Sessions], [Sessions])
```

```dax
Product View Sessions =
SUM(fact_sessions[funnel_view])
```

```dax
Cart Sessions =
SUM(fact_sessions[funnel_cart])
```

```dax
Checkout Sessions =
SUM(fact_sessions[funnel_checkout])
```

```dax
Sequential Purchase Sessions =
SUM(fact_sessions[funnel_purchase])
```

```dax
Product to Purchase Rate =
DIVIDE([Sequential Purchase Sessions], [Product View Sessions])
```

```dax
View to Cart Rate =
DIVIDE([Cart Sessions], [Product View Sessions])
```

```dax
Cart to Checkout Rate =
DIVIDE([Checkout Sessions], [Cart Sessions])
```

```dax
Checkout to Purchase Rate =
DIVIDE([Sequential Purchase Sessions], [Checkout Sessions])
```

```dax
Funnel Sessions =
SWITCH(SELECTEDVALUE('Funnel Stages'[Stage Order]), 1, [Product View Sessions], 2, [Cart Sessions], 3, [Checkout Sessions], 4, [Sequential Purchase Sessions])
```

```dax
Product View Drop-off =
1 - [View to Cart Rate]
```

```dax
Conversion Heat Color =
VAR r = [Session Conversion Rate] RETURN SWITCH(TRUE(), ISBLANK(r), "#F5F1E9", r >= 0.03, "#9BC6BB", r >= 0.02, "#B5D7CD", r >= 0.01, "#D2E7DE", "#EBF2EB")
```

## fact_purchases

```dax
Validated Orders =
COUNTROWS(fact_purchases)
```

```dax
Validated Revenue =
SUM(fact_purchases[revenue_usd])
```

```dax
Average Order Value =
DIVIDE([Validated Revenue], [Validated Orders])
```

```dax
Purchasing Customers =
DISTINCTCOUNT(fact_purchases[customer_key])
```

```dax
Top Country Revenue =
VAR _rank = RANKX(ALLSELECTED(dim_geo[country]), [Validated Revenue], , DESC, DENSE) RETURN IF(_rank <= 10, [Validated Revenue])
```

## fact_product_activity

```dax
Product View Rows =
SUM(fact_product_activity[view_item_rows])
```

```dax
Cart Item Rows =
SUM(fact_product_activity[cart_item_rows])
```

```dax
Cart View Intensity =
DIVIDE([Cart Item Rows], [Product View Rows])
```

## fact_purchase_items

```dax
Item Revenue =
SUM(fact_purchase_items[item_revenue_usd])
```

```dax
Units Sold =
SUM(fact_purchase_items[quantity])
```

```dax
Product Orders =
DISTINCTCOUNT(fact_purchase_items[order_key])
```

```dax
Top Product Revenue =
VAR _rank = RANKX(ALLSELECTED(dim_product[product_name]), [Item Revenue], , DESC, DENSE) RETURN IF(_rank <= 10, [Item Revenue])
```

```dax
Top Product Units =
IF(NOT ISBLANK([Top Product Revenue]), [Units Sold])
```

## customer_summary

```dax
Observed Customers =
COUNTROWS(customer_summary)
```

```dax
Snapshot Purchasers =
CALCULATE(COUNTROWS(customer_summary), KEEPFILTERS(customer_summary[frequency] > 0))
```

```dax
Repeat Customers =
CALCULATE(COUNTROWS(customer_summary), KEEPFILTERS(customer_summary[frequency] >= 2))
```

```dax
Repeat Customer Rate =
DIVIDE([Repeat Customers], [Snapshot Purchasers])
```

```dax
Customer Revenue =
SUM(customer_summary[monetary_usd])
```

```dax
Revenue per Customer =
DIVIDE([Customer Revenue], [Observed Customers])
```

```dax
Snapshot Orders =
SUM(customer_summary[frequency])
```

```dax
Repeat Revenue Share =
DIVIDE(CALCULATE([Customer Revenue], KEEPFILTERS(customer_summary[customer_segment] = "Repeat purchaser")), [Customer Revenue])
```

## customer_cohorts

```dax
Retained Customers =
SUM(customer_cohorts[active_users])
```

```dax
Retention Rate =
DIVIDE(SUM(customer_cohorts[active_users]), SUM(customer_cohorts[cohort_size]))
```

```dax
Retention Heat Color =
VAR r = [Retention Rate] RETURN SWITCH(TRUE(), ISBLANK(r), "#F5F1E9", r >= 0.7, "#86B6AC", r >= 0.1, "#B9D8D0", r >= 0.04, "#D4E8DF", "#E9F0E9")
```
