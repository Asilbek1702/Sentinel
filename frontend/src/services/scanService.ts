import { api } from "../lib/api";

export type ScanStatus =
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export type ScanType = "full" | "sast" | "secrets" | "dependencies";

export interface Scan {
  id: number;
  repository_id: number;
  repository_name: string;
  status: ScanStatus;
  scan_type: ScanType;
  branch: string;
  commit_hash: string | null;
  started_at: string | null;
  finished_at: string | null;
  error_message: string | null;
  warning_message: string | null;
  created_at: string;
}

export interface Page<Item> {
  items: Item[];
  total: number;
  skip: number;
  limit: number;
}

export interface ScanFilters {
  repository_id?: number;
  status?: ScanStatus;
  skip?: number;
  limit?: number;
}

export interface ScanCreate {
  scan_type: ScanType;
  branch?: string;
}

export const scanTypeLabels: Record<ScanType, string> = {
  full: "Full",
  sast: "Code (Bandit)",
  secrets: "Secrets (Gitleaks)",
  dependencies: "Dependencies",
};

export function isActive(scan: Scan): boolean {
  return scan.status === "queued" || scan.status === "running";
}

export const scanService = {
  async getAll(filters: ScanFilters = {}): Promise<Page<Scan>> {
    const response = await api.get<Page<Scan>>("/scans/", {
      params: filters,
    });

    return response.data;
  },

  async getById(id: number): Promise<Scan> {
    const response = await api.get<Scan>(`/scans/${id}`);

    return response.data;
  },

  async create(repositoryId: number, data: ScanCreate): Promise<Scan> {
    const response = await api.post<Scan>(
      `/scans/repositories/${repositoryId}`,
      data,
    );

    return response.data;
  },

  async cancel(id: number): Promise<Scan> {
    const response = await api.post<Scan>(`/scans/${id}/cancel`);

    return response.data;
  },
};
