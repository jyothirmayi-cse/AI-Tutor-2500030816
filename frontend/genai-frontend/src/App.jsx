import './App.css'
import AdminDashboard from './pages/admin/AdminDashboard.jsx'
import LoginPage from './pages/public/LoginPage.jsx'
import HomePage from './pages/public/HomePage.jsx'
import RegistrationPage from './pages/public/RegistrationPage.jsx'
import LearnerDashboard from './pages/learner/LearnerDashboard.jsx'

function App() {
  const path = window.location.pathname.replace(/\/+$/, '') || '/'

  if (path === '/register') {
    return <RegistrationPage />
  }

  if (path === '/login') {
    return (
      <LoginPage
        initialRole={new URLSearchParams(window.location.search).get('role') === 'admin' ? 'admin' : 'learner'}
      />
    )
  }

  if (path === '/admin/login') {
    return <LoginPage initialRole="admin" showRoleSwitch={false} />
  }

  if (path === '/learner' || path.startsWith('/learner/')) {
    const page = path.split('/')[2] || 'home'
    return <LearnerDashboard page={page} />
  }

  if (path === '/admin' || path.startsWith('/admin/')) {
    const page = path.split('/')[2] || 'home'
    return <AdminDashboard page={page} />
  }

  return <HomePage />
}

export default App
