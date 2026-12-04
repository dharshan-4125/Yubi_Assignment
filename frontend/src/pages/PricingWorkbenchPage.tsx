import React, { useEffect, useState } from "react";
import { api } from "../services/api";
import type { Bond, PricingResponse, YieldSolveResponse } from "../types/bond";
import { StatCard } from "../components/StatCard";

export const PricingWorkbenchPage: React.FC<{ selectedBondId: string }> = ({
  selectedBondId,
}) => {
  const [bonds, setBonds] = useState<Bond[]>([]);
  const [bond, setBond] = useState<Bond | null>(null);
  const [yieldInput, setYieldInput] = useState("0.0442");
  const [targetPrice, setTargetPrice] = useState("98.50");
  const [pricing, setPricing] = useState<PricingResponse | null>(null);
  const [ytmRes, setYtmRes] = useState<YieldSolveResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listBonds({ limit: "50" }).then((res) => {
      setBonds(res.items);
      const found = res.items.find((b) => b.bond_id === selectedBondId) || res.items[0];
      if (found) {
        setBond(found);
        setYieldInput(String(found.market_yield ?? "0.05"));
      }
    });
  }, [selectedBondId]);

  const handlePrice = async () => {
    if (!bond) return;
    setError(null);
    try {
      const res = await api.priceBond({ bond, market_yield: Number(yieldInput) });
      setPricing(res);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Pricing error");
    }
  };

  const handleSolveYtm = async () => {
    if (!bond) return;
    setError(null);
    try {
      const res = await api.solveYield({
        bond,
        target_price: Number(targetPrice),
        price_type: "CLEAN",
      });
      setYtmRes(res);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "YTM solve error");
    }
  };

  if (!bond) return <div className="text-sm text-slate-500">Loading workbench...</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Bond Pricing Workbench</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Configure term-sheet conventions, price from yield, or solve YTM from market price
          </p>
        </div>
        <select
          value={bond.bond_id}
          onChange={(e) => {
            const b = bonds.find((x) => x.bond_id === e.target.value);
            if (b) {
              setBond(b);
              setYieldInput(String(b.market_yield ?? "0.05"));
            }
          }}
          className="px-3 py-1.5 text-sm rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono"
        >
          {bonds.map((b) => (
            <option key={b.bond_id} value={b.bond_id}>
              {b.bond_id} — {b.bond_name}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-rose-500/10 border border-rose-500/30 text-rose-400 text-sm">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 p-5 rounded-lg border border-slate-200 dark:border-slate-800 space-y-4">
          <h2 className="text-sm font-semibold">Term-Sheet & Conventions</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-sm">
            <label className="space-y-1">
              <span className="text-xs text-slate-500">Face Value</span>
              <input
                type="number"
                value={bond.face_value}
                onChange={(e) => setBond({ ...bond, face_value: e.target.value })}
                className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent font-mono"
              />
            </label>
            <label className="space-y-1">
              <span className="text-xs text-slate-500">Coupon Rate (dec)</span>
              <input
                type="number"
                step="0.0001"
                value={bond.coupon_rate}
                onChange={(e) => setBond({ ...bond, coupon_rate: e.target.value })}
                className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent font-mono"
              />
            </label>
            <label className="space-y-1">
              <span className="text-xs text-slate-500">Frequency</span>
              <select
                value={bond.coupon_frequency}
                onChange={(e) =>
                  setBond({ ...bond, coupon_frequency: e.target.value as Bond["coupon_frequency"] })
                }
                className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono"
              >
                <option value="ANNUAL">ANNUAL</option>
                <option value="SEMIANNUAL">SEMIANNUAL</option>
                <option value="QUARTERLY">QUARTERLY</option>
                <option value="MONTHLY">MONTHLY</option>
                <option value="ZERO">ZERO</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-xs text-slate-500">Day Count</span>
              <select
                value={bond.day_count_convention}
                onChange={(e) =>
                  setBond({
                    ...bond,
                    day_count_convention: e.target.value as Bond["day_count_convention"],
                  })
                }
                className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono"
              >
                <option value="ACT_ACT_ISDA">ACT_ACT_ISDA</option>
                <option value="ACT_ACT_ICMA">ACT_ACT_ICMA</option>
                <option value="ACT_360">ACT_360</option>
                <option value="ACT_365_FIXED">ACT_365_FIXED</option>
                <option value="THIRTY_360_US">THIRTY_360_US</option>
                <option value="THIRTY_E_360">THIRTY_E_360</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-xs text-slate-500">Business Day</span>
              <select
                value={bond.business_day_convention}
                onChange={(e) =>
                  setBond({
                    ...bond,
                    business_day_convention: e.target.value as Bond["business_day_convention"],
                  })
                }
                className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono"
              >
                <option value="UNADJUSTED">UNADJUSTED</option>
                <option value="FOLLOWING">FOLLOWING</option>
                <option value="MODIFIED_FOLLOWING">MODIFIED_FOLLOWING</option>
                <option value="PRECEDING">PRECEDING</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-xs text-slate-500">Compounding</span>
              <select
                value={bond.compounding_convention}
                onChange={(e) =>
                  setBond({
                    ...bond,
                    compounding_convention: e.target.value as Bond["compounding_convention"],
                  })
                }
                className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono"
              >
                <option value="PERIODIC">PERIODIC</option>
                <option value="ANNUAL">ANNUAL</option>
                <option value="CONTINUOUS">CONTINUOUS</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-xs text-slate-500">Settlement Date</span>
              <input
                type="date"
                value={bond.settlement_date}
                onChange={(e) => setBond({ ...bond, settlement_date: e.target.value })}
                className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent font-mono"
              />
            </label>
            <label className="space-y-1">
              <span className="text-xs text-slate-500">Maturity Date</span>
              <input
                type="date"
                value={bond.maturity_date}
                onChange={(e) => setBond({ ...bond, maturity_date: e.target.value })}
                className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent font-mono"
              />
            </label>
            <label className="space-y-1">
              <span className="text-xs text-slate-500">Market Yield (dec)</span>
              <input
                type="number"
                step="0.0001"
                value={yieldInput}
                onChange={(e) => setYieldInput(e.target.value)}
                className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent font-mono"
              />
            </label>
          </div>
          <div className="pt-2 flex flex-wrap gap-3 items-center">
            <button
              onClick={handlePrice}
              className="px-4 py-2 rounded-md text-sm font-medium bg-emerald-600 hover:bg-emerald-500 text-white"
            >
              Calculate Price
            </button>
            <div className="flex items-center gap-2 ml-auto">
              <input
                type="number"
                step="0.01"
                value={targetPrice}
                onChange={(e) => setTargetPrice(e.target.value)}
                className="w-28 px-2.5 py-1.5 text-sm rounded border border-slate-300 dark:border-slate-700 bg-transparent font-mono"
              />
              <button
                onClick={handleSolveYtm}
                className="px-3 py-2 rounded-md text-sm font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                Solve YTM (Clean)
              </button>
            </div>
          </div>
        </div>

        <div className="space-y-4">
          <StatCard
            label="Clean Price"
            value={pricing ? Number(pricing.clean_price).toFixed(6) : "—"}
            sublabel={pricing ? `Status: ${pricing.status}` : "Run Calculate Price"}
            tone="emerald"
          />
          <StatCard
            label="Dirty Price"
            value={pricing ? Number(pricing.dirty_price).toFixed(6) : "—"}
            sublabel="Clean + Accrued Interest"
          />
          <StatCard
            label="Accrued Interest"
            value={pricing ? Number(pricing.accrued_interest).toFixed(6) : "—"}
            sublabel={`Day Count: ${bond.day_count_convention}`}
          />
          {ytmRes && (
            <StatCard
              label="Solved YTM"
              value={ytmRes.ytm ? `${(Number(ytmRes.ytm) * 100).toFixed(4)}%` : "FAILED"}
              sublabel={`Status: ${ytmRes.status} (${String(ytmRes.diagnostics.iterations ?? 0)} iters)`}
              tone={ytmRes.ytm ? "emerald" : "rose"}
            />
          )}
        </div>
      </div>
    </div>
  );
};
