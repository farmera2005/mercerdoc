import { NavLink } from "react-router-dom";

import { isAdmin, useAuth } from "../context/AuthContext";

export function NavBar() {
  const { user, logout } = useAuth();
  if (!user) return null;

  return (
    <header className="navbar">
      <NavLink to="/" className="navbar-brand">
        Mercer Filing Cabinet
      </NavLink>
      <nav className="navbar-links">
        <NavLink to="/" end>
          Files
        </NavLink>
        <NavLink to="/search">Search</NavLink>
        {isAdmin(user) && <NavLink to="/settings">Settings</NavLink>}
      </nav>
      <div className="navbar-user">
        <span>
          {user.full_name} &middot; <span className="text-muted">{user.role}</span>
        </span>
        <button className="btn" onClick={logout}>
          Log out
        </button>
      </div>
    </header>
  );
}
