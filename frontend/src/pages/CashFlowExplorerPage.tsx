import React, { useEffect, useState } from "react";
import { api } from "../services/api";
import type { Bond, CashFlowScheduleResponse } from "../types/bond";

export const CashFlowExplorerPage: React.FC<{ selectedBondId: string }> = ({
  selectedBondId,
}) => {
  const [bonds, setBonds] = useState<Bond[]>([]);
  const [bondId, setBondId] = useState(selectedBondId);
  const [schedule, setSchedule] = useState<CashFlowScheduleResponse | null>(null);

  useEffect(() => {
    api.listBonds({ limit: "50" }).then((r) => setBonds(r.items));
  }, []);

  useEffect(() => {
    if (bondId) {
      api.cashflows({ bond_id: bondId }).then(setSchedule);
    }
  }, [bondId]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Cash-Flow Explorer</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Auditable coupon schedule, accrual factors, discount factors, and present values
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

      {schedule && (
        <div className="flex flex-wrap gap-3 text-xs font-mono text-slate-500">
          <span className="px-2.5 py-1 rounded bg-slate-100 dark:bg-slate-800">
            Settlement: {schedule.settlement_date}
          </span>
          <span className="px-2.5 py-1 rounded bg-slate-100 dark:bg-slate-800">
            Hash: {schedule.schedule_hash}
          </span>
          <span className="px-2.5 py-1 rounded bg-slate-100 dark:bg-slate-800">
            Cache Hit: {String(schedule.cache_hit)}
          </span>
        </div>
      )}

      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-3 py-2.5">#</th>
              <th className="px-3 py-2.5">Accrual Start</th>
              <th className="px-3 py-2.5">Accrual End</th>
              <th className="px-3 py-2.5">Payment Date</th>
              <th className="px-3 py-2.5 text-right">Alpha</th>
              <th className="px-3 py-2.5 text-right">Coupon</th>
              <th className="px-3 py-2.5 text-right">Principal</th>
              <th className="px-3 py-2.5 text-right">Total CF</th>
              <th className="px-3 py-2.5 text-right">t (yrs)</th>
              <th className="px-3 py-2.5 text-right">Discount Factor</th>
              <th className="px-3 py-2.5 text-right">PV</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800 font-mono text-xs">
            {schedule?.cash_flows.map((cf) => (
              <tr key={cf.period_index} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                <td className="px-3 py-2">
                  {cf.period_index}
                  {cf.is_stub && (
                    <span className="ml-1 px-1 py-0.5 text-[10px] rounded bg-amber-500/20 text-amber-400">
                      STUB
                    </span>
                  )}
                </td>
                <td className="px-3 py-2">{cf.accrual_start}</td>
                <td className="px-3 py-2">{cf.accrual_end}</td>
                <td className="px-3 py-2">{cf.payment_date}</td>
                <td className="px-3 py-2 text-right">{Number(cf.accrual_factor).toFixed(6)}</td>
                <td className="px-3 py-2 text-right">{Number(cf.coupon_amount).toFixed(4)}</td>
                <td className="px-3 py-2 text-right">{Number(cf.principal_amount).toFixed(2)}</td>
                <td className="px-3 py-2 text-right font-semibold">
                  {Number(cf.total_cash_flow).toFixed(4)}
                </td>
                <td className="px-3 py-2 text-right">
                  {cf.year_fraction_from_settlement != null
                    ? Number(cf.year_fraction_from_settlement).toFixed(5)
                    : "—"}
                </td>
                <td className="px-3 py-2 text-right">
                  {cf.discount_factor != null ? Number(cf.discount_factor).toFixed(6) : "—"}
                </td>
                <td className="px-3 py-2 text-right text-emerald-600 dark:text-emerald-400">
                  {cf.present_value != null ? Number(cf.present_value).toFixed(4) : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
