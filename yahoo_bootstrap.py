"""Загрузка реальных OHLCV из публичного Yahoo Finance chart API (без ключей).

Режимы:
    daily (по умолчанию) — дневные бары за 4 года по тикерам из securities;
    indices              — дневные бары индексов SPX/DJI/VIX/NDX (+ строки securities);
    intraday             — 1m (7 дней), 5m (60 дней), 1h (730 дней) непересекающимися
                           окнами; дневные бары в этих окнах заменяются, чтобы
                           continuous aggregates не считали объём дважды.

Yahoo блокирует python-клиенты по TLS-fingerprint (429), поэтому запросы
выполняются curl'ом с коротким UA. Скрипт работает на хосте, SQL отдаёт в stdout:

    python3 yahoo_bootstrap.py [daily|indices|intraday] | \
      docker exec -i stock-analysis-timescaledb-1 psql -U postgres -d market_db -v ON_ERROR_STOP=1

Требует MOCK_DATA_PROVIDERS=0, иначе beat перезапишет реальные бары моками.
"""

import json
import subprocess
import sys
import time
from datetime import datetime, time as dtime, timedelta, timezone
from zoneinfo import ZoneInfo

THROTTLE = 5.0
RETRIES = 4
UA = "Mozilla/5.0"
PSQL = ["docker", "exec", "-i", "stock-analysis-timescaledb-1",
        "psql", "-U", "postgres", "-d", "market_db", "-tAc"]
INDEX_SYMBOLS = {"SPX": "^GSPC", "DJI": "^DJI", "VIX": "^VIX", "NDX": "^NDX"}
INDEX_NAMES = {"SPX": "S&P 500", "DJI": "Dow Jones", "VIX": "CBOE Volatility", "NDX": "NASDAQ 100"}


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def curl_json(url: str) -> dict:
    last_error = None
    for attempt in range(RETRIES):
        host = "query2" if attempt % 2 == 0 else "query1"
        try:
            proc = subprocess.run(
                ["curl", "-s", "--max-time", "30", "-H", f"User-Agent: {UA}",
                 url.replace("query1", host)],
                check=True, capture_output=True,
            )
            payload = json.loads(proc.stdout)
            if "chart" not in payload:
                raise ValueError(f"unexpected payload: {proc.stdout[:80]!r}")
            return payload
        except Exception as error:
            last_error = error
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Yahoo fetch failed: {last_error}")


def fetch_bars(symbol: str, range_: str, interval: str, day_norm: bool) -> list[tuple]:
    payload = curl_json(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={range_}&interval={interval}"
    )
    result = payload["chart"]["result"][0]
    quote = result["indicators"]["quote"][0]
    rows: dict = {}
    for ts, o, h, l, c, v in zip(
        result.get("timestamp", []),
        quote["open"], quote["high"], quote["low"], quote["close"], quote["volume"],
    ):
        if None in (o, h, l, c):
            continue
        moment = datetime.fromtimestamp(ts, tz=timezone.utc)
        if day_norm:
            tz = ZoneInfo(result["meta"].get("exchangeTimezoneName", "America/New_York"))
            moment = datetime.combine(moment.astimezone(tz).date(), dtime(0, 0), tzinfo=timezone.utc)
        rows[moment] = (
            moment.isoformat(),
            round(float(o), 4), round(float(h), 4),
            round(float(l), 4), round(float(c), 4),
            int(v or 0),
        )
    return [rows[m] for m in sorted(rows)]


def insert_sql(ticker: str, rows: list[tuple]) -> None:
    values = ",\n".join(
        f"('{ticker}', '{ts}', {o}, {h}, {l}, {c}, {v}, 'yahoo')"
        for ts, o, h, l, c, v in rows
    )
    print("INSERT INTO price_history (ticker, time, open, high, low, close, volume, source) VALUES")
    print(values + ";")


def refresh_sql() -> None:
    # CALL refresh_continuous_aggregate запрещён внутри транзакции — autocommit
    for view in ("ohlcv_1m", "ohlcv_1h", "ohlcv_1d"):
        print(f"CALL refresh_continuous_aggregate('{view}', NULL, NULL);")


def tickers_from_db() -> list[str]:
    return subprocess.run(
        PSQL + ["SELECT ticker FROM securities ORDER BY ticker"],
        check=True, capture_output=True, text=True,
    ).stdout.split()


def mode_daily() -> None:
    total = 0
    for ticker in tickers_from_db():
        if ticker in INDEX_SYMBOLS:
            continue
        rows = fetch_bars(ticker, "4y", "1d", day_norm=True)
        print("BEGIN;")
        print(f"DELETE FROM price_history WHERE ticker = '{ticker}';")
        insert_sql(ticker, rows)
        print("COMMIT;")
        total += len(rows)
        log(f"{ticker:6} {len(rows):5} bars  {rows[0][0][:10]} .. {rows[-1][0][:10]}  close={rows[-1][4]}")
        time.sleep(THROTTLE)
    refresh_sql()
    log(f"DONE daily: {total} bars")


def mode_indices() -> None:
    for code, symbol in INDEX_SYMBOLS.items():
        print(
            "INSERT INTO securities (ticker, name, exchange, sector, is_active) VALUES "
            f"('{code}', '{INDEX_NAMES[code]}', 'INDEX', 'Index', true) "
            "ON CONFLICT (ticker) DO NOTHING;"
        )
        rows = fetch_bars(symbol, "4y", "1d", day_norm=True)
        print("BEGIN;")
        print(f"DELETE FROM price_history WHERE ticker = '{code}';")
        insert_sql(code, rows)
        print("COMMIT;")
        log(f"{code:6} {len(rows):5} bars  close={rows[-1][4]}")
        time.sleep(THROTTLE)
    refresh_sql()
    log("DONE indices")


def mode_intraday() -> None:
    now = datetime.now(timezone.utc)
    cut_1m, cut_5m, cut_1h = now - timedelta(days=7), now - timedelta(days=60), now - timedelta(days=730)
    total = 0
    for ticker in tickers_from_db():
        if ticker in INDEX_SYMBOLS:
            continue
        minute = [r for r in fetch_bars(ticker, "7d", "1m", day_norm=False)
                  if datetime.fromisoformat(r[0]) >= cut_1m]
        time.sleep(THROTTLE)
        five = [r for r in fetch_bars(ticker, "60d", "5m", day_norm=False)
                if cut_5m <= datetime.fromisoformat(r[0]) < cut_1m]
        time.sleep(THROTTLE)
        hour = [r for r in fetch_bars(ticker, "730d", "1h", day_norm=False)
                if cut_1h <= datetime.fromisoformat(r[0]) < cut_5m]
        print("BEGIN;")
        print(f"DELETE FROM price_history WHERE ticker = '{ticker}' AND time >= '{cut_1h.isoformat()}';")
        insert_sql(ticker, minute + five + hour)
        print("COMMIT;")
        total += len(minute) + len(five) + len(hour)
        log(f"{ticker:6} 1m={len(minute)} 5m={len(five)} 1h={len(hour)}")
        time.sleep(THROTTLE)
    refresh_sql()
    log(f"DONE intraday: {total} bars")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "daily"
    {"daily": mode_daily, "indices": mode_indices, "intraday": mode_intraday}[mode]()
