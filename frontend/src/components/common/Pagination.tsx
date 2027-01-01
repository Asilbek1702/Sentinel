import { ChevronLeft, ChevronRight } from "lucide-react";

interface PaginationProps {
  page: number;
  pageSize: number;
  total: number;
  onChange: (page: number) => void;
}

/** Pages are numbered from 1. */
export default function Pagination({
  page,
  pageSize,
  total,
  onChange,
}: PaginationProps) {
  const pageCount = Math.max(1, Math.ceil(total / pageSize));

  if (pageCount === 1 && page === 1) return null;

  const buttonClass =
    "rounded-lg border border-[#303741] p-2 text-[#A3ADBA] transition hover:bg-[#222A34] hover:text-white disabled:cursor-not-allowed disabled:opacity-40";

  return (
    <nav
      aria-label="Pagination"
      className="flex items-center justify-end gap-3 text-sm text-[#A3ADBA]"
    >
      <span>
        Page {page} of {pageCount}
      </span>
      <button
        type="button"
        aria-label="Previous page"
        disabled={page <= 1}
        onClick={() => onChange(Math.min(page - 1, pageCount))}
        className={buttonClass}
      >
        <ChevronLeft size={16} />
      </button>
      <button
        type="button"
        aria-label="Next page"
        disabled={page >= pageCount}
        onClick={() => onChange(page + 1)}
        className={buttonClass}
      >
        <ChevronRight size={16} />
      </button>
    </nav>
  );
}
