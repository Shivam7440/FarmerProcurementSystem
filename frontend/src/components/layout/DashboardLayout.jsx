import { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';

import Navbar from './Navbar';
import Sidebar, { ROLE_NAV_ITEMS } from './Sidebar';

const ROUTE_TITLES = {
  '/dashboard': 'Farmer Dashboard',
  '/book-slot': 'Book Procurement Slot',
  '/my-bookings': 'My Bookings',
  '/queue': 'Live Queue Tracker',
  '/procurement': 'Procurement History',
  '/payment': 'My Payments',
  '/notifications': 'Notifications',
  '/profile': 'My Profile',
  '/staff/dashboard': 'Staff Operations',
  '/staff/queue': 'Queue Control',
  '/staff/farmers': 'Farmer Directory',
  '/staff/centres': 'Procurement Centres',
  '/staff/slots': 'Slot Management',
  '/staff/procurement': 'Procurement Records',
  '/staff/payments': 'Payment Management',
  '/staff/profile': 'Account Security',
  '/admin/dashboard': 'Admin Control Center',
  '/admin/users': 'User Management',
  '/admin/staff': 'Staff Accounts',
  '/admin/centres': 'Centre Monitoring',
  '/admin/crop-prices': 'Crop Price Management',
  '/admin/reports': 'System Analytics',
  '/admin/audit-logs': 'Audit Logs',
  '/admin/profile': 'Account Security',
};

const DashboardLayout = ({ navRole }) => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { pathname } = useLocation();
  const pageTitle = ROUTE_TITLES[pathname] || (pathname.startsWith('/receipts/') ? 'Procurement Receipt' : 'MandiFlow');

  return (
    <div className="min-h-screen overflow-x-hidden bg-cream text-ink">
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        navItems={navRole ? ROLE_NAV_ITEMS[navRole] : undefined}
      />
      <div className="flex min-h-screen flex-col lg:pl-68">
        <Navbar onMenuClick={() => setSidebarOpen((open) => !open)} pageTitle={pageTitle} />
        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

export default DashboardLayout;
