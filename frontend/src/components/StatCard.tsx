import React from "react";

interface StatCardProps {
  label: string;
  value: string;
  sublabel?: string;
  tone?: "default" | "emerald" | "amber" | "rose";
}

export const StatCard: React.FC<StatCardProps> = ({
  label,
  value,
  sublabel,
  tone = "default",
}) => {
  const toneClass =
    tone === "emerald"
      ? "text-emerald-600 dark:text-emerald-400"
      : tone === "amber"
      ? "text-amber-600 dark:text-amber-400"
      : tone === "rose"
      ? "text-rose-600 dark:text-rose-400"
      : "text-slate-900 dark:text-slate-100";

  return (
    <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
      <div className="text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
        {label}
      </div>
      <div className={`mt-1.5 text-2xl font-mono font-semibold ${toneClass}`}>{value}</div>
      {sublabel && <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">{sublabel}</div>}
    </div>
  );
};
