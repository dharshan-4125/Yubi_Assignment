import React, { useEffect, useState } from "react";
import { Play, RefreshCw } from "lucide-react";
import { api } from "../services/api";
import type { MetricsSnapshot } from "../types/bond";
import { StatCard } from "../components/StatCard";

export const PerformanceMonitorPage: React.FC = () => {
  const [metrics, setMetrics] = useState<MetricsSnapshot | null>(null);
  const [benchResult, setBenchResult] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

  const load = async () => {
    const m = await api.metrics();
    setMetrics(m);
  };

  useEffect(() => {
    load();
  }, []);

  const runLiveBatch = async (size: number, vectorized: boolean) => {
    setRunning(true);
    setBenchResult(`Running ${size}-bond batch (${vectorized ? "vectorized" : "parallel"})...`);
    try {
      const items = Array.from({ length: size }, (_, i) => ({
        bond_id: "UST-10Y-2034",
        market_yield: 0.04 + (i % 50) * 0.0005,
      }));
      const res = await api.batchPrice({
        items,
        parallel: true,
        use_vectorized: vectorized,
      });
      setBenchResult(
        `[${res.execution_mode}] ${res.succeeded}/${res.total_items} bonds in ${res.elapsed_ms.toFixed(
          2
        )} ms → ${res.throughput_bonds_per_sec.toFixed(0)} bonds/sec`
      );
      await load();
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Performance & Throughput Monitor</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Live latency percentiles (P50 / P95 / P99), batch throughput, and schedule cache telemetry
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            disabled={running}
            onClick={() => runLiveBatch(500, false)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" /> 500 Bonds (Parallel)
          </button>
          <button
            disabled={running}
            onClick={() => runLiveBatch(1000, true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-sky-600 hover:bg-sky-500 text-white disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" /> 1,000 Bonds (Vectorized)
          </button>
          <button
            onClick={load}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium border border-slate-300 dark:border-slate-700"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      </div>

      {benchResult && (
        <div className="p-3 rounded-md bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-sm font-mono">
          {benchResult}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Avg Latency"
          value={metrics ? `${metrics.avg_latency_ms.toFixed(3)} ms` : "—"}
        />
        <StatCard
          label="P50 Latency"
          value={metrics ? `${metrics.p50_latency_ms.toFixed(3)} ms` : "—"}
        />
        <StatCard
          label="P95 Latency"
          value={metrics ? `${metrics.p95_latency_ms.toFixed(3)} ms` : "—"}
          tone="amber"
        />
        <StatCard
          label="P99 Latency"
          value={metrics ? `${metrics.p99_latency_ms.toFixed(3)} ms` : "—"}
        />
        <StatCard
          label="Last Batch Throughput"
          value={metrics ? `${metrics.last_batch_throughput_bps.toFixed(0)} bonds/s` : "—"}
          tone="emerald"
        />
        <StatCard
          label="Cache Hit Rate"
          value={metrics ? `${(metrics.schedule_cache.hit_rate * 100).toFixed(1)}%` : "—"}
          sublabel={`${metrics?.schedule_cache.size ?? 0} / ${metrics?.schedule_cache.maxsize ?? 0} entries`}
        />
        <StatCard
          label="Total Bonds Priced"
          value={metrics ? String(metrics.bonds_priced) : "—"}
        />
        <StatCard
          label="Pricing Errors"
          value={metrics ? String(metrics.pricing_errors) : "—"}
          tone={metrics && metrics.pricing_errors > 0 ? "rose" : "default"}
        />
      </div>
    </div>
  );
};
