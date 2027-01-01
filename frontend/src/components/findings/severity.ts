import type { Severity } from "../../services/findingService";

export const severityStyles: Record<
  Severity,
  { label: string; badge: string; bar: string }
> = {
  critical: {
    label: "Critical",
    badge: "bg-red-500/10 text-red-400",
    bar: "bg-red-500",
  },
  high: {
    label: "High",
    badge: "bg-orange-500/10 text-orange-400",
    bar: "bg-orange-500",
  },
  medium: {
    label: "Medium",
    badge: "bg-blue-500/10 text-blue-400",
    bar: "bg-blue-500",
  },
  low: {
    label: "Low",
    badge: "bg-emerald-500/10 text-emerald-400",
    bar: "bg-emerald-500",
  },
  info: {
    label: "Info",
    badge: "bg-slate-500/15 text-slate-300",
    bar: "bg-slate-500",
  },
};
