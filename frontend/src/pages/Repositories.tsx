
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  Search,
  Plus,
  SlidersHorizontal,
  FolderGit2,
  GitBranch,
  X,
  Trash2,
  Loader2,
} from "lucide-react";

import RepositoryCard from "../components/repositories/RepositoryCard";
import ConnectRepositoryModal from "../components/repositories/ConnectRepositoryModal";
import EditRepositoryModal from "../components/repositories/EditRepositoryModal";
import NewScanModal from "../components/scans/NewScanModal";
import { getErrorMessage } from "../lib/format";

import {
  repositoryService,
  type Repository,
} from "../services/repositoryService";

export default function Repositories() {
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [language, setLanguage] = useState("All");
  const [modalOpen, setModalOpen] = useState(false);

  const [repositoryToScan, setRepositoryToScan] =
    useState<Repository | null>(null);

  const [repositoryToEdit, setRepositoryToEdit] =
    useState<Repository | null>(null);

  const [repositoryToDelete, setRepositoryToDelete] =
    useState<Repository | null>(null);

  const {
    data: allRepositories = [],
    isLoading: isStatsLoading,
    isError: isStatsError,
  } = useQuery({
    queryKey: ["repositories", "all"],
    queryFn: () => repositoryService.getAll(),
  });

  const {
    data: filteredRepositories = [],
    isLoading: isRepositoriesLoading,
    isError: isRepositoriesError,
    error,
    refetch,
  } = useQuery({
    queryKey: ["repositories", "filtered", search, language],
    queryFn: () =>
      repositoryService.getAll({
        search: search.trim() || undefined,
        language: language === "All" ? undefined : language,
      }),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => repositoryService.delete(id),

    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ["repositories"],
      });

      setRepositoryToDelete(null);
    },
  });

  const languages = useMemo(() => {
    const uniqueLanguages = allRepositories
      .map((repository) => repository.language)
      .filter((item): item is string => Boolean(item));

    return ["All", ...new Set(uniqueLanguages)];
  }, [allRepositories]);

  const connectedCount = allRepositories.filter(
    (repository) => repository.status === "connected",
  ).length;

  const handleDelete = () => {
    if (!repositoryToDelete) return;

    deleteMutation.mutate(repositoryToDelete.id);
  };

  const closeDeleteDialog = () => {
    if (deleteMutation.isPending) return;

    setRepositoryToDelete(null);
    deleteMutation.reset();
  };

  return (
    <>
      <div className="space-y-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-[#F1F4F7]">
              Repositories
            </h1>
            <p className="mt-1 text-sm text-[#A3ADBA]">
              Manage your connected GitHub repositories.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="flex items-center justify-center gap-2 rounded-lg bg-[#65C99A] px-4 py-2.5 text-sm font-semibold text-[#101318] transition hover:bg-[#7DD9AD]"
          >
            <Plus size={17} />
            Connect Repository
          </button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-[#303741] bg-[#191F27] p-4">
            <div className="flex items-center gap-2 text-sm text-[#A3ADBA]">
              <FolderGit2 size={16} />
              Total repositories
            </div>
            <p className="mt-3 text-2xl font-semibold text-[#F1F4F7]">
              {isStatsLoading ? "..." : allRepositories.length}
            </p>
          </div>

          <div className="rounded-xl border border-[#303741] bg-[#191F27] p-4">
            <div className="flex items-center gap-2 text-sm text-[#A3ADBA]">
              <GitBranch size={16} />
              Languages
            </div>
            <p className="mt-3 text-2xl font-semibold text-[#F1F4F7]">
              {isStatsLoading ? "..." : languages.length - 1}
            </p>
          </div>

          <div className="rounded-xl border border-[#303741] bg-[#191F27] p-4">
            <div className="text-sm text-[#A3ADBA]">
              Connected repositories
            </div>
            <p className="mt-3 text-2xl font-semibold text-[#65C99A]">
              {isStatsLoading ? "..." : connectedCount}
            </p>
          </div>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search
              size={17}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-[#7F8A98]"
            />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search repositories..."
              className="w-full rounded-lg border border-[#303741] bg-[#191F27] py-2.5 pl-10 pr-4 text-sm text-[#F1F4F7] outline-none placeholder:text-[#7F8A98] focus:border-[#65C99A]"
            />
          </div>

          <div className="flex items-center gap-2 rounded-lg border border-[#303741] bg-[#191F27] px-3">
            <SlidersHorizontal size={15} className="text-[#A3ADBA]" />
            <select
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
              className="min-w-28 bg-transparent py-2.5 text-sm text-[#F1F4F7] outline-none"
            >
              {languages.map((item) => (
                <option key={item} value={item} className="bg-[#191F27]">
                  {item === "All" ? "All languages" : item}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-[#F1F4F7]">
            All repositories
          </h2>
          <span className="text-xs text-[#7F8A98]">
            {isRepositoriesLoading
              ? "Loading..."
              : `${filteredRepositories.length} results`}
          </span>
        </div>

        {isRepositoriesLoading ? (
          <div className="rounded-xl border border-[#303741] bg-[#191F27] px-5 py-16 text-center">
            <div className="mx-auto h-7 w-7 animate-spin rounded-full border-2 border-[#303741] border-t-[#65C99A]" />
            <p className="mt-4 text-sm text-[#A3ADBA]">
              Loading repositories...
            </p>
          </div>
        ) : isRepositoriesError ? (
          <div className="rounded-xl border border-red-500/30 bg-[#191F27] px-5 py-12 text-center">
            <h3 className="font-medium text-[#F1F4F7]">
              Failed to load repositories
            </h3>
            <p className="mt-2 text-sm text-[#A3ADBA]">
              {getErrorMessage(error)}
            </p>
            <button
              type="button"
              onClick={() => refetch()}
              className="mt-5 rounded-lg bg-[#65C99A] px-4 py-2 text-sm font-semibold text-[#101318] transition hover:bg-[#7DD9AD]"
            >
              Try again
            </button>
          </div>
        ) : filteredRepositories.length > 0 ? (
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            {filteredRepositories.map((repository) => (
              <RepositoryCard
                key={repository.id}
                repository={repository}
                onScan={setRepositoryToScan}
                onEdit={setRepositoryToEdit}
                onDelete={setRepositoryToDelete}
              />
            ))}
          </div>
        ) : (
          <div className="rounded-xl border border-dashed border-[#303741] bg-[#191F27]/50 px-5 py-16 text-center">
            <FolderGit2
              size={30}
              className="mx-auto text-[#7F8A98]"
            />
            <h3 className="mt-4 font-medium text-[#F1F4F7]">
              No repositories found
            </h3>
            <p className="mt-2 text-sm text-[#A3ADBA]">
              {search || language !== "All"
                ? "Try changing your search or language filter."
                : "Connect your first repository to get started."}
            </p>
          </div>
        )}

        {isStatsError && (
          <p className="text-xs text-amber-400">
            Repository statistics could not be loaded.
          </p>
        )}
      </div>

      <ConnectRepositoryModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
      />

      {repositoryToScan && (
        <NewScanModal
          repositoryId={repositoryToScan.id}
          onClose={() => setRepositoryToScan(null)}
        />
      )}

      <EditRepositoryModal
        repository={repositoryToEdit}
        onClose={() => setRepositoryToEdit(null)}
      />

      {repositoryToDelete && (
        <div
          className="fixed inset-0 z-[60] flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              closeDeleteDialog();
            }
          }}
        >
          <div
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="delete-repository-title"
            className="w-full max-w-md rounded-xl border border-[#303741] bg-[#191F27] p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-red-500/10 text-red-400">
                  <Trash2 size={19} />
                </div>
                <div>
                  <h2
                    id="delete-repository-title"
                    className="font-semibold text-[#F1F4F7]"
                  >
                    Delete repository?
                  </h2>
                  <p className="mt-1 text-xs text-[#A3ADBA]">
                    This action cannot be undone.
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={closeDeleteDialog}
                disabled={deleteMutation.isPending}
                aria-label="Close dialog"
                className="rounded-md p-1.5 text-[#A3ADBA] transition hover:bg-[#303741] hover:text-white disabled:opacity-50"
              >
                <X size={18} />
              </button>
            </div>

            <p className="mt-5 text-sm text-[#A3ADBA]">
              Are you sure you want to delete{" "}
              <span className="font-semibold text-[#F1F4F7]">
                {repositoryToDelete.full_name}
              </span>
              ? The repository record will be removed from SENTINEL.
            </p>

            {deleteMutation.isError && (
              <p className="mt-4 text-sm text-red-400">
                {getErrorMessage(deleteMutation.error)}
              </p>
            )}

            <div className="mt-6 flex gap-3">
              <button
                type="button"
                onClick={closeDeleteDialog}
                disabled={deleteMutation.isPending}
                className="flex-1 rounded-lg border border-[#303741] py-2.5 text-sm font-medium text-[#A3ADBA] transition hover:bg-[#222A34] hover:text-white disabled:opacity-50"
              >
                Cancel
              </button>

              <button
                type="button"
                onClick={handleDelete}
                disabled={deleteMutation.isPending}
                className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-red-500 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-red-600 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {deleteMutation.isPending ? (
                  <>
                    <Loader2 size={16} className="animate-spin" />
                    Deleting...
                  </>
                ) : (
                  <>
                    <Trash2 size={16} />
                    Delete
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
