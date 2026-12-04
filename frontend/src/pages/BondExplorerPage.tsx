import React, { useEffect, useState } from "react";
import { Plus, Search } from "lucide-react";
import { api } from "../services/api";
import type { Bond } from "../types/bond";

export const BondExplorerPage: React.FC<{ onSelectBond: (bondId: string) => void }> = ({
  onSelectBond,
}) => {
  const [bonds, setBonds] = useState<Bond[]>([]);
  const [search, setSearch] = useState("");
  const [currency, setCurrency] = useState("");
  const [issuer, setIssuer] = useState("");
  const [minCoupon, setMinCoupon] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [createErr, setCreateErr] = useState<string | null>(null);
  const [newBond, setNewBond] = useState<Bond>({
    bond_id: "NEW-BOND-2032",
    bond_name: "Corporate Note 5.25% 2032",
    issuer: "Yubi Capital",
    currency: "USD",
    face_value: "1000.00",
    coupon_rate: "0.0525",
    coupon_frequency: "SEMIANNUAL",
    issue_date: "2025-01-15",
    settlement_date: "2026-12-07",
    maturity_date: "2032-01-15",
    redemption_value: "1000.00",
    day_count_convention: "THIRTY_360_US",
    business_day_convention: "FOLLOWING",
    holiday_calendar: "US_SIFMA",
    compounding_convention: "PERIODIC",
    price_type: "CLEAN",
    schedule_direction: "BACKWARD",
    stub_type: "SHORT_FIRST",
    end_of_month: false,
    settlement_lag: 2,
    ex_coupon_days: 0,
    market_yield: "0.0500",
  });

  const fetchBonds = async () => {
    const params: Record<string, string> = {};
    if (search) params.search = search;
    if (currency) params.currency = currency;
    if (issuer) params.issuer = issuer;
    if (minCoupon) params.min_coupon = String(Number(minCoupon) / 100);
    const res = await api.listBonds(params);
    setBonds(res.items);
  };

  useEffect(() => {
    fetchBonds();
  }, [search, currency, issuer, minCoupon]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateErr(null);
    try {
      await api.createBond(newBond);
      setShowCreate(false);
      await fetchBonds();
    } catch (err: unknown) {
      setCreateErr(err instanceof Error ? err.message : "Creation failed");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Bond Explorer</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Search, filter, and register fixed-income instruments
          </p>
        </div>
        <button
          onClick={() => setShowCreate(!showCreate)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium bg-emerald-600 hover:bg-emerald-500 text-white"
        >
          <Plus className="w-4 h-4" /> Register Bond
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 bg-white dark:bg-slate-900 p-4 rounded-lg border border-slate-200 dark:border-slate-800">
        <div className="relative">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search ID, name, issuer..."
            className="w-full pl-9 pr-3 py-1.5 text-sm rounded-md border border-slate-300 dark:border-slate-700 bg-transparent"
          />
        </div>
        <input
          value={issuer}
          onChange={(e) => setIssuer(e.target.value)}
          placeholder="Filter issuer..."
          className="px-3 py-1.5 text-sm rounded-md border border-slate-300 dark:border-slate-700 bg-transparent"
        />
        <select
          value={currency}
          onChange={(e) => setCurrency(e.target.value)}
          className="px-3 py-1.5 text-sm rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
        >
          <option value="">All Currencies</option>
          <option value="USD">USD</option>
          <option value="INR">INR</option>
          <option value="EUR">EUR</option>
        </select>
        <input
          type="number"
          step="0.25"
          value={minCoupon}
          onChange={(e) => setMinCoupon(e.target.value)}
          placeholder="Min coupon (%)..."
          className="px-3 py-1.5 text-sm rounded-md border border-slate-300 dark:border-slate-700 bg-transparent"
        />
      </div>

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="bg-white dark:bg-slate-900 p-4 rounded-lg border border-slate-200 dark:border-slate-800 space-y-3"
        >
          <h2 className="text-sm font-semibold">New Bond Instrument</h2>
          {createErr && <div className="text-xs text-rose-400">{createErr}</div>}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
            <input
              value={newBond.bond_id}
              onChange={(e) => setNewBond({ ...newBond, bond_id: e.target.value })}
              placeholder="Bond ID"
              className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent"
              required
            />
            <input
              value={newBond.bond_name}
              onChange={(e) => setNewBond({ ...newBond, bond_name: e.target.value })}
              placeholder="Bond Name"
              className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent"
              required
            />
            <input
              value={newBond.issuer}
              onChange={(e) => setNewBond({ ...newBond, issuer: e.target.value })}
              placeholder="Issuer"
              className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent"
              required
            />
            <input
              value={newBond.currency}
              onChange={(e) => setNewBond({ ...newBond, currency: e.target.value })}
              placeholder="Currency"
              maxLength={3}
              className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent"
              required
            />
            <input
              type="number"
              step="0.0001"
              value={newBond.coupon_rate}
              onChange={(e) => setNewBond({ ...newBond, coupon_rate: e.target.value })}
              placeholder="Coupon (decimal)"
              className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent"
              required
            />
            <input
              type="date"
              value={newBond.issue_date}
              onChange={(e) => setNewBond({ ...newBond, issue_date: e.target.value })}
              className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent"
              required
            />
            <input
              type="date"
              value={newBond.settlement_date}
              onChange={(e) => setNewBond({ ...newBond, settlement_date: e.target.value })}
              className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent"
              required
            />
            <input
              type="date"
              value={newBond.maturity_date}
              onChange={(e) => setNewBond({ ...newBond, maturity_date: e.target.value })}
              className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent"
              required
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="px-3 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-3 py-1.5 text-xs rounded bg-emerald-600 text-white"
            >
              Save Instrument
            </button>
          </div>
        </form>
      )}

      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-2.5">Bond ID</th>
              <th className="px-4 py-2.5">Issuer</th>
              <th className="px-4 py-2.5">Ccy</th>
              <th className="px-4 py-2.5 text-right">Face</th>
              <th className="px-4 py-2.5 text-right">Coupon</th>
              <th className="px-4 py-2.5">Frequency</th>
              <th className="px-4 py-2.5">Day Count</th>
              <th className="px-4 py-2.5">Maturity</th>
              <th className="px-4 py-2.5 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {bonds.map((b) => (
              <tr key={b.bond_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                <td className="px-4 py-2.5 font-mono font-medium">{b.bond_id}</td>
                <td className="px-4 py-2.5">{b.issuer}</td>
                <td className="px-4 py-2.5 font-mono">{b.currency}</td>
                <td className="px-4 py-2.5 text-right font-mono">{Number(b.face_value).toFixed(2)}</td>
                <td className="px-4 py-2.5 text-right font-mono">
                  {(Number(b.coupon_rate) * 100).toFixed(2)}%
                </td>
                <td className="px-4 py-2.5 text-xs font-mono">{b.coupon_frequency}</td>
                <td className="px-4 py-2.5 text-xs font-mono">{b.day_count_convention}</td>
                <td className="px-4 py-2.5 font-mono">{b.maturity_date}</td>
                <td className="px-4 py-2.5 text-right">
                  <button
                    onClick={() => onSelectBond(b.bond_id)}
                    className="text-xs px-2.5 py-1 rounded bg-slate-900 dark:bg-emerald-600/20 text-white dark:text-emerald-300"
                  >
                    Open Workbench
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
