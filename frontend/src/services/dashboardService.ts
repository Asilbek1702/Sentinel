import { api } from "../lib/api";
import type { FindingSummary } from "./findingService";

export interface DashboardData {
  repositories: number;
  scans: number;
  active_scans: number;
  findings: FindingSummary;
}

export const dashboardService = {
  async get(): Promise<DashboardData> {
    const response = await api.get<DashboardData>("/dashboard/");

    return response.data;
  },
};
