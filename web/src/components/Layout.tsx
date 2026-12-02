// Shared shell around every screen: brand, the four evergreen links, and the
// routed screen in the middle. Styling stays in Layout.css with variables so
// Design (D3/D4) can retheme it without touching this file.
import { Link, Outlet } from "react-router";
import "./Layout.css";

const navLinks = [
  { to: "/", label: "Home" },
  { to: "/devices", label: "Devices" },
  { to: "/account", label: "Account" },
  { to: "/help", label: "Help" },
];

export default function Layout() {
  return (
    <div className="layout">
      <nav className="layout-nav" aria-label="Main">
        <Link to="/" className="layout-brand">
          Sprout
        </Link>
        <div className="layout-links">
          {navLinks.map(({ to, label }) => (
            <Link key={to} to={to} className="layout-link">
              {label}
            </Link>
          ))}
        </div>
      </nav>
      <main className="layout-main">
        <Outlet />
      </main>
    </div>
  );
}
