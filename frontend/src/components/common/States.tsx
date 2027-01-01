import type { ReactNode } from "react";

import { getErrorMessage } from "../../lib/format";
import { card, primaryButton } from "../../lib/styles";

export function LoadingState({ label }: { label: string }) {
  return (
    <div role="status" className={`${card} px-5 py-16 text-center`}>
      <div className="mx-auto h-7 w-7 animate-spin rounded-full border-2 border-[#303741] border-t-[#65C99A]" />
      <p className="mt-4 text-sm text-[#A3ADBA]">{label}</p>
    </div>
  );
}

interface ErrorStateProps {
  title: string;
  error: unknown;
  onRetry: () => void;
}

export function ErrorState({ title, error, onRetry }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="rounded-xl border border-red-500/30 bg-[#191F27] px-5 py-12 text-center"
    >
      <h3 className="font-medium text-[#F1F4F7]">{title}</h3>
      <p className="mt-2 text-sm text-[#A3ADBA]">{getErrorMessage(error)}</p>
      <button
        type="button"
        onClick={onRetry}
        className={`${primaryButton} mt-5`}
      >
        Try again
      </button>
    </div>
  );
}

interface EmptyStateProps {
  title: string;
  children: ReactNode;
}

export function EmptyState({ title, children }: EmptyStateProps) {
  return (
    <div className="rounded-xl border border-dashed border-[#303741] bg-[#191F27]/50 px-5 py-16 text-center">
      <h3 className="font-medium text-[#F1F4F7]">{title}</h3>
      <p className="mt-2 text-sm text-[#A3ADBA]">{children}</p>
    </div>
  );
}
