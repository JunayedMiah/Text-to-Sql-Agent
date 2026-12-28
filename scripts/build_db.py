"""Build a local DuckDB database from the raw CSV"""

from pathlib import Path

import duckdb
import pandas as pd

CSV_PATH = Path("data/raw/online_retail_II.csv")
DB_PATH = Path("data/shop.duckdb")
GOLD_SQL = Path(__file__).with_name("gold.sql")

ORDERS_SQL = """
create or replace table orders as
select 
    Invoice as invoice,
    StockCode as stock_code,
    regexp_replace(Description, '[^a-zA-Z0-9 ]', '', 'g') as description,
    cast(Quantity as integer) as quantity,
    strptime(InvoiceDate, '%m/%d/%y %H:%M') as invoice_date,
    cast(Price as double) as price,
    cast("Customer ID" as integer) as customer_id,
    Country as country,
    Price * Quantity as total_amount
from raw
where Quantity > 0
    and Price > 0
    and "Customer ID" is not null
    and not starts_with(Invoice, 'C')
"""


def build(raw: pd.DataFrame, con: duckdb.DuckDBPyConnection) -> None:
    con.register("raw", raw)
    con.execute(ORDERS_SQL)
    con.execute(GOLD_SQL.read_text(encoding="utf-8"))
    
    
def main() -> None:
    raw = pd.read_csv(CSV_PATH, encoding="ISO-8859-1", dtype={"Invoice": str, "StockCode": str})
    print(f"Raw rows: {len(raw):,}")
    
    with duckdb.connect(str(DB_PATH)) as con:
        build(raw, con)
        
        rows, orders, customers, revenue, first_order, last_order = con.execute(
            """ 
                select count(*), 
                    count(distinct invoice), 
                    count(distinct customer_id), 
                    sum(total_amount),
                    min(invoice_date),
                    max(invoice_date),
                from orders
            """
        ).fetchone()
    
    print(f"Clean rows:   {rows:,}")
    print(f"Orders:       {orders:,}")
    print(f"Customers:    {customers:,}")
    print(f"Revenue:      {revenue:,.2f}")
    print(f"First Order:  {first_order: %Y-%m-%d}")
    print(f"Last Order:   {last_order: %Y-%m-%d}")


if __name__ == "__main__":
    main()