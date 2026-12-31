-- Gold tables: small, ready-made summaries of the orders table

create or replace table daily_sales AS
select 
    cast(invoice_date as date) as sale_date,
    count(distinct invoice) as total_orders,
    COUNT(DISTINCT customer_id) as active_customers,
    sum(quantity) as total_items_sold, 
    SUM(total_amount) as total_revenue,
    sum(total_amount) / count(DISTINCT invoice) as avg_order_value
from orders
group by 1;

CREATE or REPLACE table product_sales as 
SELECT
    stock_code,
    max(description) as description,
    COUNT(DISTINCT invoice) AS total_orders,
    SUM(quantity) as total_quantity_sold,
    sum(total_amount) as total_revenue,
    count(DISTINCT customer_id) as unique_buyers
from orders
where stock_code not in ('POST', 'M', 'DOT', 'C2', 'BANK CHARGES', 'PADS')
GROUP BY stock_code;

CREATE OR REPLACE TABLE country_sales as 
SELECT
    country,
    COUNT(DISTINCT customer_id) as total_customers,
    COUNT(DISTINCT invoice) as total_orders,
    SUM(total_amount) as total_revenue,
    sum(total_amount) / COUNT(DISTINCT invoice) as avg_order_value
from orders
GROUP BY country;

CREATE OR REPLACE TABLE customer_segments as 
with rfm as (
    SELECT
        customer_id,
        date_diff('day', CAST(MAX(invoice_date) as DATE), 
                    (select CAST(MAX(invoice_date) as date) from orders)) as recency_days,
        COUNT(DISTINCT invoice) as frequency,
        SUM(total_amount) as monetary_value
    FROM orders
    GROUP BY customer_id
),
scored as (
    select 
        *,
        CASE WHEN recency_days <= 30 then 5 WHEN recency_days <= 60 THEN 4
             WHEN recency_days <= 90 then 3 WHEN recency_days <= 100 then 2 else 1 end as r,
        CASE WHEN frequency >= 20 THEN 5 when frequency >= 10 then 4
             WHEN frequency >= 5 THEN 3 WHEN frequency >= 2 THEN 2 else 1 END as f,
        CASE WHEN monetary_value >=5000 then 5 when monetary_value >= 2000 then 4
             WHEN monetary_value >= 1000 then 3 when monetary_value >=500  then 2 ELSE 1 end as m
    FROM rfm
)
SELECT
    customer_id, 
    recency_days,
    frequency,
    monetary_value,
    CASE 
        when r >=4 and f>= 4 and m>=4 then 'Champions'
        when r >=4 and f>= 3 and m>=3 then 'Loyal Customers'
        when r >=3 and f>= 3 and m>=3 then 'Potential Loyalists'
        when r >=4 and f<= 2 and m<=2 then 'New Customer'
        when r <=2 and f>= 4 and m>=4 then 'At Risk'
        when r <=2 and f>= 3 and m>=3 then 'Cannot Lose Them'
        when r >=3 and f>= 2 and m>=2 then 'Promising'
        when r <=2 and f<= 2 and m<=2 then 'Hibernating'
        else 'Others'
    end as customer_segment
from scored;

-- Comments: the LLM reads these together with the column names

comment on table orders is 'One row per product line of an order. One order has many rows, so count orders with count(distinct invoice)';
comment on column orders.invoice is 'Order number';
comment on column orders.stock_code is 'Product code. POST, M, DOT, C2, BANK CHARGES and PADS are fees, not products';
comment on column orders.invoice_date is 'Date and time of the order';
comment on column orders.price is 'Selling price of one item in GBP, not the cost';
comment on column orders.country is 'Country in English, for example Germany, United Kingdom, EIRE(Ireland)';
comment on column orders.total_amount is 'Revenue of this row in GBP (quantity * price)';

comment on table daily_sales is 'One row per day';
comment on table product_sales is 'One row per product, whole period, without fees such as postage';
comment on table country_sales is 'One row per country, whole period';
comment on table customer_segments is 'One row per customer, whole period';
comment on column customer_segments.recency_days is 'Days since the last order';
comment on column customer_segments.frequency is 'Number of orders';
comment on column customer_segments.monetary_value is 'Total revenue of this customer in GBP over the whole period, not for a single month';
comment on column customer_segments.customer_segment is 'One of: Champions, Loyal Customers, Potential Loyalists, New Customer, At Risk, Cannot Lose Them, Promising, Hibernating, Others'; 
comment on column country_sales.avg_order_value is 'Average revenue per order (not per row) in GBP. Use this for the average order value';
comment on column daily_sales.avg_order_value is 'Average revenue per order (not per row) on this day in GBP';
comment on column customer_segments.monetary_value is'Total revenue of this customer in GBP over the year, not for a single month';
