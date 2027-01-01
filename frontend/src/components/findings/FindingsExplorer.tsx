import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link, useLocation, useSearchParams } from "react-router-dom";

import { card } from "../../lib/styles";
import {
  findingService,
  severities,
  type FindingScope,
  type Severity,
} from "../../services/findingService";
import { repositoryService } from "../../services/repositoryService";
import Pagination from "../common/Pagination";
import Select from "../common/Select";
import { EmptyState, ErrorState, LoadingState } from "../common/States";
import SeverityBadge from "./SeverityBadge";
import { severityStyles } from "./severity";

const PAGE_SIZE = 25;

const toolOptions = [
  { value: "", label: "All tools" },
  { value: "bandit", label: "Bandit" },
  { value: "gitleaks", label: "Gitleaks" },
];

interface FindingsExplorerProps {
  scanId?: number;
  /** The scan failed, so "no findings" must not read as "no problems". */
  incomplete?: boolean;
}

/**
 * Filterable findings of one scan or, without scanId, the current findings of
 * all repositories. Filters live in the URL, so links and "back" keep them.
 */
export default function FindingsExplorer({
  scanId,
  incomplete = false,
}: FindingsExplorerProps) {
  const location = useLocation();
  const [params, setParams] = useSearchParams();

  const severity = severities.find((item) => item === params.get("severity"));
  const tool = toolOptions.find((item) => item.value === params.get("tool"))
    ?.value;
  const repositoryId = Number(params.get("repository")) || undefined;
  const page = Math.max(1, Math.floor(Number(params.get("page"))) || 1);

  const scope: FindingScope = {
    scan_id: scanId,
    repository_id: scanId ? undefined : repositoryId,
    tool: tool || undefined,
    latest_only: scanId ? undefined : true,
  };

  const findings = useQuery({
    queryKey: ["findings", "list", scope, severity, page],
    queryFn: () =>
      findingService.getAll({
        ...scope,
        severity,
        skip: (page - 1) * PAGE_SIZE,
        limit: PAGE_SIZE,
      }),
    placeholderData: keepPreviousData,
    staleTime: 5_000,
  });

  const summary = useQuery({
    queryKey: ["findings", "summary", scope],
    queryFn: () => findingService.getSummary(scope),
    placeholderData: keepPreviousData,
    staleTime: 5_000,
  });

  const repositories = useQuery({
    queryKey: ["repositories", "all"],
    queryFn: () => repositoryService.getAll(),
    enabled: !scanId,
  });

  const setFilter = (name: string, value: string) => {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);

        if (value) next.set(name, value);
        else next.delete(name);

        if (name !== "page") next.delete("page");

        return next;
      },
      { replace: name !== "page" },
    );
  };

  const severityButton = (value: Severity | "", label: string, count?: number) => {
    const selected = (severity ?? "") === value;

    return (
      <button
        key={label}
        type="button"
        aria-pressed={selected}
        onClick={() => setFilter("severity", value)}
        className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm transition ${
          selected
            ? "border-[#65C99A] bg-[#65C99A]/10 text-[#F1F4F7]"
            : "border-[#303741] bg-[#191F27] text-[#A3ADBA] hover:bg-[#222A34]"
        }`}
      >
        {value && (
          <span
            className={`h-2 w-2 rounded-full ${severityStyles[value].bar}`}
          />
        )}
        {label}
        <span className="tabular-nums text-[#7F8A98]">{count ?? "–"}</span>
      </button>
    );
  };

  const filtered = Boolean(severity || tool || (!scanId && repositoryId));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {severityButton("", "All", summary.data?.total)}
        {severities.map((item) =>
          severityButton(
            item,
            severityStyles[item].label,
            summary.data?.by_severity[item],
          ),
        )}
      </div>

      <div className="flex flex-wrap gap-2">
        {!scanId && (
          <Select
            label="Repository"
            value={repositoryId ? String(repositoryId) : ""}
            onChange={(value) => setFilter("repository", value)}
            options={[
              { value: "", label: "All repositories" },
              ...(repositories.data ?? []).map((repository) => ({
                value: String(repository.id),
                label: repository.full_name,
              })),
            ]}
          />
        )}
        <Select
          label="Tool"
          value={tool ?? ""}
          onChange={(value) => setFilter("tool", value)}
          options={toolOptions}
        />
      </div>

      {findings.isPending ? (
        <LoadingState label="Loading findings..." />
      ) : findings.isError ? (
        <ErrorState
          title="Failed to load findings"
          error={findings.error}
          onRetry={() => void findings.refetch()}
        />
      ) : findings.data.items.length === 0 ? (
        <EmptyState title="No findings">
          {filtered || page > 1
            ? "Nothing matches the current filters."
            : incomplete
              ? "No results were saved before the scan failed."
              : scanId
                ? "The scanners reported no problems in this scan."
                : "Run a scan to see its results here."}
        </EmptyState>
      ) : (
        <ul
          className={`${card} divide-y divide-[#303741] overflow-hidden ${
            findings.isPlaceholderData ? "opacity-60" : ""
          }`}
        >
          {findings.data.items.map((finding) => (
            <li key={finding.id}>
              <Link
                to={`/vulnerabilities/${finding.id}`}
                state={{ from: location.pathname + location.search }}
                className="flex flex-col gap-2 px-4 py-3 transition hover:bg-[#222A34] sm:flex-row sm:items-center sm:gap-4"
              >
                <div className="w-24 shrink-0">
                  <SeverityBadge severity={finding.severity} />
                </div>

                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">
                    {finding.title}
                  </p>
                  <p className="mt-1 truncate font-mono text-xs text-[#A3ADBA]">
                    {finding.file_path}
                    {finding.line_number ? `:${finding.line_number}` : ""}
                  </p>
                </div>

                <div className="min-w-0 text-xs text-[#7F8A98] sm:max-w-56 sm:text-right">
                  {!scanId && (
                    <p className="truncate">{finding.repository_name}</p>
                  )}
                  <p className="truncate">
                    {finding.tool} · {finding.rule_id}
                  </p>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}

      {findings.data && (
        <Pagination
          page={page}
          pageSize={PAGE_SIZE}
          total={findings.data.total}
          onChange={(next) => setFilter("page", String(next))}
        />
      )}
    </div>
  );
}
