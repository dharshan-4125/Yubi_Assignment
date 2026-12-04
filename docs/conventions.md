# BondForge Supported Conventions & Rules

BondForge enforces explicit convention objects (`ConventionRegistry`) and rejects unsupported configurations with structured `UnsupportedConventionError` responses.

## 1. Day-Count Conventions

| Code | Name | Formula & Rules |
|---|---|---|
| `ACT_ACT_ISDA` | Actual/Actual (ISDA) | Splits $[d_1, d_2)$ across calendar years: $\sum_{Y} \frac{\text{days in } Y}{\text{days in year } Y}$ where leap year has 366 days and non-leap year has 365 days. |
| `ACT_ACT_ICMA` | Actual/Actual (ICMA) | $\frac{\text{Actual}(d_1, d_2)}{m \cdot \text{Actual}(d_{\text{ref,start}}, d_{\text{ref,end}})}$ using reference coupon period $[d_{\text{ref,start}}, d_{\text{ref,end}})$ and frequency $m$. Falls back to ISDA if no reference period is applicable (e.g., zero-coupon). |
| `ACT_360` | Actual/360 | $\frac{d_2 - d_1}{360}$. Common in money markets and floating-rate benchmarks. |
| `ACT_365_FIXED` | Actual/365 Fixed | $\frac{d_2 - d_1}{365}$. Ignores leap-year denominator changes. |
| `THIRTY_360_US` | 30/360 US (Bond Basis) | $\frac{360(Y_2 - Y_1) + 30(M_2 - M_1) + (D_2 - D_1)}{360}$ with US EOM rules: if $D_1 = 31$ (or Feb EOM), $D_1 \leftarrow 30$; if $D_2 = 31$ and $D_1 \in \{30, 31\}$, $D_2 \leftarrow 30$; if both Feb EOM (when EOM rule active), $D_2 \leftarrow 30$. |
| `THIRTY_E_360` | 30E/360 (Eurobond Basis) | $\frac{360(Y_2 - Y_1) + 30(M_2 - M_1) + (D_2 - D_1)}{360}$ where $D_1 = 31 \Rightarrow 30$ and $D_2 = 31 \Rightarrow 30$ unconditionally. |

## 2. Coupon Frequencies

| Code | Periods / Year ($m$) | Months / Period |
|---|---|---|
| `ANNUAL` | 1 | 12 |
| `SEMIANNUAL` | 2 | 6 |
| `QUARTERLY` | 4 | 3 |
| `MONTHLY` | 12 | 1 |
| `ZERO` | 1 (compounding) / 0 coupons | N/A |

## 3. Business-Day Conventions

| Code | Rule |
|---|---|
| `UNADJUSTED` | Payment dates are not shifted for weekends/holidays. |
| `FOLLOWING` | If non-business day, roll forward to next business day. |
| `MODIFIED_FOLLOWING` | Roll forward unless it crosses into the next calendar month, in which case roll backward. |
| `PRECEDING` | Roll backward to the previous business day. |

## 4. Holiday Calendars

| Code | Description |
|---|---|
| `NONE` | No holiday calendar (all days valid if `UNADJUSTED`, or weekends-only if adjusted). |
| `WEEKEND_ONLY` | Saturdays and Sundays are non-business days. |
| `US_SIFMA` | Weekends + standard US fixed-income holidays (New Year's, MLK, Presidents, Good Friday, Memorial, Juneteenth, Independence, Labor, Columbus, Veterans, Thanksgiving, Christmas). |
| `TARGET2` | Weekends + TARGET2 holidays (New Year's, Good Friday, Easter Monday, Labour Day, Christmas, Boxing Day). |
| `IN_MUMBAI` | Weekends + core Indian fixed-income market holidays (Republic Day, Independence Day, Gandhi Jayanti, Christmas, etc.). |

## 5. Compounding Conventions

| Code | Description |
|---|---|
| `PERIODIC` | Standard $(1 + y/m)^{m \cdot t}$ where $m$ is coupon frequency (or 2 for zero-coupon street convention). |
| `ANNUAL` | $(1 + y)^{t}$ |
| `CONTINUOUS` | $e^{y \cdot t}$ |

## 6. Schedule Generation & Stub Rules

- `BACKWARD`: Generate dates backward from `maturity_date` to `issue_date` (default, standard for bonds). First period may be a short/long stub.
- `FORWARD`: Generate dates forward from `issue_date` to `maturity_date`. Final period may be a short/long stub.
- `stub_type`: `SHORT_FIRST`, `LONG_FIRST`, `SHORT_LAST`, `LONG_LAST`, `NONE` (enforces regular periods).
- `end_of_month`: If `true` and anchor date is month-end (e.g. Feb 28/29 or Apr 30), all unadjusted coupon dates snap to month-end.

## 7. Unsupported Conventions (Explicitly Rejected)

- Floating-rate / indexed coupons (FRNs, inflation-linked)
- Embedded American/Bermudan call/put lattice pricing (optional call/put metadata fields are validated and stored, but DCF pricing is for bullet / option-free cash flows; attempting to price with `option_pricing_enabled=True` raises `UnsupportedConventionError`)
- Multi-currency / dual-currency bonds
- Ex-dividend rules other than standard `ex_coupon_days = 0` or `ex_coupon_days > 0` simple cutoff
