
import { api } from "../lib/api";

export type RepositoryVisibility = "private" | "public";
export type RepositoryStatus = "connected" | "disconnected";

export interface Repository {
  id: number;
  name: string;
  full_name: string;
  description: string | null;
  language: string | null;
  language_color: string | null;
  default_branch: string;
  visibility: RepositoryVisibility;
  status: RepositoryStatus;
  stars: number;
  url: string | null;
  created_at: string;
  updated_at: string;
}

export interface RepositoryCreate {
  name: string;
  full_name: string;
  description?: string | null;
  language?: string | null;
  language_color?: string | null;
  default_branch?: string;
  visibility?: RepositoryVisibility;
  status?: RepositoryStatus;
  stars?: number;
  url?: string | null;
}

export type RepositoryUpdate = Partial<RepositoryCreate>;

export interface RepositoryFilters {
  search?: string;
  language?: string;
  skip?: number;
  limit?: number;
}

export const repositoryService = {
  async getAll(filters: RepositoryFilters = {}): Promise<Repository[]> {
    const response = await api.get<Repository[]>("/repositories/", {
      params: filters,
    });

    return response.data;
  },

  async getById(id: number): Promise<Repository> {
    const response = await api.get<Repository>(`/repositories/${id}`);

    return response.data;
  },

  async create(data: RepositoryCreate): Promise<Repository> {
    const response = await api.post<Repository>("/repositories/", data);

    return response.data;
  },

  async update(
    id: number,
    data: RepositoryUpdate,
  ): Promise<Repository> {
    const response = await api.patch<Repository>(
      `/repositories/${id}`,
      data,
    );

    return response.data;
  },

  async delete(id: number): Promise<void> {
    await api.delete(`/repositories/${id}`);
  },
};
