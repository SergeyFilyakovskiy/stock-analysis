"""
rebuild hourly/daily caggs on raw price_history

Revision ID: 0003

Иерархические continuous aggregates (1d ← 1h ← 1m) видят только
материализованную часть нижележащей вьюхи: исторические и дневные бары,
загруженные напрямую в price_history, в ohlcv_1d не появлялись.
Пересоздаём ohlcv_1h и ohlcv_1d напрямую над price_history.
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("DROP MATERIALIZED VIEW IF EXISTS ohlcv_1d CASCADE")
    op.execute("DROP MATERIALIZED VIEW IF EXISTS ohlcv_1h CASCADE")

    op.execute("""
        CREATE MATERIALIZED VIEW ohlcv_1h
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 hour', time) AS bucket,
            ticker,
            FIRST(open,  time) AS open,
            MAX(high)          AS high,
            MIN(low)           AS low,
            LAST(close,  time) AS close,
            SUM(volume)        AS volume
        FROM price_history
        GROUP BY bucket, ticker
        WITH NO DATA
    """)

    op.execute("""
        SELECT add_continuous_aggregate_policy(
            'ohlcv_1h',
            start_offset      => INTERVAL '3 hours',
            end_offset        => INTERVAL '1 hour',
            schedule_interval => INTERVAL '1 hour'
        )
    """)

    op.execute("""
        CREATE MATERIALIZED VIEW ohlcv_1d
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 day', time) AS bucket,
            ticker,
            FIRST(open,  time) AS open,
            MAX(high)          AS high,
            MIN(low)           AS low,
            LAST(close,  time) AS close,
            SUM(volume)        AS volume
        FROM price_history
        GROUP BY bucket, ticker
        WITH NO DATA
    """)

    op.execute("""
        SELECT add_continuous_aggregate_policy(
            'ohlcv_1d',
            start_offset      => INTERVAL '3 days',
            end_offset        => INTERVAL '1 day',
            schedule_interval => INTERVAL '1 day'
        )
    """)

    op.execute("CREATE INDEX ON ohlcv_1h (ticker, bucket DESC)")
    op.execute("CREATE INDEX ON ohlcv_1d (ticker, bucket DESC)")


def downgrade():
    # Возвращаем иерархическую цепочку 1d ← 1h ← 1m
    op.execute("DROP MATERIALIZED VIEW IF EXISTS ohlcv_1d CASCADE")
    op.execute("DROP MATERIALIZED VIEW IF EXISTS ohlcv_1h CASCADE")

    op.execute("""
        CREATE MATERIALIZED VIEW ohlcv_1h
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 hour', bucket) AS bucket,
            ticker,
            FIRST(open,   bucket) AS open,
            MAX(high)             AS high,
            MIN(low)              AS low,
            LAST(close,   bucket) AS close,
            SUM(volume)           AS volume
        FROM ohlcv_1m
        GROUP BY time_bucket('1 hour', bucket), ticker
        WITH NO DATA
    """)

    op.execute("""
        SELECT add_continuous_aggregate_policy(
            'ohlcv_1h',
            start_offset      => INTERVAL '3 hours',
            end_offset        => INTERVAL '1 hour',
            schedule_interval => INTERVAL '1 hour'
        )
    """)

    op.execute("""
        CREATE MATERIALIZED VIEW ohlcv_1d
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket('1 day', bucket) AS bucket,
            ticker,
            FIRST(open,   bucket) AS open,
            MAX(high)             AS high,
            MIN(low)              AS low,
            LAST(close,   bucket) AS close,
            SUM(volume)           AS volume
        FROM ohlcv_1h
        GROUP BY time_bucket('1 day', bucket), ticker
        WITH NO DATA
    """)

    op.execute("""
        SELECT add_continuous_aggregate_policy(
            'ohlcv_1d',
            start_offset      => INTERVAL '3 days',
            end_offset        => INTERVAL '1 day',
            schedule_interval => INTERVAL '1 day'
        )
    """)

    op.execute("CREATE INDEX ON ohlcv_1h (ticker, bucket DESC)")
    op.execute("CREATE INDEX ON ohlcv_1d (ticker, bucket DESC)")
