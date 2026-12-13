"""
seed securities

Revision ID: 0002

Стартовый справочник ликвидных тикеров. Идемпотентно:
ON CONFLICT DO NOTHING позволяет применять повторно.
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

SECURITIES = [
    ("AAPL",  "Apple Inc.",              "NASDAQ", "Technology"),
    ("MSFT",  "Microsoft Corporation",   "NASDAQ", "Technology"),
    ("GOOGL", "Alphabet Inc. Class A",   "NASDAQ", "Technology"),
    ("AMZN",  "Amazon.com Inc.",         "NASDAQ", "Consumer Cyclical"),
    ("NVDA",  "NVIDIA Corporation",      "NASDAQ", "Technology"),
    ("TSLA",  "Tesla Inc.",              "NASDAQ", "Consumer Cyclical"),
    ("META",  "Meta Platforms Inc.",     "NASDAQ", "Technology"),
    ("NFLX",  "Netflix Inc.",            "NASDAQ", "Communication Services"),
    ("AMD",   "Advanced Micro Devices",  "NASDAQ", "Technology"),
    ("INTC",  "Intel Corporation",       "NASDAQ", "Technology"),
    ("JPM",   "JPMorgan Chase & Co.",    "NYSE",   "Financial Services"),
    ("V",     "Visa Inc.",               "NYSE",   "Financial Services"),
    ("MA",    "Mastercard Inc.",         "NYSE",   "Financial Services"),
    ("DIS",   "Walt Disney Company",     "NYSE",   "Communication Services"),
    ("BA",    "Boeing Company",          "NYSE",   "Industrials"),
    ("XOM",   "Exxon Mobil Corporation", "NYSE",   "Energy"),
    ("JNJ",   "Johnson & Johnson",       "NYSE",   "Healthcare"),
    ("PFE",   "Pfizer Inc.",             "NYSE",   "Healthcare"),
    ("KO",    "Coca-Cola Company",       "NYSE",   "Consumer Defensive"),
    ("PEP",   "PepsiCo Inc.",            "NASDAQ", "Consumer Defensive"),
]


def upgrade():
    values = ", ".join(
        "('{t}', '{n}', '{e}', '{s}')".format(t=t, n=n, e=e, s=s)
        for t, n, e, s in SECURITIES
    )
    op.execute(
        f"""
        INSERT INTO securities (ticker, name, exchange, sector)
        VALUES {values}
        ON CONFLICT (ticker) DO NOTHING
        """
    )


def downgrade():
    tickers = ", ".join(f"'{t}'" for t, *_ in SECURITIES)
    op.execute(f"DELETE FROM securities WHERE ticker IN ({tickers})")
