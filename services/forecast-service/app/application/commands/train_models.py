import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.model_registry import ModelRegistry
from app.application.services.preprocessing import prepare_history
from app.application.services.trainers import train_model
from app.core.config import settings
from app.infrastructure.grpc.client import MarketServiceClient


logger = logging.getLogger(__name__)


class TrainModelsHandler:
    def __init__(self, session: AsyncSession, market_client: MarketServiceClient | None = None) -> None:
        self.session = session
        self.market_client = market_client or MarketServiceClient()
        self.registry = ModelRegistry(session)

    async def handle(self, ticker: str, model_type: str = "auto") -> list[str]:
        ticker = ticker.upper()
        bars = prepare_history(await self.market_client.get_daily_history(ticker, settings.HISTORY_YEARS))
        model_types = ("naive", "arima", "hgb") if model_type == "auto" else (model_type,)
        model_ids: list[str] = []
        for current_type in model_types:
            try:
                result = train_model(current_type, bars, settings.MAX_HORIZON)
                model = await self.registry.register(ticker, current_type, bars, result)
                model_ids.append(str(model.id))
                await self.session.commit()
            except Exception:
                await self.session.rollback()
                if model_type != "auto":
                    raise
                logger.exception("Could not train %s for %s", current_type, ticker)
        if not model_ids:
            raise RuntimeError(f"No models were trained for {ticker}")
        return model_ids
