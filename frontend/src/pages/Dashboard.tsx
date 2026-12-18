
const statistics = [
  { label: "Repositories", value: "0", description: "Connected repositories" },
  { label: "Total Scans", value: "0", description: "All security scans" },
  { label: "Open Findings", value: "0", description: "Issues requiring attention" },
  { label: "Critical Issues", value: "0", description: "Highest severity findings" },
];

export default function Dashboard() {
  return (
    <div className="mx-auto max-w-7xl space-y-8">
      <section>
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">
              Security Overview
            </h1>
            <p className="mt-2 text-sm text-[#A3ADBA]">
              Monitor your repositories and security posture.
            </p>
          </div>

          <button
            type="button"
            className="w-fit rounded-lg bg-[#65C99A] px-4 py-2.5 text-sm font-semibold text-[#101318] transition-colors hover:bg-[#7DDBAE]"
          >
            Connect Repository
          </button>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {statistics.map((item) => (
          <div
            key={item.label}
            className="rounded-xl border border-[#303741] bg-[#191F27] p-5"
          >
            <p className="text-sm text-[#A3ADBA]">{item.label}</p>

            <p className="mt-4 text-3xl font-semibold tracking-tight">
              {item.value}
            </p>

            <p className="mt-2 text-xs text-[#778391]">
              {item.description}
            </p>
          </div>
        ))}
      </section>

      <section className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <div className="rounded-xl border border-[#303741] bg-[#191F27] p-6 xl:col-span-2">
          <h2 className="font-medium">Security Activity</h2>

          <div className="flex min-h-56 flex-col items-center justify-center text-center">
            <p className="text-sm text-[#A3ADBA]">
              No scan activity yet.
            </p>
            <p className="mt-2 text-xs text-[#778391]">
              Connect a repository to start your first security scan.
            </p>
          </div>
        </div>

        <div className="rounded-xl border border-[#303741] bg-[#191F27] p-6">
          <h2 className="font-medium">Findings by Severity</h2>

          <div className="flex min-h-56 items-center justify-center">
            <p className="text-sm text-[#778391]">
              No findings available.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
