import { Link } from "react-router-dom";

import { severities, type FindingSummary } from "../../services/findingService";
import { severityStyles } from "./severity";

/** Counts per severity; each row opens the matching findings. */
export default function SeverityBreakdown({
  summary,
}: {
  summary: FindingSummary;
}) {
  const largest = Math.max(1, ...Object.values(summary.by_severity));

  return (
    <ul className="space-y-1">
      {severities.map((severity) => {
        const count = summary.by_severity[severity];
        const style = severityStyles[severity];

        return (
          <li key={severity}>
            <Link
              to={`/vulnerabilities?severity=${severity}`}
              className="block rounded-lg px-2 py-2 transition hover:bg-[#222A34]"
            >
              <div className="flex justify-between text-sm">
                <span className="text-[#A3ADBA]">{style.label}</span>
                <span className="font-medium tabular-nums">{count}</span>
              </div>
              <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-[#303741]">
                {count > 0 && (
                  <div
                    className={`h-full min-w-1 rounded-full ${style.bar}`}
                    style={{ width: `${(count / largest) * 100}%` }}
                  />
                )}
              </div>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
