from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from statsmodels.tsa.arima.model import ARIMA

from app.application.services.features import build_features, training_frame
from app.application.services.metrics import MetricValue, average_metrics, calculate_metric
from app.application.services.preprocessing import chronological_split
from app.domain.entities import OHLCVBar
from app.core.config import settings
from app.domain.exceptions import ModelTrainingError


@dataclass
class TrainingResult:
    artifact: dict
    parameters: dict
    metrics: list[MetricValue]
    validation_score: float


def _naive_split_predictions(bars: list[OHLCVBar], horizon: int):
    closes = np.array([float(bar.close) for bar in bars])
    if len(closes) <= horizon:
        return np.array([]), np.array([]), np.array([])
    return closes[horizon:], closes[:-horizon], closes[:-horizon]


def train_naive(bars: list[OHLCVBar], max_horizon: int = 20) -> TrainingResult:
    train, validation, test = chronological_split(bars)
    validation_history = train + validation
    metrics: list[MetricValue] = []
    lower: list[float] = []
    upper: list[float] = []
    for horizon in range(1, max_horizon + 1):
        for split_name, split_bars in (("validation", validation_history), ("test", bars)):
            actual, predicted, baseline = _naive_split_predictions(split_bars, horizon)
            if split_name == "validation":
                actual = actual[-len(validation):]
                predicted = predicted[-len(validation):]
                baseline = baseline[-len(validation):]
                residuals = np.log(actual / predicted)
                alpha = 1.0 - settings.FORECAST_CONFIDENCE_LEVEL
                lower.append(float(np.quantile(residuals, alpha / 2)))
                upper.append(float(np.quantile(residuals, 1 - alpha / 2)))
            else:
                actual = actual[-len(test):]
                predicted = predicted[-len(test):]
                baseline = baseline[-len(test):]
            metrics.append(calculate_metric(split_name, horizon, actual, predicted, baseline))
        train_actual, train_predicted, train_baseline = _naive_split_predictions(train, horizon)
        metrics.append(calculate_metric("train", horizon, train_actual, train_predicted, train_baseline))
    for split_name in ("train", "validation", "test"):
        metrics.append(average_metrics(metrics, split_name))
    validation_score = next(item.rmse for item in metrics if item.split == "validation" and item.horizon == 0)
    return TrainingResult(
        artifact={"kind": "naive", "lower": lower, "upper": upper},
        parameters={"strategy": "last_close"},
        metrics=metrics,
        validation_score=validation_score,
    )


def _fit_arima(bars: list[OHLCVBar], order: tuple[int, int, int]):
    values = np.log(np.array([float(bar.close) for bar in bars], dtype=float))
    return ARIMA(values, order=order).fit()


def train_arima(bars: list[OHLCVBar], max_horizon: int = 20) -> TrainingResult:
    train, validation, test = chronological_split(bars)
    best_order: tuple[int, int, int] | None = None
    best_score = float("inf")
    best_validation = None
    for order in ((0, 1, 1), (1, 1, 0), (1, 1, 1), (2, 1, 1)):
        try:
            fitted = _fit_arima(train, order)
            predicted = np.exp(np.asarray(fitted.forecast(steps=len(validation)), dtype=float))
            actual = np.array([float(bar.close) for bar in validation])
            score = float(np.sqrt(np.mean((predicted - actual) ** 2)))
            if score < best_score:
                best_order, best_score, best_validation = order, score, predicted
        except Exception:
            continue
    if best_order is None or best_validation is None:
        raise ModelTrainingError("No ARIMA configuration could be fitted")

    test_model = _fit_arima(train + validation, best_order)
    test_predicted = np.exp(np.asarray(test_model.forecast(steps=len(test)), dtype=float))
    metrics: list[MetricValue] = []
    baseline = float(train[-1].close)
    test_baseline = float(validation[-1].close)
    for horizon in range(1, max_horizon + 1):
        metrics.append(calculate_metric(
            "validation",
            horizon,
            [float(validation[horizon - 1].close)],
            [best_validation[horizon - 1]],
            [baseline],
        ))
        metrics.append(calculate_metric(
            "test",
            horizon,
            [float(test[horizon - 1].close)],
            [test_predicted[horizon - 1]],
            [test_baseline],
        ))
    train_fitted = _fit_arima(train, best_order)
    train_predicted = np.exp(np.asarray(train_fitted.fittedvalues, dtype=float))
    train_actual = np.array([float(bar.close) for bar in train])
    valid = min(len(train_actual), len(train_predicted))
    metrics.append(calculate_metric(
        "train",
        0,
        train_actual[-valid:],
        train_predicted[-valid:],
        np.roll(train_actual, 1)[-valid:],
    ))
    metrics.append(average_metrics(metrics, "validation"))
    metrics.append(average_metrics(metrics, "test"))
    final_model = _fit_arima(bars, best_order)
    return TrainingResult(
        artifact={"kind": "arima", "model": final_model},
        parameters={"order": best_order, "transformation": "log_close"},
        metrics=metrics,
        validation_score=best_score,
    )


