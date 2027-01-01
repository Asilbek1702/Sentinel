import { api } from "../lib/api";
import type { Page } from "./scanService";

export const severities = [
  "critical",
  "high",
  "medium",
  "low",
  "info",
] as const;

export type Severity = (typeof severities)[number];

export interface Finding {
  id: number;
  scan_id: number;
  repository_id: number;
  repository_name: string;
  tool: string;
  rule_id: string;
  title: string;
  description: string | null;
  severity: Severity;
  confidence: "high" | "medium" | "low";
  file_path: string | null;
  line_number: number | null;
  code_snippet: string | null;
  cwe: string | null;
  recommendation: string | null;
  created_at: string;
}

export interface FindingSummary {
  total: number;
  by_severity: Record<Severity, number>;
  by_tool: Record<string, number>;
}

/** latest_only keeps the newest completed scan per repository and tool. */
export interface FindingScope {
  repository_id?: number;
  scan_id?: number;
  tool?: string;
  latest_only?: boolean;
}

export interface FindingFilters extends FindingScope {
  severity?: Severity;
  skip?: number;
  limit?: number;
}

export const findingService = {
  async getAll(filters: FindingFilters): Promise<Page<Finding>> {
    const response = await api.get<Page<Finding>>("/findings/", {
      params: { ...filters, sort: "severity" },
    });

    return response.data;
  },

  async getSummary(scope: FindingScope): Promise<FindingSummary> {
    const response = await api.get<FindingSummary>("/findings/summary", {
      params: scope,
    });

    return response.data;
  },

  async getById(id: number): Promise<Finding> {
    const response = await api.get<Finding>(`/findings/${id}`);

    return response.data;
  },
};
