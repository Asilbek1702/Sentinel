import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ExternalLink } from "lucide-react";
import { Link, useLocation, useParams } from "react-router-dom";

import { ErrorState, LoadingState } from "../components/common/States";
import SeverityBadge from "../components/findings/SeverityBadge";
import { card } from "../lib/styles";
import { findingService, type Finding } from "../services/findingService";
import { repositoryService } from "../services/repositoryService";
import { scanService } from "../services/scanService";

const DOCUMENTATION = /^See (https:\/\/bandit\.readthedocs\.io\/\S+)$/;
const GITHUB_REPOSITORY =
  /^https:\/\/(?:www\.)?github\.com\/[\w.-]+\/[\w.-]+?(?:\.git)?\/?$/i;

function buildSourceUrl(
  finding: Finding,
  repositoryUrl: string | null | undefined,
  commit: string | null | undefined,
): string | null {
  if (
    !finding.file_path ||
    !commit ||
    !repositoryUrl ||
    !GITHUB_REPOSITORY.test(repositoryUrl)
  ) {
    return null;
  }

  const base = repositoryUrl.replace(/\/$/, "").replace(/\.git$/, "");
  const path = finding.file_path.split("/").map(encodeURIComponent).join("/");
  const line = finding.line_number ? `#L${finding.line_number}` : "";

  return `${base}/blob/${commit}/${path}${line}`;
}

export default function FindingDetails() {
  const id = Number(useParams().findingId);
  const location = useLocation();

  const query = useQuery({
    queryKey: ["findings", "detail", id],
    queryFn: () => findingService.getById(id),
  });
  const finding = query.data;

  // Only needed for the link to the source.
  const scan = useQuery({
    queryKey: ["scans", "detail", finding?.scan_id],
    queryFn: () => scanService.getById(finding!.scan_id),
    enabled: Boolean(finding),
  });
  const repository = useQuery({
    queryKey: ["repositories", "detail", finding?.repository_id],
    queryFn: () => repositoryService.getById(finding!.repository_id),
    enabled: Boolean(finding),
  });

  if (query.isPending) return <LoadingState label="Loading finding..." />;

  if (query.isError) {
    return (
      <ErrorState
        title="Failed to load the finding"
        error={query.error}
        onRetry={() => void query.refetch()}
      />
    );
  }

  const current = query.data;
  const sourceUrl = buildSourceUrl(
    current,
    repository.data?.url,
    scan.data?.commit_hash,
  );
  const documentation = current.recommendation?.match(DOCUMENTATION)?.[1];

  const details = [
    ["Tool", current.tool],
    ["Rule", current.rule_id],
    ["Confidence", current.confidence],
    ["Weakness", current.cwe ?? "—"],
  ];

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Link
        to={location.state?.from ?? "/vulnerabilities"}
        className="inline-flex items-center gap-2 text-sm text-[#A3ADBA] hover:text-white"
      >
        <ArrowLeft size={15} />
        Back to findings
      </Link>

      <div>
        <SeverityBadge severity={current.severity} />
        <h1 className="mt-3 break-words text-xl font-semibold tracking-tight">
          {current.title}
        </h1>
        <p className="mt-2 text-sm text-[#A3ADBA]">
          {current.repository_name} ·{" "}
          <Link
            to={`/scans/${current.scan_id}`}
            className="text-[#65C99A] hover:text-[#8BE0B6]"
          >
            Scan #{current.scan_id}
          </Link>
        </p>
      </div>

      <dl className={`${card} grid grid-cols-2 gap-5 p-5 sm:grid-cols-4`}>
        {details.map(([label, value]) => (
          <div key={label} className="min-w-0">
            <dt className="text-xs text-[#7F8A98]">{label}</dt>
            <dd className="mt-1 break-words text-sm">{value}</dd>
          </div>
        ))}
      </dl>

      <section className={`${card} overflow-hidden`}>
        <div className="flex items-center justify-between gap-4 border-b border-[#303741] px-5 py-3">
          <p className="min-w-0 break-all font-mono text-xs text-[#A3ADBA]">
            {current.file_path ?? "Unknown file"}
            {current.line_number ? `:${current.line_number}` : ""}
          </p>
          {sourceUrl && (
            <a
              href={sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="flex shrink-0 items-center gap-1.5 text-xs font-medium text-[#65C99A] hover:text-[#8BE0B6]"
            >
              View on GitHub
              <ExternalLink size={13} />
            </a>
          )}
        </div>

        {current.code_snippet && (
          <>
            <pre className="overflow-x-auto p-5 font-mono text-sm">
              {current.code_snippet}
            </pre>
            <p className="px-5 pb-4 text-xs text-[#7F8A98]">
              Strings and possible secrets are hidden.
            </p>
          </>
        )}
      </section>

      {current.description && (
        <section>
          <h2 className="font-medium">Description</h2>
          <p className="mt-2 break-words text-sm leading-6 text-[#A3ADBA]">
            {current.description}
          </p>
        </section>
      )}

      {current.recommendation && (
        <section>
          <h2 className="font-medium">Recommendation</h2>
          <p className="mt-2 break-words text-sm leading-6 text-[#A3ADBA]">
            {documentation ? (
              <a
                href={documentation}
                target="_blank"
                rel="noopener noreferrer"
                className="text-[#65C99A] hover:text-[#8BE0B6]"
              >
                Read how to fix this in the Bandit documentation
              </a>
            ) : (
              current.recommendation
            )}
          </p>
        </section>
      )}
    </div>
  );
}
