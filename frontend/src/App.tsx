import React, { useEffect, useState } from "react";
import { Layout, type PageId } from "./components/Layout";
import { DashboardPage } from "./pages/DashboardPage";
import { BondExplorerPage } from "./pages/BondExplorerPage";
import { PricingWorkbenchPage } from "./pages/PricingWorkbenchPage";
import { RiskAnalyticsPage } from "./pages/RiskAnalyticsPage";
import { CashFlowExplorerPage } from "./pages/CashFlowExplorerPage";
import { MarketDataPage } from "./pages/MarketDataPage";
import { ScenarioAnalysisPage } from "./pages/ScenarioAnalysisPage";
import { PerformanceMonitorPage } from "./pages/PerformanceMonitorPage";

export function App() {
  const [page, setPage] = useState<PageId>("dashboard");
  const [selectedBondId, setSelectedBondId] = useState<string>("UST-10Y-2034");
  const [dark, setDark] = useState(true);

  useEffect(() => {
    const root = document.documentElement;
    if (dark) {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
  }, [dark]);

  const handleSelectBond = (bondId: string) => {
    setSelectedBondId(bondId);
    setPage("workbench");
  };

  return (
    <Layout
      activePage={page}
      onNavigate={setPage}
      dark={dark}
      onToggleTheme={() => setDark((d) => !d)}
    >
      {page === "dashboard" && <DashboardPage onSelectBond={handleSelectBond} />}
      {page === "explorer" && <BondExplorerPage onSelectBond={handleSelectBond} />}
      {page === "workbench" && <PricingWorkbenchPage selectedBondId={selectedBondId} />}
      {page === "risk" && <RiskAnalyticsPage selectedBondId={selectedBondId} />}
      {page === "cashflows" && <CashFlowExplorerPage selectedBondId={selectedBondId} />}
      {page === "market-data" && <MarketDataPage />}
      {page === "scenarios" && <ScenarioAnalysisPage selectedBondId={selectedBondId} />}
      {page === "performance" && <PerformanceMonitorPage />}
    </Layout>
  );
}

export default App;
