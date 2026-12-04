"""Configurable analytical Price Elasticity of Demand model (separate from valuation)."""

from dataclasses import dataclass
import math
from typing import Dict


@dataclass(frozen=True)
class ElasticityResult:
    price: float
    estimated_demand: float
    analytical_elasticity: float
    numerical_elasticity: float
    derivative_dq_dp: float


class BondDemandModel:
    """
    Configurable analytical demand model:
        Q(P, y, s) = Q0 * (P / P0)^(-epsilon) * exp(beta * (y - y0) - gamma * s_dec)

    Note: This is a configurable analytical model for institutional demand sensitivity,
    not a universal law of fixed-income market microstructure.
    """

    def __init__(
        self,
        baseline_demand: float = 1000.0,
        reference_price: float = 1000.0,
        elasticity: float = 1.25,
        base_yield: float = 0.05,
        yield_sensitivity: float = 0.0,
        spread_bps: float = 0.0,
        spread_sensitivity: float = 0.0,
    ) -> None:
        if baseline_demand <= 0 or reference_price <= 0:
            raise ValueError("baseline_demand and reference_price must be strictly positive.")
        self.q0 = baseline_demand
        self.p0 = reference_price
        self.epsilon = elasticity
        self.y0 = base_yield
        self.beta = yield_sensitivity
        self.spread_bps = spread_bps
        self.gamma = spread_sensitivity

    def demand(self, price: float, yield_val: float | None = None) -> float:
        """Compute estimated demand Q at bond price P."""
        if price <= 0:
            raise ValueError("Bond price must be strictly positive for isoelastic demand.")
        y_eff = self.y0 if yield_val is None else yield_val
        macro_factor = math.exp(
            self.beta * (y_eff - self.y0) - self.gamma * (self.spread_bps / 10000.0)
        )
        return self.q0 * ((price / self.p0) ** (-self.epsilon)) * macro_factor

    def evaluate(self, price: float, yield_val: float | None = None) -> ElasticityResult:
        """Evaluate demand, analytical dQ/dP, and numerical finite-difference elasticity."""
        q = self.demand(price, yield_val)
        dq_dp = -self.epsilon * (q / price)
        analytical_eps = -(dq_dp) * (price / q)

        h = max(price * 1e-5, 1e-6)
        q_up = self.demand(price + h, yield_val)
        q_dn = self.demand(price - h, yield_val)
        num_dq_dp = (q_up - q_dn) / (2.0 * h)
        numerical_eps = -num_dq_dp * (price / q)

        return ElasticityResult(
            price=price,
            estimated_demand=q,
            analytical_elasticity=analytical_eps,
            numerical_elasticity=numerical_eps,
            derivative_dq_dp=dq_dp,
        )

    @staticmethod
    def assumptions_and_limitations() -> Dict[str, str]:
        return {
            "model_type": "Configurable Isoelastic + Macro-Adjusted Analytical Demand",
            "assumptions": "Frictionless execution, constant local elasticity around P0, ceteris paribus liquidity.",
            "limitations": "Breaks down at extreme price shocks (P -> 0) or regime shifts in credit spreads.",
        }
