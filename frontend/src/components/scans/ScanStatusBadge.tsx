import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  Clock3,
  Loader2,
  XCircle,
} from "lucide-react";

import type { Scan } from "../../services/scanService";

const styles = {
  queued: { label: "Queued", icon: Clock3, color: "text-[#A3ADBA]" },
  running: { label: "Running", icon: Loader2, color: "text-blue-400" },
  completed: {
    label: "Completed",
    icon: CheckCircle2,
    color: "text-[#65C99A]",
  },
  // Must never look like a clean result.
  warning: {
    label: "Completed with warnings",
    icon: AlertTriangle,
    color: "text-amber-400",
  },
  failed: { label: "Failed", icon: XCircle, color: "text-red-400" },
  cancelled: { label: "Cancelled", icon: Ban, color: "text-[#7F8A98]" },
};

export default function ScanStatusBadge({ scan }: { scan: Scan }) {
  const style =
    styles[
      scan.status === "completed" && scan.warning_message
        ? "warning"
        : scan.status
    ];
  const Icon = style.icon;

  return (
    <span
      className={`inline-flex items-center gap-1.5 text-sm font-medium ${style.color}`}
    >
      <Icon
        size={15}
        className={`shrink-0 ${scan.status === "running" ? "animate-spin" : ""}`}
      />
      {style.label}
    </span>
  );
}
