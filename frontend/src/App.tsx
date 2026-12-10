import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { ProtectedRoute } from './components/auth/ProtectedRoute';
import { AdminRoute } from './components/auth/AdminRoute';

const AppShell = lazy(() =>
  import('./components/layout/AppShell').then((m) => ({ default: m.AppShell }))
);

const Login = lazy(() => import('./pages/Login').then((m) => ({ default: m.Login })));
const Signup = lazy(() => import('./pages/Signup').then((m) => ({ default: m.Signup })));
const BrowseView = lazy(() => import('./pages/BrowseView').then((m) => ({ default: m.BrowseView })));
const ResourceDetailView = lazy(() =>
  import('./pages/ResourceDetailView').then((m) => ({ default: m.ResourceDetailView }))
);
const UploadView = lazy(() => import('./pages/UploadView').then((m) => ({ default: m.UploadView })));
const ProfileView = lazy(() =>
  import('./pages/ProfileView').then((m) => ({ default: m.ProfileView }))
);
const BookmarksView = lazy(() =>
  import('./pages/BookmarksView').then((m) => ({ default: m.BookmarksView }))
);
const AdminDashboardView = lazy(() =>
  import('./pages/AdminDashboardView').then((m) => ({ default: m.AdminDashboardView }))
);

const RouteFallback: React.FC = () => (
  <div
    style={{
      minHeight: '40vh',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      color: 'var(--text-muted)',
      fontFamily: 'var(--font-mono)',
      fontSize: '12px',
      letterSpacing: '0.06em',
    }}
  >
    // LOADING VIEW //
  </div>
);

export const App: React.FC = () => {
  return (
    <ErrorBoundary>
      <ThemeProvider>
        <AuthProvider>
          <ToastProvider>
            <BrowserRouter>
              <Suspense fallback={<RouteFallback />}>
                <Routes>
                  {/* Public Authentication Pages */}
                  <Route path="/login" element={<Login />} />
                  <Route path="/signup" element={<Signup />} />

                  {/* Authenticated Application Shell */}
                  <Route
                    element={
                      <ProtectedRoute>
                        <AppShell />
                      </ProtectedRoute>
                    }
                  >
                    <Route path="/" element={<BrowseView />} />
                    <Route path="/resources/:id" element={<ResourceDetailView />} />
                    <Route path="/upload" element={<UploadView />} />
                    <Route path="/profile" element={<ProfileView />} />
                    <Route path="/profile/:id" element={<ProfileView />} />
                    <Route path="/bookmarks" element={<BookmarksView />} />
                    <Route
                      path="/admin"
                      element={
                        <AdminRoute>
                          <AdminDashboardView />
                        </AdminRoute>
                      }
                    />
                  </Route>

                  {/* Fallback */}
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </Suspense>
            </BrowserRouter>
          </ToastProvider>
        </AuthProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
};

export default App;
