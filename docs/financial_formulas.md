# BondForge Financial Formulas & Mathematical Specification

All contractual cash-flow amounts and final monetary outputs use `decimal.Decimal` (28 digits precision, `ROUND_HALF_EVEN` for display/settlement rounding) unless explicitly noted for vectorized batch numerical routines, which are validated against `Decimal` reference outputs within `1e-8`.

---

## 1. Discounted Cash-Flow (DCF) Valuation

For a fixed-rate bond with $N$ remaining cash flows $CF_1, \dots, CF_N$ at payment dates $d_1, \dots, d_N$ after settlement date $d_s$, let $t_i$ be the year fraction from $d_s$ to $d_i$ under the bond's day-count convention, and $m$ be the compounding frequency per year ($m \in \{1, 2, 4, 12\}$).

### Periodic Compounding (Standard Street Convention)
$$P_{\text{dirty}} = \sum_{i=1}^{N} \frac{CF_i}{\left(1 + \frac{y}{m}\right)^{m \cdot t_i}}$$

### Continuous Compounding (Supported Convention Option)
$$P_{\text{dirty}} = \sum_{i=1}^{N} CF_i \cdot e^{-y \cdot t_i}$$

### Annual Compounding
$$P_{\text{dirty}} = \sum_{i=1}^{N} \frac{CF_i}{(1 + y)^{t_i}}$$

Where:
- $CF_i = C_i$ for $i < N$, and $CF_N = C_N + R$ where $R$ is the redemption value (typically equal to Face Value $F$).
- For a regular coupon period of length $\Delta \tau_i$ (or $1/m$ under regular periodic schedule):
  $$C_i = F \cdot c \cdot \alpha_i$$
  where $c$ is the annual coupon rate and $\alpha_i$ is the accrual year fraction for period $i$ under the bond's day-count convention (for regular street-convention bonds, $\alpha_i = 1/m$; for Actual/Actual or stub periods, $\alpha_i = \text{DCF}(d_{i-1}, d_i)$).
- Zero-coupon bonds ($c = 0$ or frequency `ZERO`): $N = 1$, $CF_1 = R$ at maturity.

---

## 2. Accrued Interest, Dirty Price, and Clean Price

Let $d_{\text{prev}}$ be the previous coupon date (or issue date if in the first period) and $d_{\text{next}}$ be the next coupon date following $d_s$.

$$AI = F \cdot c \cdot \text{DCF}(d_{\text{prev}}, d_s, d_{\text{prev}}, d_{\text{next}})$$

Note: If $d_s = d_{\text{prev}}$ (settlement on a coupon date) or $c = 0$ (zero-coupon), then $AI = 0$.

$$P_{\text{clean}} = P_{\text{dirty}} - AI$$

Invariant: $P_{\text{clean}} + AI = P_{\text{dirty}}$ holds identically.

---

## 3. Yield-to-Maturity (YTM)

Given a target price $P^*$ (either clean or dirty; if clean, converted via $P^*_{\text{dirty}} = P^*_{\text{clean}} + AI$):

Find $y \in [y_{\min}, y_{\max}]$ (default $[-0.50, 2.00]$, i.e. $-50\%$ to $+200\%$, respecting $1 + y/m > 0$ so $y > -m$) such that:
$$f(y) = P_{\text{dirty}}(y) - P^*_{\text{dirty}} = 0$$

Solver:
1. **Safeguarded Newton-Raphson**: Uses analytical derivative $f'(y) = \frac{d P_{\text{dirty}}}{d y}$ within a bracket $[a, b]$. If a Newton step exits $[a, b]$ or fails to reduce $|f(y)|$ sufficiently, falls back to bisection.
2. **Brent's Method (Fallback / Bracketed)**: Guaranteed superlinear convergence whenever $f(a) \cdot f(b) \le 0$.
3. **Diagnostics**: Returns `status` (`CONVERGED`, `BRACKET_FAILED`, `MAX_ITER_EXCEEDED`, `INVALID_DOMAIN`, `NON_MONOTONIC_WARNING`), iteration count, residual $|f(y)|$, and bracket bounds.

---

## 4. Risk & Sensitivity Analytics

### Macaulay Duration ($D_{\text{Mac}}$)
$$D_{\text{Mac}} = \frac{1}{P_{\text{dirty}}} \sum_{i=1}^{N} t_i \cdot PV(CF_i)$$

### Modified Duration ($D_{\text{Mod}}$)
For periodic compounding ($m$):
$$D_{\text{Mod}} = \frac{D_{\text{Mac}}}{1 + \frac{y}{m}}$$
For continuous compounding:
$$D_{\text{Mod}} = D_{\text{Mac}}$$

### Dollar Value of 01 (DV01)
Dollar price change for a 1 basis point ($0.0001$) decrease in yield:
$$\text{DV01} = -\frac{\partial P}{\partial y} \times 10^{-4} \approx \frac{P(y - 0.0001) - P(y + 0.0001)}{2}$$
Both analytical ($D_{\text{Mod}} \cdot P_{\text{dirty}} \cdot 10^{-4}$) and central-difference numerical DV01 are supported and cross-checked.

### Convexity ($C$)
For periodic compounding ($m$):
$$C = \frac{1}{P_{\text{dirty}} \cdot (1 + y/m)^2} \sum_{i=1}^{N} t_i \left(t_i + \frac{1}{m}\right) PV(CF_i)$$
And numerical second-derivative validation:
$$C_{\text{num}} = \frac{P(y + \Delta y) - 2 P(y) + P(y - \Delta y)}{P_{\text{dirty}} \cdot (\Delta y)^2}$$

### Current Yield
$$y_{\text{curr}} = \frac{F \cdot c}{P_{\text{clean}}}$$
(Undefined / returns `None` with diagnostic if $P_{\text{clean}} \le 0$ or $c = 0$.)

---

## 5. Price Elasticity of Demand (Analytical Domain Model)

Treated as a **configurable analytical demand model**, separate from contractual bond valuation.

### Constant-Elasticity (Isoelastic) Demand Function
$$Q(P) = Q_0 \cdot \left(\frac{P}{P_0}\right)^{-\varepsilon}$$
Where:
- $Q_0 > 0$: baseline demand at reference price $P_0 > 0$.
- $\varepsilon \in \mathbb{R}$: price elasticity parameter ($\varepsilon > 0$ implies demand falls as price rises).

Point elasticity:
$$\text{Elasticity}(P) = -\frac{dQ}{dP} \cdot \frac{P}{Q} = \varepsilon$$

### Linear-Yield / Log-Price Hybrid Model (Optional Market-Condition Adjusted)
$$Q(P, y, s) = Q_0 \cdot \left(\frac{P}{P_0}\right)^{-\varepsilon} \cdot \exp\big(\beta (y - y_0) - \gamma s\big)$$
where $\beta$ captures yield-seeking demand sensitivity and $\gamma$ captures spread/risk-aversion sensitivity.

**Assumptions & Limitations**:
- Assumes frictionless liquidity and ceteris paribus institutional appetite.
- Constant elasticity $\varepsilon$ is a local approximation; extreme price shocks ($P \to 0$ or $P \gg P_0$) violate linear/isoelastic assumptions.
- Validated numerically via central finite differences: $\varepsilon_{\text{num}} = -\frac{Q(P+h) - Q(P-h)}{2h} \cdot \frac{P}{Q(P)}$.
