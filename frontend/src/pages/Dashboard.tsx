import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { Link } from "react-router-dom";

import { ErrorState, LoadingState } from "../components/common/States";
import SeverityBreakdown from "../components/findings/SeverityBreakdown";
import NewScanModal from "../components/scans/NewScanModal";
import ScanList from "../components/scans/ScanList";
import { card, primaryButton } from "../lib/styles";
import { dashboardService } from "../services/dashboardService";
import { isActive, scanService } from "../services/scanService";

const RECENT_SCANS = 5;
const POLL_INTERVAL = 5_000;

export default function Dashboard() {
  const [modalOpen, setModalOpen] = useState(false);

  const dashboard = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => dashboardService.get(),
    staleTime: 0,
    refetchInterval: ({ state }) =>
      state.data?.active_scans ? POLL_INTERVAL : false,
  });

  const scans = useQuery({
    queryKey: ["scans", "recent"],
    queryFn: () => scanService.getAll({ limit: RECENT_SCANS }),
    staleTime: 0,
    refetchInterval: ({ state }) =>
      state.data?.items.some(isActive) ? POLL_INTERVAL : false,
  });

  const error = dashboard.error ?? scans.error;

  const header = (
    <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Security Overview
        </h1>
        <p className="mt-2 text-sm text-[#A3ADBA]">
          Monitor your repositories and security posture.
        </p>
      </div>

      {dashboard.data?.repositories === 0 ? (
        <Link to="/repositories" className={primaryButton}>
          <Plus size={17} />
          Connect Repository
        </Link>
      ) : (
        <button
          type="button"
          onClick={() => setModalOpen(true)}
          className={primaryButton}
        >
          <Plus size={17} />
          New scan
        </button>
      )}
    </div>
  );

  if (!dashboard.data || !scans.data) {
    return (
      <div className="mx-auto max-w-7xl space-y-8">
        {header}
        {error ? (
          <ErrorState
            title="Failed to load the dashboard"
            error={error}
            onRetry={() => {
              void dashboard.refetch();
              void scans.refetch();
            }}
          />
        ) : (
          <LoadingState label="Loading dashboard..." />
        )}
      </div>
    );
  }

  const { repositories, scans: scanCount, active_scans, findings } =
    dashboard.data;

  const statistics = [
    {
      label: "Repositories",
      value: repositories,
      description: "Connected repositories",
      path: "/repositories",
    },
    {
      label: "Total Scans",
      value: scanCount,
      description: active_scans
        ? `${active_scans} in progress`
        : "All security scans",
      path: "/scans",
    },
    {
      label: "Current Findings",
      value: findings.total,
      description: "From the latest completed scans",
      path: "/vulnerabilities",
    },
    {
      label: "Critical Issues",
      value: findings.by_severity.critical,
      description: "Highest severity findings",
      path: "/vulnerabilities?severity=critical",
    },
  ];

  return (
    <div className="mx-auto max-w-7xl space-y-8">
      {header}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {statistics.map((item) => (
          <Link
            key={item.label}
            to={item.path}
            className={`${card} p-5 transition-colors hover:border-[#46515E]`}
          >
            <p className="text-sm text-[#A3ADBA]">{item.label}</p>
            <p className="mt-4 text-3xl font-semibold tabular-nums tracking-tight">
              {item.value}
            </p>
            <p className="mt-2 text-xs text-[#7F8A98]">{item.description}</p>
          </Link>
        ))}
      </section>

      <section className="grid grid-cols-1 items-start gap-4 xl:grid-cols-3">
        <div className={`${card} overflow-hidden xl:col-span-2`}>
          <div className="flex items-center justify-between border-b border-[#303741] px-4 py-4">
            <h2 className="font-medium">Recent scans</h2>
            <Link
              to="/scans"
              className="text-sm text-[#65C99A] hover:text-[#8BE0B6]"
            >
              View all
            </Link>
          </div>

          {scans.data.items.length > 0 ? (
            <ScanList scans={scans.data.items} />
          ) : (
            <div className="flex min-h-56 flex-col items-center justify-center p-6 text-center">
              <p className="text-sm text-[#A3ADBA]">No scan activity yet.</p>
              <p className="mt-2 text-xs text-[#7F8A98]">
                {repositories
                  ? "Start a scan to check your code."
                  : "Connect a repository to start your first security scan."}
              </p>
            </div>
          )}
        </div>

        <div className={`${card} p-4`}>
          <h2 className="mb-3 px-2 font-medium">Findings by Severity</h2>
          <SeverityBreakdown summary={findings} />
        </div>
      </section>

      {modalOpen && <NewScanModal onClose={() => setModalOpen(false)} />}
    </div>
  );
}
