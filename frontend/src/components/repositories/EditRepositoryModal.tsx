
import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { X, Save, Loader2 } from "lucide-react";

import {
  repositoryService,
  type Repository,
  type RepositoryUpdate,
} from "../../services/repositoryService";

interface EditRepositoryModalProps {
  repository: Repository | null;
  onClose: () => void;
}

export default function EditRepositoryModal({
  repository,
  onClose,
}: EditRepositoryModalProps) {
  const queryClient = useQueryClient();

  const [form, setForm] = useState({
    name: "",
    full_name: "",
    description: "",
    language: "",
    default_branch: "main",
    visibility: "private" as "private" | "public",
    url: "",
  });

  const [validationError, setValidationError] = useState("");

  useEffect(() => {
    if (!repository) return;

    setForm({
      name: repository.name,
      full_name: repository.full_name,
      description: repository.description || "",
      language: repository.language || "",
      default_branch: repository.default_branch,
      visibility: repository.visibility,
      url: repository.url || "",
    });

    setValidationError("");
  }, [repository]);

  const updateMutation = useMutation({
    mutationFn: (data: RepositoryUpdate) =>
      repositoryService.update(repository!.id, data),

    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ["repositories"],
      });

      onClose();
    },
  });

  if (!repository) return null;

  const handleClose = () => {
    if (updateMutation.isPending) return;

    setValidationError("");
    updateMutation.reset();
    onClose();
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setValidationError("");

    const name = form.name.trim();
    const fullName = form.full_name.trim();
    const branch = form.default_branch.trim();

    if (!name || !fullName || !branch) {
      setValidationError("Please fill in all required fields.");
      return;
    }

    const data: RepositoryUpdate = {
      name,
      full_name: fullName,
      description: form.description.trim() || null,
      language: form.language.trim() || null,
      default_branch: branch,
      visibility: form.visibility,
      url: form.url.trim() || null,
    };

    updateMutation.mutate(data);
  };

  const inputClass =
    "mt-1.5 w-full rounded-lg border border-[#303741] bg-[#222A34] px-3 py-2.5 text-sm text-[#F1F4F7] outline-none placeholder:text-[#7F8A98] focus:border-[#65C99A]";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/70 p-4 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) handleClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="edit-repository-title"
        className="my-auto w-full max-w-md rounded-xl border border-[#303741] bg-[#191F27] p-6 shadow-2xl"
      >
        <div className="flex items-start justify-between">
          <div>
            <h2
              id="edit-repository-title"
              className="text-lg font-semibold text-[#F1F4F7]"
            >
              Edit repository
            </h2>
            <p className="mt-1 text-sm text-[#A3ADBA]">
              Update repository metadata.
            </p>
          </div>

          <button
            type="button"
            onClick={handleClose}
            disabled={updateMutation.isPending}
            aria-label="Close modal"
            className="rounded-md p-1.5 text-[#A3ADBA] transition hover:bg-[#303741] hover:text-white disabled:opacity-50"
          >
            <X size={19} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="mt-6 space-y-4">
            <div>
              <label htmlFor="edit-repository-name" className="text-sm font-medium text-[#F1F4F7]">
                Repository name *
              </label>
              <input
                id="edit-repository-name"
                required
                maxLength={100}
                value={form.name}
                onChange={(event) =>
                  setForm({ ...form, name: event.target.value })
                }
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="edit-repository-full-name" className="text-sm font-medium text-[#F1F4F7]">
                Full name *
              </label>
              <input
                id="edit-repository-full-name"
                required
                maxLength={200}
                value={form.full_name}
                onChange={(event) =>
                  setForm({ ...form, full_name: event.target.value })
                }
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="edit-repository-description" className="text-sm font-medium text-[#F1F4F7]">
                Description
              </label>
              <textarea
                id="edit-repository-description"
                rows={2}
                value={form.description}
                onChange={(event) =>
                  setForm({ ...form, description: event.target.value })
                }
                className={`${inputClass} resize-none`}
              />
            </div>

            <div>
              <label htmlFor="edit-repository-language" className="text-sm font-medium text-[#F1F4F7]">
                Programming language
              </label>
              <input
                id="edit-repository-language"
                maxLength={50}
                value={form.language}
                onChange={(event) =>
                  setForm({ ...form, language: event.target.value })
                }
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="edit-repository-branch" className="text-sm font-medium text-[#F1F4F7]">
                Default branch *
              </label>
              <input
                id="edit-repository-branch"
                required
                maxLength={100}
                value={form.default_branch}
                onChange={(event) =>
                  setForm({ ...form, default_branch: event.target.value })
                }
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="edit-repository-url" className="text-sm font-medium text-[#F1F4F7]">
                Repository URL
              </label>
              <input
                id="edit-repository-url"
                type="url"
                value={form.url}
                onChange={(event) =>
                  setForm({ ...form, url: event.target.value })
                }
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="edit-repository-visibility" className="text-sm font-medium text-[#F1F4F7]">
                Visibility
              </label>
              <select
                id="edit-repository-visibility"
                value={form.visibility}
                onChange={(event) =>
                  setForm({
                    ...form,
                    visibility: event.target.value as "private" | "public",
                  })
                }
                className={inputClass}
              >
                <option value="private">Private</option>
                <option value="public">Public</option>
              </select>
            </div>
          </div>

          {validationError && (
            <p className="mt-4 text-sm text-red-400">{validationError}</p>
          )}

          {updateMutation.isError && (
            <p className="mt-4 text-sm text-red-400">
              {updateMutation.error instanceof Error
                ? updateMutation.error.message
                : "Failed to update repository."}
            </p>
          )}

          <div className="mt-5 flex gap-3">
            <button
              type="button"
              onClick={handleClose}
              disabled={updateMutation.isPending}
              className="flex-1 rounded-lg border border-[#303741] py-2.5 text-sm font-medium text-[#A3ADBA] transition hover:bg-[#222A34] hover:text-white disabled:opacity-50"
            >
              Cancel
            </button>

            <button
              type="submit"
              disabled={updateMutation.isPending}
              className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-[#65C99A] px-4 py-2.5 text-sm font-semibold text-[#101318] transition hover:bg-[#7DD9AD] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {updateMutation.isPending ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  Saving...
                </>
              ) : (
                <>
                  <Save size={16} />
                  Save changes
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
