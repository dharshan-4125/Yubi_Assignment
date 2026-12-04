import React from "react";
import {
  Activity,
  BarChart3,
  Calculator,
  Database,
  FileSpreadsheet,
  GitBranch,
  Layers,
  Moon,
  Search,
  Sun,
} from "lucide-react";

export type PageId =
  | "dashboard"
  | "explorer"
  | "workbench"
  | "risk"
  | "cashflows"
  | "market-data"
  | "scenarios"
  | "performance";

interface LayoutProps {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  dark: boolean;
  onToggleTheme: () => void;
  children: React.ReactNode;
}

const NAV_ITEMS: Array<{ id: PageId; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: "dashboard", label: "Dashboard", icon: Layers },
  { id: "explorer", label: "Bond Explorer", icon: Search },
  { id: "workbench", label: "Pricing Workbench", icon: Calculator },
  { id: "risk", label: "Yield & Risk", icon: BarChart3 },
  { id: "cashflows", label: "Cash-Flow Explorer", icon: FileSpreadsheet },
  { id: "market-data", label: "Market Data", icon: Database },
  { id: "scenarios", label: "Scenario Analysis", icon: GitBranch },
  { id: "performance", label: "Performance Monitor", icon: Activity },
];

export const Layout: React.FC<LayoutProps> = ({
  activePage,
  onNavigate,
  dark,
  onToggleTheme,
  children,
}) => {
  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <aside className="w-64 shrink-0 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col">
        <div className="h-14 px-4 flex items-center justify-between border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <div className="w-2.5 h-2.5 rounded-sm bg-emerald-500" />
            <span className="font-semibold tracking-tight text-base">BondForge</span>
          </div>
          <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500">
            v1.0
          </span>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onNavigate(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                  active
                    ? "bg-slate-900 text-white dark:bg-emerald-600/20 dark:text-emerald-300 border border-transparent dark:border-emerald-500/30"
                    : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/60"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs text-slate-500">
          <span>Yubi Fixed-Income Engine</span>
          <button
            onClick={onToggleTheme}
            className="p-1.5 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300"
            title="Toggle theme"
          >
            {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 overflow-auto">
        <div className="max-w-7xl mx-auto p-6">{children}</div>
      </main>
    </div>
  );
};
