import React, { useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../services/api";
import type { Bond, DurationResponse, SensitivityResponse } from "../types/bond";
import { StatCard } from "../components/StatCard";

export const RiskAnalyticsPage: React.FC<{ selectedBondId: string }> = ({
  selectedBondId,
}) => {
  const [bonds, setBonds] = useState<Bond[]>([]);
  const [bondId, setBondId] = useState(selectedBondId);
  const [duration, setDuration] = useState<DurationResponse | null>(null);
  const [sens, setSens] = useState<SensitivityResponse | null>(null);
  const [elasticity, setElasticity] = useState("1.25");

  useEffect(() => {
    api.listBonds({ limit: "50" }).then((r) => setBonds(r.items));
  }, []);

  const runAnalysis = async (id: string) => {
    const [d, s] = await Promise.all([
      api.duration({ bond_id: id }),
      api.sensitivity({
        bond_id: id,
        shift_bps_list: [-200, -150, -100, -50, -25, 0, 25, 50, 100, 150, 200],
        elasticity_params: {
          baseline_demand: 1000,
          elasticity: Number(elasticity),
        },
      }),
    ]);
    setDuration(d);
    setSens(s);
  };

  useEffect(() => {
    if (bondId) runAnalysis(bondId);
  }, [bondId, elasticity]);

  const chartData =
    sens?.points.map((p) => ({
      yieldPct: Number((Number(p.yield_value) * 100).toFixed(2)),
      cleanPrice: Number(Number(p.clean_price).toFixed(4)),
      demand: p.estimated_demand ?? 0,
    })) || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Yield, Risk & Demand Elasticity</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Duration, convexity, DV01, price-yield convexity curve, and analytical demand sensitivity
          </p>
        </div>
        <div className="flex items-center gap-3">
          <label className="text-xs text-slate-500 flex items-center gap-1.5">
            Elasticity (ε):
            <input
              type="number"
              step="0.25"
              value={elasticity}
              onChange={(e) => setElasticity(e.target.value)}
              className="w-20 px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-transparent font-mono text-sm"
            />
          </label>
          <select
            value={bondId}
            onChange={(e) => setBondId(e.target.value)}
            className="px-3 py-1.5 text-sm rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono"
          >
            {bonds.map((b) => (
              <option key={b.bond_id} value={b.bond_id}>
                {b.bond_id}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard
          label="Macaulay Duration"
          value={duration ? `${Number(duration.macaulay_duration).toFixed(4)} yrs` : "—"}
        />
        <StatCard
          label="Modified Duration"
          value={duration ? `${Number(duration.modified_duration).toFixed(4)} yrs` : "—"}
          tone="emerald"
        />
        <StatCard
          label="DV01 (per bond)"
          value={duration ? Number(duration.dv01).toFixed(4) : "—"}
        />
        <StatCard
          label="Convexity"
          value={duration ? Number(duration.convexity).toFixed(4) : "—"}
        />
        <StatCard
          label="Current Yield"
          value={
            duration?.current_yield ? `${(Number(duration.current_yield) * 100).toFixed(2)}%` : "N/A"
          }
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 p-4 rounded-lg border border-slate-200 dark:border-slate-800">
          <h2 className="text-sm font-semibold mb-3">Price-Yield Sensitivity Curve</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                <XAxis dataKey="yieldPct" unit="%" tick={{ fontSize: 11 }} />
                <YAxis domain={["auto", "auto"]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="cleanPrice"
                  name="Clean Price"
                  stroke="#10b981"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 p-4 rounded-lg border border-slate-200 dark:border-slate-800">
          <h2 className="text-sm font-semibold mb-3">Estimated Institutional Demand Q(P)</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                <XAxis dataKey="yieldPct" unit="%" tick={{ fontSize: 11 }} />
                <YAxis domain={["auto", "auto"]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="demand"
                  name="Estimated Demand"
                  stroke="#38bdf8"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};
