
import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import {
  X,
  ShieldCheck,
  Plus,
  Loader2,
} from "lucide-react";

import {
  repositoryService,
  type RepositoryCreate,
} from "../../services/repositoryService";

interface ConnectRepositoryModalProps {
  open: boolean;
  onClose: () => void;
}

const initialForm = {
  name: "",
  full_name: "",
  description: "",
  language: "",
  default_branch: "main",
  visibility: "private" as "private" | "public",
  url: "",
};

export default function ConnectRepositoryModal({
  open,
  onClose,
}: ConnectRepositoryModalProps) {
  const queryClient = useQueryClient();

  const [form, setForm] = useState(initialForm);
  const [validationError, setValidationError] = useState("");

  const createMutation = useMutation({
    mutationFn: (data: RepositoryCreate) =>
      repositoryService.create(data),

    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ["repositories"],
      });

      setForm(initialForm);
      setValidationError("");
      onClose();
    },
  });

  if (!open) return null;

  const handleClose = () => {
    if (createMutation.isPending) return;

    setForm(initialForm);
    setValidationError("");
    createMutation.reset();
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

    const data: RepositoryCreate = {
      name,
      full_name: fullName,
      description: form.description.trim() || null,
      language: form.language.trim() || null,
      default_branch: branch,
      visibility: form.visibility,
      status: "connected",
      stars: 0,
    };

    if (form.url.trim()) {
      data.url = form.url.trim();
    }

    createMutation.mutate(data);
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
        aria-labelledby="connect-repository-title"
        className="my-auto w-full max-w-md rounded-xl border border-[#303741] bg-[#191F27] p-6 shadow-2xl"
      >
        <div className="flex items-start justify-between">
          <div>
            <h2
              id="connect-repository-title"
              className="text-lg font-semibold text-[#F1F4F7]"
            >
              Add repository
            </h2>
            <p className="mt-1 text-sm text-[#A3ADBA]">
              Register a repository in SENTINEL.
            </p>
          </div>

          <button
            type="button"
            onClick={handleClose}
            disabled={createMutation.isPending}
            aria-label="Close modal"
            className="rounded-md p-1.5 text-[#A3ADBA] transition hover:bg-[#303741] hover:text-white disabled:opacity-50"
          >
            <X size={19} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="mt-6 space-y-4">
            <div>
              <label
                htmlFor="repository-name"
                className="text-sm font-medium text-[#F1F4F7]"
              >
                Repository name *
              </label>
              <input
                id="repository-name"
                required
                maxLength={100}
                value={form.name}
                onChange={(event) =>
                  setForm({ ...form, name: event.target.value })
                }
                placeholder="sentinel"
                className={inputClass}
              />
            </div>

            <div>
              <label
                htmlFor="repository-full-name"
                className="text-sm font-medium text-[#F1F4F7]"
              >
                Full name *
              </label>
              <input
                id="repository-full-name"
                required
                maxLength={200}
                value={form.full_name}
                onChange={(event) =>
                  setForm({ ...form, full_name: event.target.value })
                }
                placeholder="username/repository"
                className={inputClass}
              />
              <p className="mt-1 text-xs text-[#7F8A98]">
                Example: Asilbek1702/sentinel
              </p>
            </div>

            <div>
              <label
                htmlFor="repository-description"
                className="text-sm font-medium text-[#F1F4F7]"
              >
                Description
              </label>
              <textarea
                id="repository-description"
                rows={2}
                value={form.description}
                onChange={(event) =>
                  setForm({ ...form, description: event.target.value })
                }
                placeholder="What does this repository contain?"
                className={`${inputClass} resize-none`}
              />
            </div>

            <div>
              <label
                htmlFor="repository-language"
                className="text-sm font-medium text-[#F1F4F7]"
              >
                Programming language
              </label>
              <input
                id="repository-language"
                maxLength={50}
                value={form.language}
                onChange={(event) =>
                  setForm({ ...form, language: event.target.value })
                }
                placeholder="Python, TypeScript, Java..."
                className={inputClass}
              />
            </div>

            <div>
              <label
                htmlFor="repository-branch"
                className="text-sm font-medium text-[#F1F4F7]"
              >
                Default branch *
              </label>
              <input
                id="repository-branch"
                required
                maxLength={100}
                value={form.default_branch}
                onChange={(event) =>
                  setForm({
                    ...form,
                    default_branch: event.target.value,
                  })
                }
                placeholder="main"
                className={inputClass}
              />
            </div>

            <div>
              <label
                htmlFor="repository-url"
                className="text-sm font-medium text-[#F1F4F7]"
              >
                Repository URL
              </label>
              <input
                id="repository-url"
                type="url"
                value={form.url}
                onChange={(event) =>
                  setForm({ ...form, url: event.target.value })
                }
                placeholder="https://github.com/username/repository"
                className={inputClass}
              />
            </div>

            <div>
              <label
                htmlFor="repository-visibility"
                className="text-sm font-medium text-[#F1F4F7]"
              >
                Visibility
              </label>
              <select
                id="repository-visibility"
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
            <p className="mt-4 text-sm text-red-400">
              {validationError}
            </p>
          )}

          {createMutation.isError && (
            <p className="mt-4 text-sm text-red-400">
              {createMutation.error instanceof Error
                ? createMutation.error.message
                : "Failed to create repository."}
            </p>
          )}

          <div className="mt-5 flex items-start gap-2 rounded-lg border border-[#65C99A]/20 bg-[#65C99A]/5 p-3">
            <ShieldCheck
              size={17}
              className="mt-0.5 shrink-0 text-[#65C99A]"
            />
            <p className="text-xs leading-5 text-[#A3ADBA]">
              Repository metadata will be stored in SENTINEL.
              GitHub authorization and source code scanning
              will be implemented separately.
            </p>
          </div>

          <div className="mt-5 flex gap-3">
            <button
              type="button"
              onClick={handleClose}
              disabled={createMutation.isPending}
              className="flex-1 rounded-lg border border-[#303741] py-2.5 text-sm font-medium text-[#A3ADBA] transition hover:bg-[#222A34] hover:text-white disabled:opacity-50"
            >
              Cancel
            </button>

            <button
              type="submit"
              disabled={createMutation.isPending}
              className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-[#65C99A] px-4 py-2.5 text-sm font-semibold text-[#101318] transition hover:bg-[#7DD9AD] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {createMutation.isPending ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  Saving...
                </>
              ) : (
                <>
                  <Plus size={16} />
                  Add repository
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
