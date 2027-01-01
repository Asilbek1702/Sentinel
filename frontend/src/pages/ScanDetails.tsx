import type { ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft, Loader2, XCircle } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { ErrorState, LoadingState } from "../components/common/States";
import FindingsExplorer from "../components/findings/FindingsExplorer";
import ScanStatusBadge from "../components/scans/ScanStatusBadge";
import {
  formatDateTime,
  formatDuration,
  getErrorMessage,
} from "../lib/format";
import { card, secondaryButton } from "../lib/styles";
import { isActive, scanService, scanTypeLabels } from "../services/scanService";

const POLL_INTERVAL = 2_000;

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-[#7F8A98]">{label}</dt>
      <dd className="mt-1 break-words text-sm">{children}</dd>
    </div>
  );
}

export default function ScanDetails() {
  const id = Number(useParams().scanId);
  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: ["scans", "detail", id],
    queryFn: () => scanService.getById(id),
    staleTime: 0,
    refetchInterval: ({ state }) =>
      state.data && isActive(state.data) ? POLL_INTERVAL : false,
  });

  const cancelMutation = useMutation({
    mutationFn: () => scanService.cancel(id),
    // Also after an error: the scan may have finished in the meantime.
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["scans"] }),
  });

  if (query.isPending) return <LoadingState label="Loading scan..." />;

  if (query.isError) {
    return (
      <ErrorState
        title="Failed to load the scan"
        error={query.error}
        onRetry={() => void query.refetch()}
      />
    );
  }

  const scan = query.data;
  const active = isActive(scan);

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <Link
        to="/scans"
        className="inline-flex items-center gap-2 text-sm text-[#A3ADBA] hover:text-white"
      >
        <ArrowLeft size={15} />
        All scans
      </Link>

      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div className="min-w-0">
          <h1 className="truncate text-2xl font-semibold tracking-tight">
            {scan.repository_name}
          </h1>
          <div className="mt-2" aria-live="polite">
            <ScanStatusBadge scan={scan} />
          </div>
        </div>

        {active && (
          <button
            type="button"
            onClick={() => cancelMutation.mutate()}
            disabled={cancelMutation.isPending}
            className={secondaryButton}
          >
            {cancelMutation.isPending && (
              <Loader2 size={16} className="animate-spin" />
            )}
            Cancel scan
          </button>
        )}
      </div>

      {cancelMutation.isError && active && (
        <p role="alert" className="text-sm text-red-400">
          {getErrorMessage(cancelMutation.error)}
        </p>
      )}

      <dl className={`${card} grid grid-cols-2 gap-5 p-5 lg:grid-cols-5`}>
        <Detail label="Type">{scanTypeLabels[scan.scan_type]}</Detail>
        <Detail label="Branch">{scan.branch}</Detail>
        <Detail label="Commit">
          <span className="font-mono" title={scan.commit_hash ?? undefined}>
            {scan.commit_hash?.slice(0, 10) ?? "—"}
          </span>
        </Detail>
        <Detail label="Started">{formatDateTime(scan.started_at)}</Detail>
        <Detail label="Duration">
          {active || scan.finished_at
            ? formatDuration(scan.started_at, scan.finished_at)
            : "—"}
        </Detail>
      </dl>

      {scan.error_message && (
        <div className="flex gap-3 rounded-xl border border-red-500/30 bg-red-500/5 p-4 text-sm">
          <XCircle size={18} className="mt-0.5 shrink-0 text-red-400" />
          <p className="min-w-0 break-words">{scan.error_message}</p>
        </div>
      )}

      {scan.warning_message && (
        <div className="flex gap-3 rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 text-sm">
          <AlertTriangle size={18} className="mt-0.5 shrink-0 text-amber-400" />
          <p className="min-w-0 break-words">{scan.warning_message}</p>
        </div>
      )}

      {active ? (
        <LoadingState
          label={
            scan.status === "queued"
              ? "Waiting for a free worker..."
              : "Downloading and checking the code. Findings appear when the scan finishes."
          }
        />
      ) : scan.status === "completed" ? (
        <section className="space-y-4">
          <h2 className="font-medium">Findings</h2>
          <FindingsExplorer scanId={scan.id} />
        </section>
      ) : (
        scan.status === "failed" && <PartialFindings scanId={scan.id} />
      )}
    </div>
  );
}

/** A failed scan keeps the findings of the tools that succeeded. */
function PartialFindings({ scanId }: { scanId: number }) {
  return (
    <section className="space-y-4">
      <div>
        <h2 className="font-medium">Partial findings</h2>
        <p className="mt-1 text-sm text-[#A3ADBA]">
          The scan did not finish, so an empty list does not mean that the code
          is clean.
        </p>
      </div>
      <FindingsExplorer scanId={scanId} incomplete />
    </section>
  );
}
