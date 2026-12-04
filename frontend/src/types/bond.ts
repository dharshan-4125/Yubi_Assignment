export type DayCountConvention =
  | "ACT_ACT_ISDA"
  | "ACT_ACT_ICMA"
  | "ACT_360"
  | "ACT_365_FIXED"
  | "THIRTY_360_US"
  | "THIRTY_E_360";

export type CouponFrequency = "ANNUAL" | "SEMIANNUAL" | "QUARTERLY" | "MONTHLY" | "ZERO";
export type BusinessDayConvention = "UNADJUSTED" | "FOLLOWING" | "MODIFIED_FOLLOWING" | "PRECEDING";
export type HolidayCalendarType = "NONE" | "WEEKEND_ONLY" | "US_SIFMA" | "TARGET2" | "IN_MUMBAI";
export type CompoundingConvention = "PERIODIC" | "ANNUAL" | "CONTINUOUS";
export type PriceType = "CLEAN" | "DIRTY";

export interface Bond {
  bond_id: string;
  bond_name: string;
  issuer: string;
  currency: string;
  face_value: string | number;
  coupon_rate: string | number;
  coupon_frequency: CouponFrequency;
  issue_date: string;
  settlement_date: string;
  maturity_date: string;
  redemption_value?: string | number;
  day_count_convention: DayCountConvention;
  business_day_convention: BusinessDayConvention;
  holiday_calendar: HolidayCalendarType;
  compounding_convention: CompoundingConvention;
  price_type: PriceType;
  schedule_direction: "BACKWARD" | "FORWARD";
  stub_type: "NONE" | "SHORT_FIRST" | "LONG_FIRST" | "SHORT_LAST" | "LONG_LAST";
  end_of_month: boolean;
  settlement_lag: number;
  ex_coupon_days: number;
  market_yield?: string | number | null;
}

export interface PricingResponse {
  bond_id: string;
  pricing_timestamp: string;
  input_market_parameters: Record<string, unknown>;
  conventions: Record<string, string>;
  price: string;
  accrued_interest: string;
  clean_price: string;
  dirty_price: string;
  status: string;
  diagnostics: Record<string, unknown>;
}

export interface YieldSolveResponse extends PricingResponse {
  ytm: string | null;
}

export interface DurationResponse extends PricingResponse {
  current_yield: string | null;
  macaulay_duration: string;
  modified_duration: string;
  dv01: string;
  convexity: string;
}

export interface CashFlowItem {
  period_index: number;
  accrual_start: string;
  accrual_end: string;
  payment_date: string;
  accrual_factor: string;
  coupon_amount: string;
  principal_amount: string;
  total_cash_flow: string;
  year_fraction_from_settlement?: string | null;
  discount_factor?: string | null;
  present_value?: string | null;
  is_stub: boolean;
  is_ex_coupon: boolean;
}

export interface CashFlowScheduleResponse {
  bond_id: string;
  settlement_date: string;
  conventions: Record<string, string>;
  schedule_hash: string;
  cache_hit: boolean;
  cash_flows: CashFlowItem[];
}

export interface SensitivityPoint {
  shift_bps: number;
  yield_value: string;
  clean_price: string;
  dirty_price: string;
  price_change_pct: string;
  estimated_demand?: number | null;
  point_elasticity?: number | null;
}

export interface SensitivityResponse extends PricingResponse {
  points: SensitivityPoint[];
}

export interface MarketDataItem {
  id: number;
  instrument_id: string;
  curve_name: string;
  tenor_years: number | null;
  currency: string;
  yield_value: string;
  reference_rate: string | null;
  bid_price: string | null;
  ask_price: string | null;
  timestamp: string;
  source: string;
  is_stale: boolean;
}

export interface ScenarioResultItem {
  scenario_name: string;
  yield_value: string;
  coupon_rate: string;
  clean_price: string;
  dirty_price: string;
  accrued_interest: string;
  modified_duration: string;
  dv01: string;
  convexity: string;
  estimated_demand?: number | null;
}

export interface MetricsSnapshot {
  uptime_seconds: number;
  bonds_priced: number;
  pricing_errors: number;
  avg_latency_ms: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  p99_latency_ms: number;
  throughput_bonds_per_sec: number;
  last_batch_throughput_bps: number;
  schedule_cache: {
    size: number;
    maxsize: number;
    hits: number;
    misses: number;
    hit_rate: number;
  };
  portfolio?: {
    total_bonds: number;
    average_yield: number | null;
    average_clean_price: number | null;
    market_data_timestamp: string | null;
  };
}
