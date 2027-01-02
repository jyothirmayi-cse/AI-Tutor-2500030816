import Brand from '../../components/Brand.jsx'
import UiIcon from '../../components/UiIcon.jsx'
import '../../components/RoleNavbar.css'

const adminLinks = [
  { label: 'Home', path: '/admin', page: 'home', icon: 'home' },
  { label: 'Learners', path: '/admin/learners', page: 'learners', icon: 'users' },
  { label: 'GenAI', path: '/admin/topics', page: 'topics', icon: 'sparkles' },
  { label: 'Progress', path: '/admin/progress', page: 'progress', icon: 'chart' },
  { label: 'Profile', path: '/admin/profile', page: 'profile', icon: 'user' },
]

function AdminNavbar({ activePage }) {
  return (
    <header className="role-header admin-header">
      <nav className="role-navbar" aria-label="Administrator navigation">
        <Brand />
        <div className="role-nav-links">
          {adminLinks.map((link) => (
            <a
              aria-current={activePage === link.page ? 'page' : undefined}
              className={activePage === link.page ? 'active' : ''}
              href={link.path}
              key={link.page}
            >
              <UiIcon name={link.icon} />
              <span>{link.label}</span>
            </a>
          ))}
        </div>
        <div className="role-nav-actions">
          <span className="role-identity"><span className="identity-dot"><UiIcon name="user" size={15} /></span> Admin</span>
          <a className="role-signout" href="/" aria-label="Sign out">
            <UiIcon name="logout" size={16} /><span>Sign out</span>
          </a>
        </div>
      </nav>
    </header>
  )
}

export default AdminNavbar
