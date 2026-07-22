import { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { api } from "./api/client";
import { NavBar } from "./components/NavBar";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { CabinetDetail } from "./pages/CabinetDetail";
import { Cabinets } from "./pages/Cabinets";
import { FileDetail } from "./pages/FileDetail";
import { FileTemplates } from "./pages/FileTemplates";
import { Login } from "./pages/Login";
import { SearchPage } from "./pages/SearchPage";
import { SectionDetail } from "./pages/SectionDetail";
import { Settings } from "./pages/Settings";
import { SetupWizard } from "./pages/SetupWizard";
import type { SetupStatus } from "./types";

export default function App() {
  // Whether any account exists yet. null while the initial check is in flight.
  // Checked before rendering routes so a fresh install lands on the setup
  // wizard instead of a login screen nobody can pass.
  const [needsSetup, setNeedsSetup] = useState<boolean | null>(null);

  useEffect(() => {
    api
      .get<SetupStatus>("/setup/status")
      .then((status) => setNeedsSetup(status.needs_setup))
      .catch(() => setNeedsSetup(false));
  }, []);

  if (needsSetup === null) {
    return <div className="main-content">Loading...</div>;
  }

  return (
    <BrowserRouter>
      <AuthProvider>
        <div className="app-shell">
          <NavBar />
          <div className="main-content">
            <Routes>
              <Route
                path="/setup"
                element={
                  needsSetup ? (
                    <SetupWizard onComplete={() => setNeedsSetup(false)} />
                  ) : (
                    <Navigate to="/" replace />
                  )
                }
              />
              <Route path="/login" element={needsSetup ? <Navigate to="/setup" replace /> : <Login />} />
              <Route
                path="/"
                element={
                  needsSetup ? (
                    <Navigate to="/setup" replace />
                  ) : (
                    <ProtectedRoute>
                      <Cabinets />
                    </ProtectedRoute>
                  )
                }
              />
              <Route
                path="/cabinets/:cabinetId"
                element={
                  <ProtectedRoute>
                    <CabinetDetail />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/files/:fileId"
                element={
                  <ProtectedRoute>
                    <FileDetail />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/sections/:sectionId"
                element={
                  <ProtectedRoute>
                    <SectionDetail />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/search"
                element={
                  <ProtectedRoute>
                    <SearchPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/settings"
                element={
                  <ProtectedRoute adminOnly>
                    <Settings />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/templates"
                element={
                  <ProtectedRoute>
                    <FileTemplates />
                  </ProtectedRoute>
                }
              />
            </Routes>
          </div>
        </div>
      </AuthProvider>
    </BrowserRouter>
  );
}
