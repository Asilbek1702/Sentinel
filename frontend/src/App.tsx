
import { Navigate, Route, Routes } from "react-router-dom";

import AppLayout from "./layouts/AppLayout";
import Dashboard from "./pages/Dashboard";
import PlaceholderPage from "./pages/PlaceholderPage";
import Repositories from "./pages/Repositories";

function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<Dashboard />} />

        <Route path="repositories" element={<Repositories />} />
        <Route path="/scans" element={<PlaceholderPage />} />
        <Route path="/vulnerabilities" element={<PlaceholderPage />} />
        <Route path="/code-review" element={<PlaceholderPage />} />
        <Route path="/reports" element={<PlaceholderPage />} />
        <Route path="/settings" element={<PlaceholderPage />} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

export default App;
