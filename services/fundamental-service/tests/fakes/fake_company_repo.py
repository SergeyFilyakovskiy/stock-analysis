from app.domain.entities import Company
from app.domain.interfaces.i_company_repo import ICompanyRepo
from app.domain.exceptions import CompanyNotFoundError


class FakeCompanyRepo(ICompanyRepo):

    def __init__(self, companies: list[Company] | None = None) -> None:
        self._data: dict[str, Company] = {c.ticker: c for c in (companies or [])}

    async def get_by_ticker(self, ticker: str) -> Company | None:
        return self._data.get(ticker)

    async def exists(self, ticker: str) -> bool:
        return ticker in self._data

    async def save(self, company: Company) -> None:
        self._data[company.ticker] = company

    async def get_all_tickers(self) -> list[str]:
        return list(self._data.keys())