import React, { useEffect, useState } from "react";
import { RefreshCw, Zap } from "lucide-react";
import { api } from "../services/api";
import type { Bond, MetricsSnapshot } from "../types/bond";
import { StatCard } from "../components/StatCard";

export const DashboardPage: React.FC<{ onSelectBond: (bondId: string) => void }> = ({
  onSelectBond,
}) => {
  const [metrics, setMetrics] = useState<MetricsSnapshot | null>(null);
  const [bonds, setBonds] = useState<Bond[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [batchMsg, setBatchMsg] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [m, b] = await Promise.all([api.metrics(), api.listBonds({ limit: "20" })]);
      setMetrics(m);
      setBonds(b.items);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const runPortfolioBatch = async () => {
    if (bonds.length === 0) return;
    setBatchMsg("Pricing portfolio...");
    try {
      const res = await api.batchPrice({
        items: bonds.map((b) => ({ bond_id: b.bond_id })),
        parallel: true,
        use_vectorized: false,
      });
      setBatchMsg(
        `Priced ${res.succeeded}/${res.total_items} bonds in ${res.elapsed_ms.toFixed(2)} ms (${res.throughput_bonds_per_sec.toFixed(0)} bonds/sec)`
      );
      await load();
    } catch (e: unknown) {
      setBatchMsg(e instanceof Error ? e.message : "Batch error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Fixed-Income Operations Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time portfolio valuation, pricing latency, and schedule cache telemetry
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={runPortfolioBatch}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium bg-emerald-600 hover:bg-emerald-500 text-white"
          >
            <Zap className="w-4 h-4" /> Price All Portfolio
          </button>
          <button
            onClick={load}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <RefreshCw className="w-4 h-4" /> Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-rose-500/10 border border-rose-500/30 text-rose-400 text-sm">
          {error}
        </div>
      )}
      {batchMsg && (
        <div className="p-3 rounded-md bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-sm font-mono">
          {batchMsg}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Bonds Priced"
          value={metrics ? String(metrics.bonds_priced) : "—"}
          sublabel={`${metrics?.portfolio?.total_bonds ?? 0} instruments in registry`}
          tone="emerald"
        />
        <StatCard
          label="Average Yield"
          value={
            metrics?.portfolio?.average_yield != null
              ? `${(metrics.portfolio.average_yield * 100).toFixed(2)}%`
              : "—"
          }
          sublabel="Portfolio mean market yield"
        />
        <StatCard
          label="Average Clean Price"
          value={
            metrics?.portfolio?.average_clean_price != null
              ? metrics.portfolio.average_clean_price.toFixed(4)
              : "—"
          }
          sublabel="From persisted pricing snapshots"
        />
        <StatCard
          label="Pricing Latency (Avg / P95)"
          value={
            metrics ? `${metrics.avg_latency_ms.toFixed(2)} / ${metrics.p95_latency_ms.toFixed(2)} ms` : "—"
          }
          sublabel={`P99: ${metrics?.p99_latency_ms.toFixed(2) ?? "—"} ms`}
        />
        <StatCard
          label="Batch Throughput"
          value={
            metrics ? `${metrics.last_batch_throughput_bps.toFixed(0)} b/s` : "—"
          }
          sublabel="Last batch execution rate"
          tone="emerald"
        />
        <StatCard
          label="Schedule Cache Hit Rate"
          value={
            metrics ? `${(metrics.schedule_cache.hit_rate * 100).toFixed(1)}%` : "—"
          }
          sublabel={`${metrics?.schedule_cache.hits ?? 0} hits / ${metrics?.schedule_cache.misses ?? 0} misses`}
        />
        <StatCard
          label="Pricing Errors"
          value={metrics ? String(metrics.pricing_errors) : "—"}
          tone={metrics && metrics.pricing_errors > 0 ? "rose" : "default"}
          sublabel="Cumulative validation/solver errors"
        />
        <StatCard
          label="Market Data Timestamp"
          value={
            metrics?.portfolio?.market_data_timestamp
              ? new Date(metrics.portfolio.market_data_timestamp).toISOString().slice(0, 16).replace("T", " ")
              : "—"
          }
          sublabel="Latest UTC snapshot"
        />
      </div>

      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h2 className="text-sm font-semibold">Active Bond Universe</h2>
          <span className="text-xs text-slate-500">Click a bond to inspect in Workbench</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2.5">Bond ID</th>
                <th className="px-4 py-2.5">Name</th>
                <th className="px-4 py-2.5">Issuer</th>
                <th className="px-4 py-2.5">Ccy</th>
                <th className="px-4 py-2.5 text-right">Coupon</th>
                <th className="px-4 py-2.5">Freq</th>
                <th className="px-4 py-2.5">Day Count</th>
                <th className="px-4 py-2.5">Maturity</th>
                <th className="px-4 py-2.5 text-right">Yield</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {loading ? (
                <tr>
                  <td colSpan={9} className="px-4 py-6 text-center text-slate-500">
                    Loading...
                  </td>
                </tr>
              ) : (
                bonds.map((b) => (
                  <tr
                    key={b.bond_id}
                    onClick={() => onSelectBond(b.bond_id)}
                    className="hover:bg-slate-50 dark:hover:bg-slate-800/40 cursor-pointer"
                  >
                    <td className="px-4 py-2.5 font-mono font-medium text-emerald-600 dark:text-emerald-400">
                      {b.bond_id}
                    </td>
                    <td className="px-4 py-2.5">{b.bond_name}</td>
                    <td className="px-4 py-2.5 text-slate-500 dark:text-slate-400">{b.issuer}</td>
                    <td className="px-4 py-2.5 font-mono">{b.currency}</td>
                    <td className="px-4 py-2.5 text-right font-mono">
                      {(Number(b.coupon_rate) * 100).toFixed(2)}%
                    </td>
                    <td className="px-4 py-2.5 text-xs font-mono">{b.coupon_frequency}</td>
                    <td className="px-4 py-2.5 text-xs font-mono">{b.day_count_convention}</td>
                    <td className="px-4 py-2.5 font-mono">{b.maturity_date}</td>
                    <td className="px-4 py-2.5 text-right font-mono">
                      {b.market_yield != null ? `${(Number(b.market_yield) * 100).toFixed(2)}%` : "—"}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
