import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, X } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";

import { getErrorMessage } from "../../lib/format";
import { input, primaryButton, secondaryButton } from "../../lib/styles";
import { repositoryService } from "../../services/repositoryService";
import {
  scanService,
  scanTypeLabels,
  type ScanType,
} from "../../services/scanService";

// "dependencies" exists in the API but has no scanner yet.
const availableTypes: ScanType[] = ["full", "sast", "secrets"];

interface NewScanModalProps {
  repositoryId?: number;
  onClose: () => void;
}

export default function NewScanModal({
  repositoryId,
  onClose,
}: NewScanModalProps) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const [selectedId, setSelectedId] = useState(repositoryId);
  const [scanType, setScanType] = useState<ScanType>("full");
  const [branch, setBranch] = useState("");

  const repositories = useQuery({
    queryKey: ["repositories", "all"],
    queryFn: () => repositoryService.getAll(),
  });

  const repository =
    repositories.data?.find((item) => item.id === selectedId) ??
    repositories.data?.[0];

  const mutation = useMutation({
    mutationFn: (id: number) =>
      scanService.create(id, {
        scan_type: scanType,
        branch: branch.trim() || undefined,
      }),

    onSuccess: async (scan) => {
      await queryClient.invalidateQueries({ queryKey: ["scans"] });
      onClose();
      navigate(`/scans/${scan.id}`);
    },
  });

  const handleClose = () => {
    if (!mutation.isPending) onClose();
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (repository) mutation.mutate(repository.id);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/70 p-4 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) handleClose();
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape") handleClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="new-scan-title"
        className="my-auto w-full max-w-md rounded-xl border border-[#303741] bg-[#191F27] p-6 shadow-2xl"
      >
        <div className="flex items-start justify-between">
          <h2 id="new-scan-title" className="text-lg font-semibold">
            New scan
          </h2>
          <button
            type="button"
            onClick={handleClose}
            aria-label="Close dialog"
            className="rounded-md p-1.5 text-[#A3ADBA] transition hover:bg-[#303741] hover:text-white"
          >
            <X size={19} />
          </button>
        </div>

        {repositories.isPending ? (
          <p className="mt-6 text-sm text-[#A3ADBA]">Loading repositories...</p>
        ) : repositories.isError ? (
          <p role="alert" className="mt-6 text-sm text-red-400">
            {getErrorMessage(repositories.error)}
          </p>
        ) : !repository ? (
          <p className="mt-6 text-sm text-[#A3ADBA]">
            There is nothing to scan yet.{" "}
            <Link to="/repositories" className="text-[#65C99A]">
              Add a repository
            </Link>{" "}
            first.
          </p>
        ) : (
          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label htmlFor="scan-repository" className="text-sm font-medium">
                Repository
              </label>
              <select
                id="scan-repository"
                autoFocus
                value={repository.id}
                onChange={(event) => setSelectedId(Number(event.target.value))}
                className={`${input} mt-1.5`}
              >
                {repositories.data.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.full_name}
                  </option>
                ))}
              </select>
              {!repository.url && (
                <p className="mt-1.5 text-xs text-amber-400">
                  This repository has no GitHub URL, so it cannot be
                  downloaded. Add the URL on the Repositories page.
                </p>
              )}
            </div>

            <div>
              <label htmlFor="scan-type" className="text-sm font-medium">
                Scan type
              </label>
              <select
                id="scan-type"
                value={scanType}
                onChange={(event) =>
                  setScanType(event.target.value as ScanType)
                }
                className={`${input} mt-1.5`}
              >
                {availableTypes.map((type) => (
                  <option key={type} value={type}>
                    {scanTypeLabels[type]}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="scan-branch" className="text-sm font-medium">
                Branch
              </label>
              <input
                id="scan-branch"
                value={branch}
                maxLength={255}
                placeholder={repository.default_branch}
                onChange={(event) => setBranch(event.target.value)}
                className={`${input} mt-1.5`}
              />
            </div>

            <p className="text-xs text-[#A3ADBA]">
              Only public GitHub repositories can be scanned for now.
            </p>

            {mutation.isError && (
              <p role="alert" className="text-sm text-red-400">
                {getErrorMessage(mutation.error)}
              </p>
            )}

            <div className="flex gap-3 pt-2">
              <button
                type="button"
                onClick={handleClose}
                className={`${secondaryButton} flex-1`}
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={mutation.isPending}
                className={`${primaryButton} flex-1`}
              >
                {mutation.isPending && (
                  <Loader2 size={16} className="animate-spin" />
                )}
                Start scan
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
