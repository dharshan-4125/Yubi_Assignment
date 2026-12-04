"""Domain-specific exceptions for BondForge."""

from typing import Any, Dict, Optional


class BondForgeError(Exception):
    """Base exception for all BondForge domain errors."""

    status_code: int = 400
    error_code: str = "BONDFORGE_ERROR"

    def __init__(
        self,
        message: str,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if error_code:
            self.error_code = error_code
        self.details = details or {}


class ValidationError(BondForgeError):
    status_code = 422
    error_code = "VALIDATION_ERROR"


class UnsupportedConventionError(BondForgeError):
    status_code = 422
    error_code = "UNSUPPORTED_CONVENTION"


class ScheduleGenerationError(BondForgeError):
    status_code = 422
    error_code = "SCHEDULE_GENERATION_ERROR"


class PricingError(BondForgeError):
    status_code = 422
    error_code = "PRICING_ERROR"


class SolverConvergenceError(BondForgeError):
    status_code = 422
    error_code = "SOLVER_CONVERGENCE_ERROR"


class MarketDataError(BondForgeError):
    status_code = 422
    error_code = "MARKET_DATA_ERROR"


class DuplicateInstrumentError(BondForgeError):
    status_code = 409
    error_code = "DUPLICATE_INSTRUMENT"


class NotFoundError(BondForgeError):
    status_code = 404
    error_code = "NOT_FOUND"