def _fit_hgb_models(bars: list[OHLCVBar], max_horizon: int) -> dict[int, HistGradientBoostingRegressor]:
    models: dict[int, HistGradientBoostingRegressor] = {}
    for horizon in range(1, max_horizon + 1):
        frame = training_frame(bars, horizon)
        if frame.empty:
            raise ModelTrainingError(f"Not enough feature rows for horizon {horizon}")
        model = HistGradientBoostingRegressor(
            loss="squared_error",
            learning_rate=0.05,
            max_iter=100,
            max_leaf_nodes=15,
            l2_regularization=0.1,
            random_state=42,
        )
        model.fit(frame.drop(columns="target"), frame["target"])
        models[horizon] = model
    return models


def _hgb_split_predictions(models, history: list[OHLCVBar], split: list[OHLCVBar], horizon: int):
    features = build_features(history)
    dates = [bar.timestamp for bar in split]
    selected = features.loc[dates].dropna()
    if selected.empty:
        raise ModelTrainingError(f"No validation features for horizon {horizon}")
    predicted_returns = models[horizon].predict(selected)
    close_by_date = {bar.timestamp: float(bar.close) for bar in history}
    history_positions = {bar.timestamp: index for index, bar in enumerate(history)}
    actual, predicted, baseline = [], [], []
    for target_date, predicted_return in zip(selected.index, predicted_returns, strict=True):
        position = history_positions[target_date]
        if position < horizon:
            continue
        base = float(history[position - horizon].close)
        actual.append(close_by_date[target_date])
        predicted.append(base * np.exp(predicted_return))
        baseline.append(base)
    return np.array(actual), np.array(predicted), np.array(baseline)


def train_hgb(bars: list[OHLCVBar], max_horizon: int = 20) -> TrainingResult:
    train, validation, test = chronological_split(bars)
    validation_models = _fit_hgb_models(train, max_horizon)
    test_models = _fit_hgb_models(train + validation, max_horizon)
    metrics: list[MetricValue] = []
    lower: list[float] = []
    upper: list[float] = []
    for horizon in range(1, max_horizon + 1):
        actual, predicted, baseline = _hgb_split_predictions(validation_models, train + validation, validation, horizon)
        metrics.append(calculate_metric("validation", horizon, actual, predicted, baseline))
        residuals = np.log(actual / predicted)
        alpha = 1.0 - settings.FORECAST_CONFIDENCE_LEVEL
        lower.append(float(np.quantile(residuals, alpha / 2)))
        upper.append(float(np.quantile(residuals, 1 - alpha / 2)))

        actual, predicted, baseline = _hgb_split_predictions(test_models, bars, test, horizon)
        metrics.append(calculate_metric("test", horizon, actual, predicted, baseline))

        actual, predicted, baseline = _hgb_split_predictions(validation_models, train, train, horizon)
        metrics.append(calculate_metric("train", horizon, actual, predicted, baseline))
    for split_name in ("train", "validation", "test"):
        metrics.append(average_metrics(metrics, split_name))
    final_models = _fit_hgb_models(bars, max_horizon)
    validation_score = next(item.rmse for item in metrics if item.split == "validation" and item.horizon == 0)
    return TrainingResult(
        artifact={"kind": "hgb", "models": final_models, "lower": lower, "upper": upper},
        parameters={
            "learning_rate": 0.05,
            "max_iter": 100,
            "max_leaf_nodes": 15,
            "l2_regularization": 0.1,
            "target": "log_return",
            "strategy": "direct",
        },
        metrics=metrics,
        validation_score=validation_score,
    )


TRAINERS = {
    "naive": train_naive,
    "arima": train_arima,
    "hgb": train_hgb,
}


def train_model(model_type: str, bars: list[OHLCVBar], max_horizon: int = 20) -> TrainingResult:
    try:
        trainer = TRAINERS[model_type]
    except KeyError as error:
        raise ModelTrainingError(f"Unknown model type: {model_type}") from error
    return trainer(bars, max_horizon)
