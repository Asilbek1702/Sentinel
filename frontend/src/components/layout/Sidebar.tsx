
import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  FolderGit2,
  ScanSearch,
  ShieldAlert,
  Code2,
  FileBarChart,
  Settings,
  ShieldCheck,
} from "lucide-react";

const navigation = [
  {
    title: "OVERVIEW",
    items: [
      { label: "Dashboard", path: "/", icon: LayoutDashboard },
    ],
  },
  {
    title: "SECURITY",
    items: [
      { label: "Repositories", path: "/repositories", icon: FolderGit2 },
      { label: "Scans", path: "/scans", icon: ScanSearch },
      { label: "Vulnerabilities", path: "/vulnerabilities", icon: ShieldAlert },
      { label: "Code Review", path: "/code-review", icon: Code2 },
    ],
  },
  {
    title: "MANAGEMENT",
    items: [
      { label: "Reports", path: "/reports", icon: FileBarChart },
      { label: "Settings", path: "/settings", icon: Settings },
    ],
  },
];

export default function Sidebar() {
  return (
    <aside className="flex h-screen w-64 shrink-0 flex-col border-r border-[#303741] bg-[#141920]">
      <div className="flex h-16 items-center gap-3 border-b border-[#303741] px-6">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#65C99A]/10">
          <ShieldCheck size={19} className="text-[#65C99A]" />
        </div>

        <div>
          <h1 className="text-sm font-semibold tracking-[0.12em]">
            SENTINEL
          </h1>
          <p className="text-[10px] tracking-wider text-[#A3ADBA]">
            SECURITY PLATFORM
          </p>
        </div>
      </div>

      <nav className="flex-1 space-y-7 overflow-y-auto px-3 py-6">
        {navigation.map((group) => (
          <div key={group.title}>
            <p className="mb-3 px-3 text-[10px] font-semibold tracking-[0.15em] text-[#778391]">
              {group.title}
            </p>

            <div className="space-y-1">
              {group.items.map((item) => {
                const Icon = item.icon;

                return (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    end={item.path === "/"}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors ${
                        isActive
                          ? "bg-[#65C99A]/10 text-[#65C99A]"
                          : "text-[#A3ADBA] hover:bg-[#222A34] hover:text-[#F1F4F7]"
                      }`
                    }
                  >
                    <Icon size={17} strokeWidth={1.8} />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-[#303741] p-4">
        <div className="flex items-center gap-3 rounded-lg bg-[#191F27] p-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#303741] text-xs font-semibold">
            ST
          </div>

          <div className="min-w-0">
            <p className="truncate text-xs font-medium">SENTINEL Team</p>
            <p className="text-[10px] text-[#A3ADBA]">Free workspace</p>
          </div>
        </div>
      </div>
    </aside>
  );
}
