import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell, ChevronDown, LogOut, Menu, User } from 'lucide-react';

import { useNotifications } from '../../context/NotificationContext';
import { useAuth } from '../../hooks/useAuth';
import { ROLES } from '../../utils/constants';

const Navbar = ({ onMenuClick, pageTitle = 'Dashboard' }) => {
  const { user, role, logout } = useAuth();
  const { unreadCount } = useNotifications();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    const closeOnOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', closeOnOutside);
    return () => document.removeEventListener('mousedown', closeOnOutside);
  }, []);

  const profileRoute =
    role === ROLES.FARMER ? '/profile' : role === ROLES.STAFF ? '/staff/profile' : '/admin/profile';

  const notifRoute = role === ROLES.FARMER ? '/notifications' : null;

  return (
    <header className="no-print sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-border bg-surface/95 px-4 backdrop-blur-xs sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-border bg-surface text-ink hover:bg-cream lg:hidden cursor-pointer"
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div className="truncate text-base font-bold text-ink sm:text-lg">{pageTitle}</div>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        {notifRoute && (
          <Link
            to={notifRoute}
            className="relative inline-flex h-10 w-10 items-center justify-center rounded-xl border border-border bg-surface text-ink hover:bg-cream"
            aria-label={`Notifications (${unreadCount} unread)`}
          >
            <Bell className="h-5 w-5 text-forest" />
            {unreadCount > 0 && (
              <span className="absolute -top-1 -right-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-forest px-1 text-[11px] font-bold text-lime">
                {unreadCount > 99 ? '99+' : unreadCount}
              </span>
            )}
          </Link>
        )}

        <div className="relative" ref={menuRef}>
          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            className="flex min-h-10 items-center gap-2 rounded-xl border border-border bg-surface px-2.5 py-1.5 text-sm font-medium text-ink hover:bg-cream cursor-pointer"
            aria-expanded={menuOpen}
          >
            <span className="flex h-7 w-7 items-center justify-center rounded-full bg-forest text-xs font-bold text-lime">
              {user?.full_name?.charAt(0)?.toUpperCase() || '?'}
            </span>
            <span className="hidden max-w-36 truncate sm:inline">{user?.full_name}</span>
            <ChevronDown className="h-4 w-4 text-muted" />
          </button>

          {menuOpen && (
            <div className="absolute right-0 mt-2 w-56 rounded-2xl border border-border bg-surface p-2 shadow-lg">
              <div className="border-b border-border px-3 py-2">
                <div className="truncate text-sm font-bold text-ink">{user?.full_name}</div>
                <div className="truncate text-xs text-muted">{user?.email}</div>
              </div>
              <Link
                to={profileRoute}
                onClick={() => setMenuOpen(false)}
                className="mt-1 flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium text-ink hover:bg-cream"
              >
                <User className="h-4 w-4 text-forest" />
                Profile &amp; Password
              </Link>
              <button
                type="button"
                onClick={() => {
                  setMenuOpen(false);
                  logout();
                }}
                className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm font-medium text-red-700 hover:bg-red-50 cursor-pointer"
              >
                <LogOut className="h-4 w-4" />
                Sign out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};

export default Navbar;
