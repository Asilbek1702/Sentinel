import { useState } from "react";
import { LogOut, Menu } from "lucide-react";
import { useLocation } from "react-router-dom";

import { useAuth } from "../../hooks/useAuth";
import { getErrorMessage } from "../../lib/format";

const pageTitles: Record<string, string> = {
  "": "Dashboard",
  repositories: "Repositories",
  scans: "Scans",
  vulnerabilities: "Vulnerabilities",
  "code-review": "Code Review",
  reports: "Reports",
  settings: "Settings",
};

export default function Header({ onOpenMenu }: { onOpenMenu: () => void }) {
  const location = useLocation();
  const { user, logout } = useAuth();
  const [error, setError] = useState("");

  const title = pageTitles[location.pathname.split("/")[1]] ?? "SENTINEL";

  const handleLogout = async () => {
    setError("");

    try {
      await logout();
    } catch (logoutError) {
      // The session is still valid, so do not pretend otherwise.
      setError(getErrorMessage(logoutError));
    }
  };

  return (
    <header className="flex h-16 items-center justify-between gap-3 border-b border-[#303741] bg-[#141920] px-4 sm:px-8">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          aria-label="Open menu"
          onClick={onOpenMenu}
          className="rounded-lg p-2 text-[#A3ADBA] transition-colors hover:bg-[#222A34] hover:text-white md:hidden"
        >
          <Menu size={18} />
        </button>

        <div>
          <h2 className="text-sm font-medium">{title}</h2>
          <p className="hidden text-xs text-[#7F8A98] sm:block">
            Security workspace
          </p>
        </div>
      </div>

      <div className="flex min-w-0 items-center gap-3">
        {error ? (
          <p role="alert" className="truncate text-xs text-red-400">
            {error}
          </p>
        ) : (
          <span className="hidden truncate text-sm text-[#A3ADBA] sm:block">
            {user?.email}
          </span>
        )}

        <button
          type="button"
          onClick={() => void handleLogout()}
          className="flex shrink-0 items-center gap-2 rounded-lg p-2 text-sm text-[#A3ADBA] transition-colors hover:bg-[#222A34] hover:text-white"
        >
          <LogOut size={17} />
          Sign out
        </button>
      </div>
    </header>
  );
}
