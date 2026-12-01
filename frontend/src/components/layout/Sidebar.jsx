import { NavLink } from 'react-router-dom';
import {
  BarChart3,
  Bell,
  Building2,
  CalendarClock,
  CalendarPlus,
  ClipboardList,
  IndianRupee,
  KeyRound,
  LayoutDashboard,
  Radio,
  ShieldCheck,
  Sprout,
  Tags,
  User,
  UserCog,
  Users,
  Wheat,
  X,
} from 'lucide-react';

import { useAuth } from '../../hooks/useAuth';
import { ROLES } from '../../utils/constants';

export const ROLE_NAV_ITEMS = {
  [ROLES.FARMER]: [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/book-slot', label: 'Book Slot', icon: CalendarPlus },
    { to: '/my-bookings', label: 'My Bookings', icon: ClipboardList },
    { to: '/queue', label: 'Live Queue', icon: Radio },
    { to: '/procurement', label: 'Procurements', icon: Wheat },
    { to: '/payment', label: 'Payments', icon: IndianRupee },
    { to: '/notifications', label: 'Notifications', icon: Bell },
    { to: '/profile', label: 'My Profile', icon: User },
  ],
  [ROLES.STAFF]: [
    { to: '/staff/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/staff/queue', label: 'Queue Control', icon: Radio },
    { to: '/staff/farmers', label: 'Farmers', icon: Users },
    { to: '/staff/centres', label: 'My Centres', icon: Building2 },
    { to: '/staff/slots', label: 'Slots', icon: CalendarClock },
    { to: '/staff/procurement', label: 'Procurement', icon: Wheat },
    { to: '/staff/payments', label: 'Payments', icon: IndianRupee },
    { to: '/staff/profile', label: 'Security', icon: KeyRound },
  ],
  [ROLES.ADMIN]: [
    { to: '/admin/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/staff/queue', label: 'Queue Control', icon: Radio },
    { to: '/admin/users', label: 'Users', icon: Users },
    { to: '/admin/staff', label: 'Staff Accounts', icon: UserCog },
    { to: '/admin/centres', label: 'Centres', icon: Building2 },
    { to: '/staff/slots', label: 'Slots', icon: CalendarClock },
    { to: '/admin/crop-prices', label: 'Crop Prices', icon: Tags },
    { to: '/admin/reports', label: 'Analytics', icon: BarChart3 },
    { to: '/admin/audit-logs', label: 'Audit Logs', icon: ShieldCheck },
    { to: '/admin/profile', label: 'Security', icon: KeyRound },
  ],
};

const Sidebar = ({ isOpen, onClose, navItems }) => {
  const { user, role } = useAuth();
  const items = navItems || ROLE_NAV_ITEMS[role] || [];

  return (
    <>
      {isOpen && (
        <div
          className="no-print fixed inset-0 z-40 bg-ink/50 backdrop-blur-xs lg:hidden"
          onClick={onClose}
          role="presentation"
        />
      )}

      <aside
        className={`no-print fixed inset-y-0 left-0 z-50 flex w-68 flex-col bg-forest-dark text-white transition-transform duration-200 lg:translate-x-0 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-lime text-forest-dark">
              <Sprout className="h-6 w-6" aria-hidden="true" />
            </div>
            <div>
              <div className="text-base font-bold tracking-tight">MandiFlow</div>
              <div className="text-xs text-white/70">Procurement &amp; Queue</div>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-white/75 hover:bg-white/10 lg:hidden cursor-pointer"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="border-b border-white/10 px-5 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-forest text-sm font-bold text-lime">
              {user?.full_name?.charAt(0)?.toUpperCase() || '?'}
            </div>
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold">{user?.full_name}</div>
              <div className="text-xs font-medium text-lime/90">{role}</div>
            </div>
          </div>
        </div>

        <nav aria-label="Sidebar Navigation" className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {items.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={onClose}
                className={({ isActive }) =>
                  `flex min-h-11 items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-lime text-forest-dark font-semibold'
                      : 'text-white/80 hover:bg-white/10 hover:text-white'
                  }`
                }
              >
                <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                <span className="truncate">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </aside>
    </>
  );
};

export default Sidebar;
