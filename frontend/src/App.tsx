import { BrowserRouter, Route, Routes } from "react-router-dom";

import { NavBar } from "./components/NavBar";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { Dashboard } from "./pages/Dashboard";
import { FileDetail } from "./pages/FileDetail";
import { Login } from "./pages/Login";
import { SearchPage } from "./pages/SearchPage";
import { SectionDetail } from "./pages/SectionDetail";

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <div className="app-shell">
          <NavBar />
          <div className="main-content">
            <Routes>
              <Route path="/login" element={<Login />} />
              <Route
                path="/"
                element={
                  <ProtectedRoute>
                    <Dashboard />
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
            </Routes>
          </div>
        </div>
      </AuthProvider>
    </BrowserRouter>
  );
}
