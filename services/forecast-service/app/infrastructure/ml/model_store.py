from pathlib import Path

import joblib

from app.core.config import settings


class ModelStore:
    def __init__(self, root: str | None = None) -> None:
        self.root = Path(root or settings.MODEL_STORAGE_PATH)

    def path_for(self, ticker: str, model_type: str, version: int) -> Path:
        return self.root / ticker / f"{model_type}_{version}.joblib"

    def save(self, artifact: dict, ticker: str, model_type: str, version: int) -> str:
        path = self.path_for(ticker, model_type, version)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        joblib.dump(artifact, temporary)
        temporary.replace(path)
        return str(path)

    def load(self, path: str) -> dict:
        return joblib.load(path)
