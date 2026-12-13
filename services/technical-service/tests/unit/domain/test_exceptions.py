from app.domain.exceptions import (
    InsufficientDataError, UnknownIndicatorError,
    GrpcClientError, TechnicalAnalysisError,
)

def test_insufficient_data_message():
    exc = InsufficientDataError("RSI", required=15, got=5)
    assert "15" in str(exc) and exc.got == 5

def test_unknown_indicator_message():
    assert "superindicator" in str(UnknownIndicatorError("superindicator"))

def test_hierarchy():
    assert issubclass(InsufficientDataError, TechnicalAnalysisError)
    assert issubclass(UnknownIndicatorError, TechnicalAnalysisError)
    assert issubclass(GrpcClientError,       TechnicalAnalysisError)