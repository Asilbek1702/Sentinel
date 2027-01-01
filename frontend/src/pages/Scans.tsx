import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useSearchParams } from "react-router-dom";

import Pagination from "../components/common/Pagination";
import Select from "../components/common/Select";
import {
  EmptyState,
  ErrorState,
  LoadingState,
} from "../components/common/States";
import NewScanModal from "../components/scans/NewScanModal";
import ScanList from "../components/scans/ScanList";
import { card, primaryButton } from "../lib/styles";
import { isActive, scanService } from "../services/scanService";

const PAGE_SIZE = 20;
const POLL_INTERVAL = 3_000;

const statuses = [
  "queued",
  "running",
  "completed",
  "failed",
  "cancelled",
] as const;

const statusOptions = [
  { value: "", label: "All statuses" },
  ...statuses.map((status) => ({
    value: status,
    label: status[0].toUpperCase() + status.slice(1),
  })),
];

export default function Scans() {
  const [params, setParams] = useSearchParams();
  const [modalOpen, setModalOpen] = useState(false);

  const status = statuses.find((item) => item === params.get("status"));
  const page = Math.max(1, Math.floor(Number(params.get("page"))) || 1);

  const scans = useQuery({
    queryKey: ["scans", "list", status, page],
    queryFn: () =>
      scanService.getAll({
        status,
        skip: (page - 1) * PAGE_SIZE,
        limit: PAGE_SIZE,
      }),
    placeholderData: keepPreviousData,
    staleTime: 0,
    refetchInterval: (query) =>
      query.state.data?.items.some(isActive) ? POLL_INTERVAL : false,
  });

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Scans</h1>
          <p className="mt-1 text-sm text-[#A3ADBA]">
            Scan history and current progress.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setModalOpen(true)}
          className={primaryButton}
        >
          <Plus size={17} />
          New scan
        </button>
      </div>

      <Select
        label="Status"
        value={status ?? ""}
        options={statusOptions}
        onChange={(value) => setParams(value ? { status: value } : {})}
      />

      {scans.isPending ? (
        <LoadingState label="Loading scans..." />
      ) : scans.isError ? (
        <ErrorState
          title="Failed to load scans"
          error={scans.error}
          onRetry={() => void scans.refetch()}
        />
      ) : scans.data.items.length === 0 ? (
        <EmptyState title="No scans">
          {status || page > 1
            ? "Nothing matches the current filter."
            : "Start your first scan to check a repository."}
        </EmptyState>
      ) : (
        <div className={`${card} overflow-hidden`}>
          <ScanList scans={scans.data.items} />
        </div>
      )}

      {scans.data && (
        <Pagination
          page={page}
          pageSize={PAGE_SIZE}
          total={scans.data.total}
          onChange={(next) =>
            setParams({ ...(status && { status }), page: String(next) })
          }
        />
      )}

      {modalOpen && <NewScanModal onClose={() => setModalOpen(false)} />}
    </div>
  );
}
