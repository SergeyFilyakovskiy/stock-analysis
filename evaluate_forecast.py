"""Оценка качества прогнозов на дневных CSV из Kaggle-датасета (archive(1)).

Walk-forward: модель обучается на истории до точки отсечения и предсказывает
horizon дней вперёд; прогноз сравнивается с фактически наступившими ценами.
Метрики: MAE / RMSE / MAPE / direction accuracy (в ценовой шкале).

Запуск (venv forecast-service, без БД и сети):
    services/forecast-service/.venv/bin/python evaluate_forecast.py \
        --tickers AAPL,MSFT,TSLA --horizon 10 --origins 3

Выход: reports/kaggle_evaluation.csv, reports/kaggle_evaluation.svg
(один график: факт против прогнозов трёх моделей на последнем отсечении),
таблица в stdout.
"""

import argparse
import csv
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "services" / "forecast-service"))

from app.application.services.prediction import predict_points  # noqa: E402
from app.application.services.trainers import train_model  # noqa: E402
from app.domain.entities import OHLCVBar  # noqa: E402

MODELS = ["naive", "arima", "hgb"]
COLORS = {"naive": "#9ca3af", "arima": "#2563eb", "hgb": "#16a34a"}


def load_bars(data_dir: Path, ticker: str) -> list[OHLCVBar]:
    path = data_dir / ticker[0].upper() / f"{ticker.upper()}.csv"
    bars = []
    with open(path) as f:
        for row in csv.DictReader(f):
            ts = datetime.fromtimestamp(int(row["timestamp"]), tz=timezone.utc)
            bars.append(OHLCVBar(
                timestamp=ts.date(),
                open=Decimal(row["open"]), high=Decimal(row["high"]),
                low=Decimal(row["low"]), close=Decimal(row["close"]),
                volume=int(row["volume"]),
            ))
    bars.sort(key=lambda b: b.timestamp)
    return bars[-1200:]


def evaluate(ticker: str, bars: list[OHLCVBar], horizon: int, origins: int):
    n = len(bars)
    minimum = max(250, n - horizon * origins)
    cutoffs = np.linspace(minimum, n - horizon, origins, dtype=int)
    rows, last = [], None
    for cutoff in cutoffs:
        history, future = bars[:cutoff], bars[cutoff:cutoff + horizon]
        base = float(history[-1].close)
        actual = [float(b.close) for b in future]
        preds = {}
        for model in MODELS:
            result = train_model(model, history, horizon)
            points = predict_points(result.artifact, history, horizon)
            preds[model] = [float(p.price) for p in points]
        last = (history[-1].timestamp, actual, preds)
        for model in MODELS:
            pred = preds[model]
            err = [p - a for p, a in zip(pred, actual)]
            rows.append({
                "ticker": ticker, "model": model, "cutoff": str(history[-1].timestamp),
                "horizon": 0,
                "mae": float(np.mean(np.abs(err))),
                "rmse": float(np.sqrt(np.mean(np.square(err)))),
                "mape": float(np.mean([abs(e) / a for e, a in zip(err, actual) if a]) * 100),
                "direction_accuracy": float(np.mean(
                    np.sign(np.array(pred) - base) == np.sign(np.array(actual) - base)
                )),
            })
    return rows, last


def write_svg(last, ticker: str, horizon: int, path: Path) -> None:
    base_date, actual, preds = last
    series = {"actual": actual, **preds}
    values = [v for s in series.values() for v in s]
    lo, hi = min(values), max(values)
    pad = (hi - lo) * 0.1 or 1.0
    lo, hi = lo - pad, hi + pad
    w, h, left, top, right, bottom = 900, 420, 70, 40, 20, 50
    def x(i): return left + i * (w - left - right) / horizon
    def y(v): return top + (hi - v) * (h - top - bottom) / (hi - lo)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" font-family="sans-serif">',
             f'<rect width="{w}" height="{h}" fill="#ffffff"/>',
             f'<text x="{left}" y="24" font-size="15" fill="#111">{ticker}: факт и прогнозы, отсечение {base_date}, горизонт {horizon} дн.</text>']
    for tick in range(5):
        v = lo + (hi - lo) * tick / 4
        parts.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{w - right}" y2="{y(v):.1f}" stroke="#e5e7eb"/>')
        parts.append(f'<text x="{left - 8}" y="{y(v) + 4:.1f}" font-size="11" text-anchor="end" fill="#6b7280">{v:.1f}</text>')
    for i in range(0, horizon + 1, max(1, horizon // 10)):
        parts.append(f'<text x="{x(i):.1f}" y="{h - bottom + 18}" font-size="11" text-anchor="middle" fill="#6b7280">+{i}</text>')
    for name, values_ in series.items():
        color = "#111111" if name == "actual" else COLORS[name]
        width = 2.5 if name == "actual" else 1.8
        pts = " ".join(f"{x(i + 1):.1f},{y(v):.1f}" for i, v in enumerate(values_))
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{width}"/>')
    legend_x = left
    for name in series:
        color = "#111111" if name == "actual" else COLORS[name]
        parts.append(f'<rect x="{legend_x}" y="{h - 16}" width="14" height="4" fill="{color}"/>')
        parts.append(f'<text x="{legend_x + 20}" y="{h - 10}" font-size="12" fill="#111">{name}</text>')
        legend_x += 110
    parts.append("</svg>")
    path.write_text("\n".join(parts))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=str(Path.home() / "Downloads" / "archive(1)"))
    parser.add_argument("--tickers", default="AAPL,MSFT,TSLA")
    parser.add_argument("--horizon", type=int, default=10)
    parser.add_argument("--origins", type=int, default=3)
    args = parser.parse_args()

    out_dir = ROOT / "reports"
    out_dir.mkdir(exist_ok=True)
    all_rows, svg_last, svg_ticker = [], None, None
    for ticker in args.tickers.split(","):
        ticker = ticker.strip().upper()
        bars = load_bars(Path(args.data_dir), ticker)
        rows, last = evaluate(ticker, bars, args.horizon, args.origins)
        all_rows.extend(rows)
        if svg_last is None:
            svg_last, svg_ticker = last, ticker
        print(f"\n{ticker} ({len(bars)} bars, origins={args.origins}, horizon={args.horizon}):")
        for model in MODELS:
            m = [r for r in rows if r["model"] == model]
            print(f"  {model:6} MAE={np.mean([r['mae'] for r in m]):8.3f} "
                  f"RMSE={np.mean([r['rmse'] for r in m]):8.3f} "
                  f"MAPE={np.mean([r['mape'] for r in m]):6.2f}% "
                  f"dir={np.mean([r['direction_accuracy'] for r in m]):.3f}")

    with open(out_dir / "kaggle_evaluation.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        writer.writeheader()
        writer.writerows(all_rows)
    write_svg(svg_last, svg_ticker, args.horizon, out_dir / "kaggle_evaluation.svg")
    print(f"\nCSV: reports/kaggle_evaluation.csv, график: reports/kaggle_evaluation.svg")


if __name__ == "__main__":
    main()
