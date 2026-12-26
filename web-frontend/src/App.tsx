import { BrowserRouter as Router } from 'react-router-dom'
import AppRoutes from './AppRoutes'
import { Toaster } from './components/ui/toaster'
import { AccountModeProvider } from './contexts/AccountModeContext'
import { AuthProvider } from './contexts/AuthContext'
import { PermissionProvider } from './contexts/PermissionContext'
import { ProfileProvider } from './contexts/ProfileContext'
import VideoCallManager from './components/video/VideoCallManager'
import './App.css'

function App() {
  return (
    <Router>
      <AuthProvider>
        <AccountModeProvider>
          <ProfileProvider>
            <PermissionProvider>
              <VideoCallManager />
              <AppRoutes />
              <Toaster />
            </PermissionProvider>
          </ProfileProvider>
        </AccountModeProvider>
      </AuthProvider>
    </Router>
  )
}

export default App
