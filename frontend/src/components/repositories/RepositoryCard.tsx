import { useState } from "react";
import {
  GitBranch,
  Clock3,
  ExternalLink,
  MoreHorizontal,
  Lock,
  Globe,
  Pencil,
  Trash2,
} from "lucide-react";

import type { Repository } from "../../services/repositoryService";

interface RepositoryCardProps {
  repository: Repository;
  onEdit: (repository: Repository) => void;
  onDelete: (repository: Repository) => void;
}

function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString);

  if (Number.isNaN(date.getTime())) {
    return "Unknown";
  }

  const seconds = Math.floor((Date.now() - date.getTime()) / 1000);

  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} minutes ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} hours ago`;
  if (seconds < 604800) return `${Math.floor(seconds / 86400)} days ago`;
  if (seconds < 2592000) return `${Math.floor(seconds / 604800)} weeks ago`;

  return date.toLocaleDateString();
}

export default function RepositoryCard({
  repository,
  onEdit,
  onDelete,
}: RepositoryCardProps) {
  const [menuOpen, setMenuOpen] = useState(false);

  const handleEdit = () => {
    setMenuOpen(false);
    onEdit(repository);
  };

  const handleDelete = () => {
    setMenuOpen(false);
    onDelete(repository);
  };

  return (
    <article className="group rounded-xl border border-[#303741] bg-[#191F27] p-5 transition-colors hover:border-[#46515E]">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-[#303741] bg-[#222A34]">
            <svg
              viewBox="0 0 24 24"
              className="h-5 w-5 fill-[#F1F4F7]"
              aria-hidden="true"
            >
              <path d="M12 .9a11.1 11.1 0 0 0-3.51 21.63c.55.1.75-.24.75-.53v-2.06c-3.08.67-3.73-1.3-3.73-1.3-.5-1.27-1.23-1.61-1.23-1.61-1-.68.08-.67.08-.67 1.1.08 1.68 1.13 1.68 1.13.98 1.68 2.57 1.2 3.2.92.1-.71.38-1.2.7-1.48-2.46-.28-5.05-1.23-5.05-5.48 0-1.21.43-2.2 1.13-2.98-.11-.28-.49-1.41.11-2.94 0 0 .92-.3 3.05 1.14a10.6 10.6 0 0 1 5.55 0c2.12-1.44 3.04-1.14 3.04-1.14.61 1.53.23 2.66.12 2.94.7.78 1.12 1.77 1.12 2.98 0 4.26-2.59 5.2-5.06 5.48.4.34.75 1 .75 2.02V22c0 .29.2.64.75.53A11.1 11.1 0 0 0 12 .9Z" />
            </svg>
          </div>

          <div className="min-w-0">
            <h3 className="truncate font-semibold text-[#F1F4F7]">
              {repository.name}
            </h3>
            <p className="mt-1 truncate text-xs text-[#A3ADBA]">
              {repository.full_name}
            </p>
          </div>
        </div>

        <div className="relative">
          <button
            type="button"
            aria-label="Repository options"
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
            className="rounded-md p-1.5 text-[#A3ADBA] transition hover:bg-[#303741] hover:text-white"
          >
            <MoreHorizontal size={19} />
          </button>

          {menuOpen && (
            <div className="absolute right-0 top-9 z-20 w-40 overflow-hidden rounded-lg border border-[#303741] bg-[#222A34] py-1 shadow-xl">
              <button
                type="button"
                onClick={handleEdit}
                className="flex w-full items-center gap-2.5 px-3 py-2 text-left text-sm text-[#F1F4F7] transition hover:bg-[#303741]"
              >
                <Pencil size={15} />
                Edit
              </button>

              <div className="mx-2 border-t border-[#303741]" />

              <button
                type="button"
                onClick={handleDelete}
                className="flex w-full items-center gap-2.5 px-3 py-2 text-left text-sm text-red-400 transition hover:bg-red-500/10"
              >
                <Trash2 size={15} />
                Delete
              </button>
            </div>
          )}
        </div>
      </div>

      <p className="mt-4 min-h-10 text-sm leading-5 text-[#A3ADBA]">
        {repository.description || "No description provided."}
      </p>

      <div className="mt-5 flex flex-wrap items-center gap-4 text-xs text-[#A3ADBA]">
        {repository.language && (
          <span className="flex items-center gap-2">
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{
                backgroundColor: repository.language_color || "#7F8A98",
              }}
            />
            {repository.language}
          </span>
        )}

        <span className="flex items-center gap-1.5">
          <GitBranch size={14} />
          {repository.default_branch}
        </span>

        <span className="flex items-center gap-1.5">
          {repository.visibility === "private" ? (
            <Lock size={13} />
          ) : (
            <Globe size={13} />
          )}
          {repository.visibility}
        </span>
      </div>

      <div className="mt-5 flex items-center justify-between border-t border-[#303741] pt-4">
        <div className="flex items-center gap-1.5 text-xs text-[#7F8A98]">
          <Clock3 size={13} />
          Updated {formatRelativeTime(repository.updated_at)}
        </div>

        {repository.url && (
          <a
            href={repository.url}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={`Open ${repository.full_name} on GitHub`}
            className="flex items-center gap-1.5 text-xs font-medium text-[#65C99A] transition hover:text-[#8BE0B6]"
          >
            GitHub
            <ExternalLink size={13} />
          </a>
        )}
      </div>
    </article>
  );
}
