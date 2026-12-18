
import { useLocation } from "react-router-dom";

const pages: Record<string, { title: string; description: string }> = {
  "/repositories": {
    title: "Repositories",
    description: "Manage connected GitHub repositories.",
  },
  "/scans": {
    title: "Scans",
    description: "Review security scan history and execution status.",
  },
  "/vulnerabilities": {
    title: "Vulnerabilities",
    description: "Track and manage detected security findings.",
  },
  "/code-review": {
    title: "Code Review",
    description: "AI-powered code analysis and recommendations.",
  },
  "/reports": {
    title: "Reports",
    description: "Review security reports and analytics.",
  },
  "/settings": {
    title: "Settings",
    description: "Manage your workspace and integrations.",
  },
};

export default function PlaceholderPage() {
  const location = useLocation();
  const page = pages[location.pathname];

  return (
    <div className="mx-auto max-w-7xl">
      <h1 className="text-2xl font-semibold">{page?.title}</h1>

      <p className="mt-2 text-sm text-[#A3ADBA]">
        {page?.description}
      </p>

      <div className="mt-8 rounded-xl border border-[#303741] bg-[#191F27] p-8">
        <p className="text-sm text-[#A3ADBA]">
          This module is under development.
        </p>
      </div>
    </div>
  );
}
