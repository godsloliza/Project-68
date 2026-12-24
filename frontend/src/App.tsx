import { BrowserRouter, Link, Route, Routes } from 'react-router'
import { AuthProvider } from './components/AuthProvider'
import { RequireRole, RequireUser } from './components/Guards'
import { Shell } from './components/Shell'
import { ToastProvider } from './components/Toasts'
import { AuditLogs } from './pages/AuditLogs'
import { CourseDetail } from './pages/CourseDetail'
import { Courses } from './pages/Courses'
import { Dashboard } from './pages/Dashboard'
import { ImportUsers } from './pages/ImportUsers'
import { Login } from './pages/Login'
import { Profile } from './pages/Profile'
import { SectionDetail } from './pages/SectionDetail'
import { Users } from './pages/Users'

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
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route element={<RequireUser />}>
              <Route element={<Shell />}>
                <Route index element={<Dashboard />} />
                <Route path="/profile" element={<Profile />} />
                <Route path="/courses" element={<Courses />} />
                <Route element={<RequireRole roles={['teacher', 'admin']} />}>
                  <Route path="/courses/:id" element={<CourseDetail />} />
                  <Route path="/sections/:id" element={<SectionDetail />} />
                </Route>
                <Route element={<RequireRole roles={['admin']} />}>
                  <Route path="/users" element={<Users />} />
                  <Route path="/users/import" element={<ImportUsers />} />
                  <Route path="/audit-logs" element={<AuditLogs />} />
                </Route>
                <Route path="*" element={<NotFound />} />
              </Route>
            </Route>
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  )
}
