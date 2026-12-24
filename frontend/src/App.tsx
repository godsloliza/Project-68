import { BrowserRouter, Link, Route, Routes } from 'react-router'
import { AuthProvider } from './components/AuthProvider'
import { RequireRole, RequireUser } from './components/Guards'
import { Shell } from './components/Shell'
import { AuditLogs } from './pages/AuditLogs'
import { Dashboard } from './pages/Dashboard'
import { Login } from './pages/Login'
import { Profile } from './pages/Profile'

function NotFound() {
  return (
    <div className="state">
      <h1>ไม่พบหน้านี้</h1>
      <Link to="/">กลับไปหน้าภาพรวม</Link>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route element={<RequireUser />}>
            <Route element={<Shell />}>
              <Route index element={<Dashboard />} />
              <Route path="/profile" element={<Profile />} />
              <Route element={<RequireRole role="admin" />}>
                <Route path="/audit-logs" element={<AuditLogs />} />
              </Route>
              <Route path="*" element={<NotFound />} />
            </Route>
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
