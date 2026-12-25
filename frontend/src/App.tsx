import { BrowserRouter, Route, Routes } from 'react-router'
import { AuthProvider } from './components/AuthProvider'
import { RequireRole, RequireUser } from './components/Guards'
import { MotionRoot } from './components/Motion'
import { Shell } from './components/Shell'
import { NotFound } from './components/States'
import { AssignmentDetail } from './pages/AssignmentDetail'
import { AssignmentEdit } from './pages/AssignmentEdit'
import { Assignments } from './pages/Assignments'
import { AuditLogs } from './pages/AuditLogs'
import { CourseDetail } from './pages/CourseDetail'
import { Courses } from './pages/Courses'
import { Dashboard } from './pages/Dashboard'
import { ImportUsers } from './pages/ImportUsers'
import { Login } from './pages/Login'
import { Notifications } from './pages/Notifications'
import { Profile } from './pages/Profile'
import { Reports } from './pages/Reports'
import { SectionDetail } from './pages/SectionDetail'
import { AiChecks } from './pages/AiChecks'
import { SimilarPairs } from './pages/SimilarPairs'
import { SimilarityPair } from './pages/SimilarityPair'
import { SimilarityRun } from './pages/SimilarityRun'
import { StudentDetail } from './pages/StudentDetail'
import { Students } from './pages/Students'
import { SubmissionDetail } from './pages/SubmissionDetail'
import { Submissions } from './pages/Submissions'
import { Submit } from './pages/Submit'
import { SystemSettings } from './pages/SystemSettings'
import { Users } from './pages/Users'

export default function App() {
  return (
    <BrowserRouter>
      <MotionRoot>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route element={<RequireUser />}>
              <Route element={<Shell />}>
                <Route index element={<Dashboard />} />
                <Route path="/profile" element={<Profile />} />
                <Route path="/notifications" element={<Notifications />} />
                <Route path="/reports" element={<Reports />} />
                <Route path="/courses" element={<Courses />} />
                <Route path="/assignments" element={<Assignments />} />
                <Route path="/assignments/:id" element={<AssignmentDetail />} />
                <Route path="/submissions" element={<Submissions />} />
                <Route path="/submissions/:id" element={<SubmissionDetail />} />
                <Route element={<RequireRole roles={['student']} />}>
                  <Route path="/assignments/:id/submit" element={<Submit />} />
                </Route>
                <Route element={<RequireRole roles={['teacher', 'admin']} />}>
                  <Route path="/courses/:id" element={<CourseDetail />} />
                  <Route path="/assignments/new" element={<AssignmentEdit />} />
                  <Route path="/assignments/:id/edit" element={<AssignmentEdit />} />
                  <Route path="/sections/:id" element={<SectionDetail />} />
                  <Route path="/students" element={<Students />} />
                  <Route path="/students/:id" element={<StudentDetail />} />
                  <Route path="/ai-checks" element={<AiChecks />} />
                  <Route path="/similarity" element={<SimilarPairs />} />
                  <Route path="/similarity/:id" element={<SimilarityRun />} />
                  <Route path="/similarity/pairs/:id" element={<SimilarityPair />} />
                </Route>
                <Route element={<RequireRole roles={['admin']} />}>
                  <Route path="/users" element={<Users />} />
                  <Route path="/users/import" element={<ImportUsers />} />
                  <Route path="/audit-logs" element={<AuditLogs />} />
                  <Route path="/settings" element={<SystemSettings />} />
                </Route>
                <Route path="*" element={<NotFound />} />
              </Route>
            </Route>
          </Routes>
        </AuthProvider>
      </MotionRoot>
    </BrowserRouter>
  )
}
