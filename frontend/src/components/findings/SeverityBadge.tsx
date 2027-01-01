import type { Severity } from "../../services/findingService";
import { severityStyles } from "./severity";

export default function SeverityBadge({ severity }: { severity: Severity }) {
  const style = severityStyles[severity];

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium ${style.badge}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${style.bar}`} />
      {style.label}
    </span>
  );
}
