import { Link } from "react-router-dom";

import {
  formatDateTime,
  formatDuration,
  formatRelativeTime,
} from "../../lib/format";
import { scanTypeLabels, type Scan } from "../../services/scanService";
import ScanStatusBadge from "./ScanStatusBadge";

export default function ScanList({ scans }: { scans: Scan[] }) {
  return (
    <ul className="divide-y divide-[#303741]">
      {scans.map((scan) => (
        <li key={scan.id}>
          <Link
            to={`/scans/${scan.id}`}
            className="flex flex-col gap-2 px-4 py-3 transition hover:bg-[#222A34] sm:flex-row sm:items-center sm:gap-4"
          >
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">
                {scan.repository_name}
              </p>
              <p className="mt-1 truncate text-xs text-[#A3ADBA]">
                {scanTypeLabels[scan.scan_type]} · {scan.branch}
                {scan.commit_hash && ` @ ${scan.commit_hash.slice(0, 7)}`}
              </p>
            </div>

            <ScanStatusBadge scan={scan} />

            <div className="text-xs text-[#7F8A98] sm:w-32 sm:text-right">
              <p title={formatDateTime(scan.created_at)}>
                {formatRelativeTime(scan.created_at)}
              </p>
              {scan.finished_at && scan.started_at && (
                <p className="mt-1">
                  took {formatDuration(scan.started_at, scan.finished_at)}
                </p>
              )}
            </div>
          </Link>
        </li>
      ))}
    </ul>
  );
}
