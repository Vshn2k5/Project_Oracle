import { Navigate, Route, Routes } from 'react-router-dom';
import type { ReactNode } from 'react';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/Dashboard/DashboardPage';
import GraphPage from './pages/GraphPage';
import AskOraclePage from './pages/AskOraclePage';
import DocumentsPage from './pages/DocumentsPage';
import DocumentReaderPage from './pages/DocumentReaderPage';
import HistoryListPage from './pages/HistoryListPage';
import HistoryDetailPage from './pages/HistoryDetailPage';

import SettingsPage from './pages/SettingsPage';
import { authService } from './services/auth';

function ProtectedRoute({ children }: { children: ReactNode }) {
  return authService.getCurrentUser() ? children : <Navigate to="/" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LoginPage />} />
      <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
      <Route path="/graph/*" element={<ProtectedRoute><GraphPage /></ProtectedRoute>} />
      <Route path="/ask/*" element={<ProtectedRoute><AskOraclePage /></ProtectedRoute>} />
      <Route path="/documents" element={<ProtectedRoute><DocumentsPage /></ProtectedRoute>} />
      <Route path="/documents/:documentId" element={<ProtectedRoute><DocumentReaderPage /></ProtectedRoute>} />
      <Route path="/history" element={<ProtectedRoute><HistoryListPage /></ProtectedRoute>} />
      <Route path="/history/:analysisId" element={<ProtectedRoute><HistoryDetailPage /></ProtectedRoute>} />
      <Route path="/settings/*" element={<ProtectedRoute><SettingsPage /></ProtectedRoute>} />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
