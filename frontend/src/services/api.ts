import type {
  Bond,
  CashFlowScheduleResponse,
  DurationResponse,
  MarketDataItem,
  MetricsSnapshot,
  PricingResponse,
  ScenarioResultItem,
  SensitivityResponse,
  YieldSolveResponse,
} from "../types/bond";

const BASE = "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ message: res.statusText }));
    throw new Error(err.message || err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

export const api = {
  health: () => request<{ status: string; database: string; version: string }>("/health"),
  metrics: () => request<MetricsSnapshot>("/api/v1/metrics"),
  listBonds: (params?: Record<string, string>) => {
    const qs = params ? "?" + new URLSearchParams(params).toString() : "";
    return request<{ items: Bond[]; total: number }>(`/api/v1/bonds${qs}`);
  },
  createBond: (bond: Bond) =>
    request<Bond>("/api/v1/bonds", { method: "POST", body: JSON.stringify(bond) }),
  priceBond: (payload: { bond_id?: string; bond?: Bond; market_yield?: number }) =>
    request<PricingResponse>("/api/v1/pricing/price", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  solveYield: (payload: {
    bond_id?: string;
    bond?: Bond;
    target_price: number;
    price_type: "CLEAN" | "DIRTY";
  }) =>
    request<YieldSolveResponse>("/api/v1/pricing/yield", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  cashflows: (payload: { bond_id?: string; bond?: Bond; market_yield?: number }) =>
    request<CashFlowScheduleResponse>("/api/v1/pricing/cashflows", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  duration: (payload: { bond_id?: string; bond?: Bond; market_yield?: number }) =>
    request<DurationResponse>("/api/v1/pricing/duration", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  sensitivity: (payload: {
    bond_id?: string;
    bond?: Bond;
    base_yield?: number;
    shift_bps_list?: number[];
    elasticity_params?: {
      baseline_demand: number;
      elasticity: number;
      yield_sensitivity?: number;
      spread_bps?: number;
      spread_sensitivity?: number;
    };
  }) =>
    request<SensitivityResponse>("/api/v1/pricing/sensitivity", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  batchPrice: (payload: {
    items: Array<{ bond_id?: string; bond?: Bond; market_yield?: number }>;
    parallel: boolean;
    use_vectorized: boolean;
  }) =>
    request<{
      total_items: number;
      succeeded: number;
      failed: number;
      elapsed_ms: number;
      throughput_bonds_per_sec: number;
      execution_mode: string;
    }>("/api/v1/pricing/batch", { method: "POST", body: JSON.stringify(payload) }),
  marketData: (params?: Record<string, string>) => {
    const qs = params ? "?" + new URLSearchParams(params).toString() : "";
    return request<{
      mode: string;
      stale_threshold_minutes: number;
      total: number;
      items: MarketDataItem[];
    }>(`/api/v1/market-data${qs}`);
  },
  importMarketDataCsv: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch("/api/v1/market-data/import-csv", {
      method: "POST",
      body: form,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ message: res.statusText }));
      throw new Error(err.message || "CSV import failed");
    }
    return res.json();
  },
  scenarios: (payload: {
    bond_id?: string;
    base_yield?: number;
    yield_shifts_bps: number[];
    coupon_rate_overrides?: number[];
    elasticity_params?: { baseline_demand: number; elasticity: number };
  }) =>
    request<{ bond_id: string; scenarios: ScenarioResultItem[]; status: string }>(
      "/api/v1/scenarios",
      { method: "POST", body: JSON.stringify(payload) }
    ),
};
