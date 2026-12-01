import { Route, Routes } from 'react-router-dom';

import OfflineBanner from './components/common/OfflineBanner';
import AdminLayout from './components/layout/AdminLayout';
import DashboardLayout from './components/layout/DashboardLayout';
import FarmerLayout from './components/layout/FarmerLayout';
import ProtectedRoute from './components/routing/ProtectedRoute';
import PublicOnlyRoute from './components/routing/PublicOnlyRoute';
import ScrollToTop from './components/routing/ScrollToTop';

import LandingPage from './pages/LandingPage';
import Login from './pages/auth/Login';
import Register from './pages/auth/Register';

import BookSlot from './pages/farmer/BookSlot';
import FarmerDashboard from './pages/farmer/FarmerDashboard';
import FarmerProcurement from './pages/farmer/FarmerProcurement';
import LiveQueue from './pages/farmer/LiveQueue';
import MyBookings from './pages/farmer/MyBookings';
import Notifications from './pages/farmer/Notifications';
import Payments from './pages/farmer/Payments';
import Profile from './pages/farmer/Profile';

import CentreManagement from './pages/staff/CentreManagement';
import FarmerDirectory from './pages/staff/FarmerDirectory';
import PaymentManagement from './pages/staff/PaymentManagement';
import ProcurementManagement from './pages/staff/ProcurementManagement';
import QueueControl from './pages/staff/QueueControl';
import SlotManagement from './pages/staff/SlotManagement';
import StaffDashboard from './pages/staff/StaffDashboard';

import AdminDashboard from './pages/admin/AdminDashboard';
import AuditLogs from './pages/admin/AuditLogs';
import CropPrices from './pages/admin/CropPrices';
import Reports from './pages/admin/Reports';
import StaffAccounts from './pages/admin/StaffAccounts';
import UserManagement from './pages/admin/UserManagement';

import ReceiptView from './pages/common/ReceiptView';
import SecurityPage from './pages/common/SecurityPage';
import NotFound from './pages/NotFound';

import { ROLES } from './utils/constants';

function App() {
  return (
    <>
      <OfflineBanner />
      <ScrollToTop />

      <Routes>
        <Route element={<PublicOnlyRoute />}>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
        </Route>

        {/* Farmer Routes */}
        <Route element={<ProtectedRoute allowedRoles={[ROLES.FARMER]} />}>
          <Route element={<FarmerLayout />}>
            <Route path="/dashboard" element={<FarmerDashboard />} />
            <Route path="/book-slot" element={<BookSlot />} />
            <Route path="/my-bookings" element={<MyBookings />} />
            <Route path="/queue" element={<LiveQueue />} />
            <Route path="/procurement" element={<FarmerProcurement />} />
            <Route path="/payment" element={<Payments />} />
            <Route path="/notifications" element={<Notifications />} />
            <Route path="/profile" element={<Profile />} />
          </Route>
        </Route>

        {/* Shared Authenticated Receipt Route */}
        <Route element={<ProtectedRoute allowedRoles={[ROLES.FARMER, ROLES.STAFF, ROLES.ADMIN]} />}>
          <Route element={<DashboardLayout />}>
            <Route path="/receipts/:id" element={<ReceiptView />} />
          </Route>
        </Route>

        {/* Staff & Admin Operational Routes */}
        <Route element={<ProtectedRoute allowedRoles={[ROLES.STAFF, ROLES.ADMIN]} />}>
          <Route element={<DashboardLayout />}>
            <Route path="/staff/dashboard" element={<StaffDashboard />} />
            <Route path="/staff/centres" element={<CentreManagement />} />
            <Route path="/staff/slots" element={<SlotManagement />} />
            <Route path="/staff/queue" element={<QueueControl />} />
            <Route path="/staff/procurement" element={<ProcurementManagement />} />
            <Route path="/staff/payments" element={<PaymentManagement />} />
            <Route path="/staff/farmers" element={<FarmerDirectory />} />
            <Route path="/staff/profile" element={<SecurityPage />} />
          </Route>
        </Route>

        {/* Admin-Only Routes */}
        <Route element={<ProtectedRoute allowedRoles={[ROLES.ADMIN]} />}>
          <Route element={<AdminLayout />}>
            <Route path="/admin/dashboard" element={<AdminDashboard />} />
            <Route path="/admin/users" element={<UserManagement />} />
            <Route path="/admin/staff" element={<StaffAccounts />} />
            <Route path="/admin/centres" element={<CentreManagement />} />
            <Route path="/admin/crop-prices" element={<CropPrices />} />
            <Route path="/admin/reports" element={<Reports />} />
            <Route path="/admin/audit-logs" element={<AuditLogs />} />
            <Route path="/admin/profile" element={<SecurityPage />} />
          </Route>
        </Route>

        <Route path="/" element={<LandingPage />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  );
}

export default App;
