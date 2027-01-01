import axios from "axios";

function plural(value: number, unit: string): string {
  return `${value} ${unit}${value === 1 ? "" : "s"}`;
}

export function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString);

  if (Number.isNaN(date.getTime())) {
    return "Unknown";
  }

  const seconds = Math.floor((Date.now() - date.getTime()) / 1000);

  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${plural(Math.floor(seconds / 60), "minute")} ago`;
  if (seconds < 86400) return `${plural(Math.floor(seconds / 3600), "hour")} ago`;
  if (seconds < 604800) return `${plural(Math.floor(seconds / 86400), "day")} ago`;
  if (seconds < 2592000) return `${plural(Math.floor(seconds / 604800), "week")} ago`;

  return date.toLocaleDateString();
}

export function formatDateTime(dateString: string | null): string {
  return dateString ? new Date(dateString).toLocaleString() : "—";
}

export function formatDuration(
  start: string | null,
  end: string | null,
): string {
  if (!start) return "—";

  const from = new Date(start).getTime();
  const to = end ? new Date(end).getTime() : Date.now();
  const seconds = Math.max(0, Math.round((to - from) / 1000));

  return seconds < 60
    ? `${seconds}s`
    : `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}

/** Turn a failed request into a message for the user. */
export function getErrorMessage(error: unknown): string {
  if (!axios.isAxiosError(error)) {
    return "An unexpected error occurred.";
  }

  if (!error.response) {
    return "The SENTINEL API cannot be reached. Check that it is running.";
  }

  const detail: unknown = error.response.data?.detail;

  if (typeof detail === "string") return detail;

  if (Array.isArray(detail) && typeof detail[0]?.msg === "string") {
    return detail[0].msg;
  }

  // The development proxy answers 500 or 502 when the API is not running.
  return error.response.status >= 500
    ? "The SENTINEL API is not available. Check that it is running."
    : `The request failed (${error.response.status}).`;
}
