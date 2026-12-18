
import { useLocation } from "react-router-dom";
import { Bell, Search } from "lucide-react";

const pageTitles: Record<string, string> = {
  "/": "Dashboard",
  "/repositories": "Repositories",
  "/scans": "Scans",
  "/vulnerabilities": "Vulnerabilities",
  "/code-review": "Code Review",
  "/reports": "Reports",
  "/settings": "Settings",
};

export default function Header() {
  const location = useLocation();
  const title = pageTitles[location.pathname] ?? "SENTINEL";

  return (
    <header className="flex h-16 items-center justify-between border-b border-[#303741] bg-[#141920] px-4 sm:px-8">
      <div>
        <h2 className="text-sm font-medium">{title}</h2>
        <p className="hidden text-xs text-[#778391] sm:block">
          Security workspace
        </p>
      </div>

      <div className="flex items-center gap-3">
        <button
          type="button"
          aria-label="Search"
          className="rounded-lg p-2 text-[#A3ADBA] transition-colors hover:bg-[#222A34] hover:text-white"
        >
          <Search size={18} />
        </button>

        <button
          type="button"
          aria-label="Notifications"
          className="relative rounded-lg p-2 text-[#A3ADBA] transition-colors hover:bg-[#222A34] hover:text-white"
        >
          <Bell size={18} />
          <span className="absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-[#65C99A]" />
        </button>

        <div className="ml-1 flex h-8 w-8 items-center justify-center rounded-full border border-[#303741] bg-[#222A34] text-xs font-medium">
          ST
        </div>
      </div>
    </header>
  );
}
