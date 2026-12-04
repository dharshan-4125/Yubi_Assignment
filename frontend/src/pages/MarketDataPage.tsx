import React, { useEffect, useState } from "react";
import { Upload } from "lucide-react";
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
import type { MarketDataItem } from "../types/bond";

export const MarketDataPage: React.FC = () => {
  const [items, setItems] = useState<MarketDataItem[]>([]);
  const [mode, setMode] = useState("offline_sample");
  const [curveFilter, setCurveFilter] = useState("USD_TREASURY");
  const [uploadMsg, setUploadMsg] = useState<string | null>(null);

  const load = async () => {
    const res = await api.marketData();
    setItems(res.items);
    setMode(res.mode);
  };

  useEffect(() => {
    load();
  }, []);

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await api.importMarketDataCsv(file);
      setUploadMsg(
        `Imported ${res.inserted} records (${res.duplicates_skipped} duplicates skipped, ${res.stale_detected} stale)`
      );
      await load();
    } catch (err: unknown) {
      setUploadMsg(err instanceof Error ? err.message : "Upload failed");
    }
  };

  const curves = Array.from(new Set(items.map((i) => i.curve_name)));
  const curveData = items
    .filter((i) => i.curve_name === curveFilter && i.tenor_years != null)
    .sort((a, b) => (a.tenor_years ?? 0) - (b.tenor_years ?? 0))
    .map((i) => ({
      tenor: i.tenor_years,
      yieldPct: Number((Number(i.yield_value) * 100).toFixed(3)),
    }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Market Data & Yield Curves</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Provider Mode: <span className="font-mono text-emerald-500">{mode}</span> — CSV ingestion,
            provenance, and stale-data detection
          </p>
        </div>
        <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-md text-sm font-medium bg-emerald-600 hover:bg-emerald-500 text-white cursor-pointer">
          <Upload className="w-4 h-4" /> Import CSV
          <input type="file" accept=".csv" onChange={handleFile} className="hidden" />
        </label>
      </div>

      {uploadMsg && (
        <div className="p-3 rounded-md bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-sm font-mono">
          {uploadMsg}
        </div>
      )}

      <div className="bg-white dark:bg-slate-900 p-4 rounded-lg border border-slate-200 dark:border-slate-800 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold">Term Structure Curve</h2>
          <select
            value={curveFilter}
            onChange={(e) => setCurveFilter(e.target.value)}
            className="px-2.5 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono"
          >
            {curves.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={curveData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
              <XAxis dataKey="tenor" unit="Y" tick={{ fontSize: 11 }} />
              <YAxis domain={["auto", "auto"]} unit="%" tick={{ fontSize: 11 }} />
              <Tooltip />
              <Line
                type="monotone"
                dataKey="yieldPct"
                name="Yield (%)"
                stroke="#10b981"
                strokeWidth={2}
                dot={{ r: 4 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-3 py-2.5">Instrument</th>
              <th className="px-3 py-2.5">Curve</th>
              <th className="px-3 py-2.5 text-right">Tenor (Y)</th>
              <th className="px-3 py-2.5">Ccy</th>
              <th className="px-3 py-2.5 text-right">Yield</th>
              <th className="px-3 py-2.5">Ref Rate</th>
              <th className="px-3 py-2.5">Source</th>
              <th className="px-3 py-2.5">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800 font-mono text-xs">
            {items.map((m) => (
              <tr key={m.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                <td className="px-3 py-2 font-medium">{m.instrument_id}</td>
                <td className="px-3 py-2">{m.curve_name}</td>
                <td className="px-3 py-2 text-right">{m.tenor_years ?? "—"}</td>
                <td className="px-3 py-2">{m.currency}</td>
                <td className="px-3 py-2 text-right">
                  {(Number(m.yield_value) * 100).toFixed(3)}%
                </td>
                <td className="px-3 py-2">{m.reference_rate ?? "—"}</td>
                <td className="px-3 py-2">{m.source}</td>
                <td className="px-3 py-2">
                  <span
                    className={`px-1.5 py-0.5 rounded text-[10px] ${
                      m.is_stale
                        ? "bg-amber-500/20 text-amber-400"
                        : "bg-emerald-500/20 text-emerald-400"
                    }`}
                  >
                    {m.is_stale ? "STALE" : "FRESH"}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
