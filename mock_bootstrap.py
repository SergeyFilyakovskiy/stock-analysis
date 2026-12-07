#!/usr/bin/env python3
"""
Наполнение системы mock-данными для проверки всего функционала
(свечи всех таймфреймов, отчёты с балансом, метрики screener/compare).

Перед запуском включите mock-режим в .env:
    MOCK_DATA_PROVIDERS=1
и пересоздайте контейнеры:
    docker compose up -d --build market-service market-worker fundamental-service fundamental-worker

Использование:
    python3 mock_bootstrap.py

Вернуться к реальным провайдерам: MOCK_DATA_PROVIDERS=0 (или удалить строку)
и снова пересоздать контейнеры.
"""

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(cmd: str) -> str:
    result = subprocess.run(
        cmd, shell=True, cwd=ROOT, capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"ОШИБКА: {cmd}\n{result.stderr.strip()}")
        sys.exit(1)
    return result.stdout.strip()


def mock_enabled() -> bool:
    env_file = ROOT / ".env"
    if not env_file.exists():
        return False
    for line in env_file.read_text().splitlines():
        if line.startswith("MOCK_DATA_PROVIDERS="):
            return line.split("=", 1)[1].strip() in ("1", "true", "True")
    return False


def celery(service: str, task: str) -> None:
    print(f"→ {task}")
    run(
        f"docker compose exec -T {service} "
        f"celery -A app.workers.celery_app call {task}"
    )


def db_count(db: str, table: str) -> int:
    out = run(
        f"docker compose exec -T timescaledb "
        f"psql -U postgres -d {db} -tAc 'SELECT count(*) FROM {table};'"
    )
    return int(out)


def wait_for(db: str, table: str, minimum: int, timeout: int = 180) -> None:
    start = time.time()
    while time.time() - start < timeout:
        count = db_count(db, table)
        print(f"  {db}.{table}: {count}")
        if count >= minimum:
            return
        time.sleep(5)
    print(f"  Предупреждение: за {timeout}с набралось меньше {minimum}")


def seed_indices() -> None:
    print("Справочник рыночных индексов:")
    run(
        "docker compose exec -T timescaledb psql -U postgres -d market_db -c \""
        "INSERT INTO market_indices (index_code, name, description) VALUES "
        "('SPX', 'S&P 500', '500 крупнейших компаний США'), "
        "('NDX', 'NASDAQ 100', '100 крупнейших нефинансовых компаний NASDAQ'), "
        "('DJI', 'Dow Jones', '30 промышленных компаний США'), "
        "('VIX', 'VIX', 'Индекс волатильности CBOE') "
        "ON CONFLICT (index_code) DO NOTHING;\""
    )


def seed_dividends() -> None:
    print("Дивиденды (8 кварталов по дивидендным эмитентам):")
    payers = {
        "AAPL": "0.26", "MSFT": "0.83", "JNJ": "1.30", "KO": "0.51",
        "PEP": "1.42", "XOM": "1.03", "V": "0.59", "MA": "0.76",
        "JPM": "1.50", "INTC": "0.12",
    }
    values = []
    for year in (2025, 2026):
        for month, day in ((2, 10), (5, 10), (8, 10), (11, 10)):
            for ticker, amount in payers.items():
                values.append(
                    f"('{ticker}', '{year}-{month:02d}-{day:02d}', "
                    f"'{year}-{month:02d}-24', {amount})"
                )
    run(
        "docker compose exec -T timescaledb psql -U postgres -d market_db -c \""
        "INSERT INTO dividends (ticker, ex_date, pay_date, amount) VALUES "
        + ", ".join(values)
        + " ON CONFLICT (ticker, ex_date) DO NOTHING;\""
    )


def main() -> None:
    if not mock_enabled():
        print("Mock-режим выключен. Добавьте в .env: MOCK_DATA_PROVIDERS=1")
        print("Затем: docker compose up -d --build market-service market-worker fundamental-service fundamental-worker")
        sys.exit(1)

    seed_indices()
    seed_dividends()

    print("Наполнение рыночных данных (дневные бары за 120 дней + последние 7 дней):")
    celery("market-worker", "workers.fetch_daily_bars")
    celery("market-worker", "workers.fetch_all_prices")
    wait_for("market_db", "price_history", 1000)

    print("Импорт финансовых отчётов (годовые + квартальные, с балансом):")
    celery("fundamental-worker", "app.workers.report_importer.import_all_tickers")
    wait_for("analysis_db", "financial_reports", 100)

    print("Расчёт метрик (P/E, ROE, маржи, market cap, сектора):")
    celery("fundamental-worker", "app.workers.report_importer.calculate_all_metrics")
    wait_for("analysis_db", "financial_metrics", 20)

    print("\nГотово. Проверьте в интерфейсе:")
    print("  • График: все таймфреймы 1m–1W (intraday — в пределах последних дней)")
    print("  • Screener: фильтры P/E, ROE, Debt/Equity, сектор")
    print("  • Compare: P/E, P/S, ROE, ROA, маржи, Debt/Equity, Market Cap")
    print("\nАдреса сервисов: python3 show_urls.py")


if __name__ == "__main__":
    main()
