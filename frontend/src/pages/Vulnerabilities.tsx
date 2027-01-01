import FindingsExplorer from "../components/findings/FindingsExplorer";

export default function Vulnerabilities() {
  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Vulnerabilities
        </h1>
        <p className="mt-1 text-sm text-[#A3ADBA]">
          Findings from the latest completed scan of each repository.
        </p>
      </div>

      <FindingsExplorer />
    </div>
  );
}
