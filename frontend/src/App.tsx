
import { Navigate, Route, Routes } from "react-router-dom";

import RequireAuth from "./components/auth/RequireAuth";
import AppLayout from "./layouts/AppLayout";
import AuthPage from "./pages/AuthPage";
import Dashboard from "./pages/Dashboard";
import FindingDetails from "./pages/FindingDetails";
import PlaceholderPage from "./pages/PlaceholderPage";
import Repositories from "./pages/Repositories";
import ScanDetails from "./pages/ScanDetails";
import Scans from "./pages/Scans";
import Vulnerabilities from "./pages/Vulnerabilities";

function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />

      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Dashboard />} />

          <Route path="/repositories" element={<Repositories />} />
          <Route path="/scans" element={<Scans />} />
          <Route path="/scans/:scanId" element={<ScanDetails />} />
          <Route path="/vulnerabilities" element={<Vulnerabilities />} />
          <Route
            path="/vulnerabilities/:findingId"
            element={<FindingDetails />}
          />
          <Route path="/code-review" element={<PlaceholderPage />} />
          <Route path="/reports" element={<PlaceholderPage />} />
          <Route path="/settings" element={<PlaceholderPage />} />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Route>
    </Routes>
  );
}

export default App;
