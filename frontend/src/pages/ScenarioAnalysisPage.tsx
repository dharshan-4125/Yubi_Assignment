import React, { useEffect, useState } from "react";
import { api } from "../services/api";
import type { Bond, ScenarioResultItem } from "../types/bond";

export const ScenarioAnalysisPage: React.FC<{ selectedBondId: string }> = ({
  selectedBondId,
}) => {
  const [bonds, setBonds] = useState<Bond[]>([]);
  const [bondId, setBondId] = useState(selectedBondId);
  const [couponOverrides, setCouponOverrides] = useState("0.035, 0.0425, 0.055");
  const [shifts, setShifts] = useState("-100, -50, 0, 50, 100");
  const [elasticity, setElasticity] = useState("1.25");
  const [results, setResults] = useState<ScenarioResultItem[]>([]);

  useEffect(() => {
    api.listBonds({ limit: "50" }).then((r) => setBonds(r.items));
  }, []);

  const runScenarios = async () => {
    const parsedShifts = shifts
      .split(",")
      .map((s) => parseInt(s.trim(), 10))
      .filter((n) => !Number.isNaN(n));
    const parsedCoupons = couponOverrides
      .split(",")
      .map((s) => parseFloat(s.trim()))
      .filter((n) => !Number.isNaN(n));

    const res = await api.scenarios({
      bond_id: bondId,
      yield_shifts_bps: parsedShifts,
      coupon_rate_overrides: parsedCoupons.length > 0 ? parsedCoupons : undefined,
      elasticity_params: {
        baseline_demand: 1000,
        elasticity: Number(elasticity),
      },
    });
    setResults(res.scenarios);
  };

  useEffect(() => {
    if (bondId) runScenarios();
  }, [bondId]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Scenario & Stress Analysis</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Compare yield shocks, coupon assumptions, risk sensitivities, and demand impact
          </p>
        </div>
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

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 bg-white dark:bg-slate-900 p-4 rounded-lg border border-slate-200 dark:border-slate-800 text-sm">
        <label className="space-y-1">
          <span className="text-xs text-slate-500">Yield Shifts (bps)</span>
          <input
            value={shifts}
            onChange={(e) => setShifts(e.target.value)}
            className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent font-mono"
          />
        </label>
        <label className="space-y-1">
          <span className="text-xs text-slate-500">Coupon Overrides (dec)</span>
          <input
            value={couponOverrides}
            onChange={(e) => setCouponOverrides(e.target.value)}
            className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent font-mono"
          />
        </label>
        <label className="space-y-1">
          <span className="text-xs text-slate-500">Elasticity (ε)</span>
          <input
            type="number"
            step="0.25"
            value={elasticity}
            onChange={(e) => setElasticity(e.target.value)}
            className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent font-mono"
          />
        </label>
        <div className="flex items-end">
          <button
            onClick={runScenarios}
            className="w-full px-4 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-500 text-white font-medium"
          >
            Run Scenarios
          </button>
        </div>
      </div>

      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-3 py-2.5">Scenario</th>
              <th className="px-3 py-2.5 text-right">Yield</th>
              <th className="px-3 py-2.5 text-right">Clean Price</th>
              <th className="px-3 py-2.5 text-right">Dirty Price</th>
              <th className="px-3 py-2.5 text-right">Mod Dur</th>
              <th className="px-3 py-2.5 text-right">DV01</th>
              <th className="px-3 py-2.5 text-right">Convexity</th>
              <th className="px-3 py-2.5 text-right">Est. Demand</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800 font-mono text-xs">
            {results.map((r, idx) => (
              <tr key={idx} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                <td className="px-3 py-2 font-sans font-medium">{r.scenario_name}</td>
                <td className="px-3 py-2 text-right">{(Number(r.yield_value) * 100).toFixed(2)}%</td>
                <td className="px-3 py-2 text-right text-emerald-600 dark:text-emerald-400">
                  {Number(r.clean_price).toFixed(4)}
                </td>
                <td className="px-3 py-2 text-right">{Number(r.dirty_price).toFixed(4)}</td>
                <td className="px-3 py-2 text-right">{Number(r.modified_duration).toFixed(4)}</td>
                <td className="px-3 py-2 text-right">{Number(r.dv01).toFixed(4)}</td>
                <td className="px-3 py-2 text-right">{Number(r.convexity).toFixed(4)}</td>
                <td className="px-3 py-2 text-right">
                  {r.estimated_demand != null ? r.estimated_demand.toFixed(1) : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
