import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi, beforeEach } from 'vitest';

import ProtectedRoute from '../components/routing/ProtectedRoute';
import ProcurementForm from '../components/procurement/ProcurementForm';
import { AuthContext } from '../context/AuthContext';
import { ToastProvider } from '../context/ToastContext';
import LandingPage from '../pages/LandingPage';
import Login from '../pages/auth/Login';
import BookSlot from '../pages/farmer/BookSlot';
import FarmerDashboard from '../pages/farmer/FarmerDashboard';
import LiveQueue from '../pages/farmer/LiveQueue';
import Payments from '../pages/farmer/Payments';

import { bookingService } from '../services/bookingService';
import { centreService } from '../services/centreService';
import { cropPriceService } from '../services/cropPriceService';
import { farmerService } from '../services/farmerService';
import { paymentService } from '../services/paymentService';
import { queueService } from '../services/queueService';
import { slotService } from '../services/slotService';

vi.mock('../hooks/useQueueSocket', () => ({
  useQueueSocket: vi.fn((slotId) =>
    slotId
      ? {
          queueData: {
            current_token: 'LDH-1201-002',
            waiting_count: 3,
            currently_serving: [
              { booking_id: 2, token_number: 'LDH-1201-002', farmer_name: 'Navjot', status: 'serving' },
            ],
            waiting: [
              {
                booking_id: 99,
                token_number: 'LDH-1201-005',
                farmer_name: 'Gurpreet',
                people_ahead: 1,
                estimated_wait_minutes: 10,
              },
            ],
          },
          connectionStatus: 'connected',
        }
      : { queueData: null, connectionStatus: 'idle' },
  ),
}));

const renderWithProviders = (ui, { authValue = {}, route = '/' } = {}) => {
  const defaultAuth = {
    user: { id: 1, full_name: 'Gurpreet Singh', role: 'FARMER' },
    role: 'FARMER',
    isAuthenticated: true,
    isLoading: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    setUser: vi.fn(),
    ...authValue,
  };

  return render(
    <MemoryRouter initialEntries={[route]}>
      <ToastProvider>
        <AuthContext.Provider value={defaultAuth}>{ui}</AuthContext.Provider>
      </ToastProvider>
    </MemoryRouter>,
  );
};

describe('Frontend P0/P1 UI Tests', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('validates and submits login form', async () => {
    const loginMock = vi.fn().mockResolvedValue({ id: 1, full_name: 'Gurpreet', role: 'FARMER' });
    renderWithProviders(<Login />, { authValue: { isAuthenticated: false, user: null, role: null, login: loginMock } });

    await userEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/email or phone is required/i)).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText(/email or phone/i), 'gurpreet@farmer.in');
    await userEvent.type(screen.getByLabelText(/password/i), 'Farmer@123');
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(loginMock).toHaveBeenCalledWith(
        { identifier: 'gurpreet@farmer.in', password: 'Farmer@123' },
        { staffPortal: false },
      );
    });
  });

  it('blocks unauthorized role on ProtectedRoute and redirects to home route', () => {
    renderWithProviders(
      <Routes>
        <Route element={<ProtectedRoute allowedRoles={['ADMIN']} />}>
          <Route path="/admin/dashboard" element={<div>Admin Secret</div>} />
        </Route>
        <Route path="/dashboard" element={<div>Farmer Home</div>} />
      </Routes>,
      { route: '/admin/dashboard', authValue: { role: 'FARMER', user: { id: 1, role: 'FARMER' } } },
    );

    expect(screen.getByText('Farmer Home')).toBeInTheDocument();
    expect(screen.queryByText('Admin Secret')).not.toBeInTheDocument();
  });

  it('handles FarmerDashboard loading, error with retry, and empty state', async () => {
    vi.spyOn(farmerService, 'getDashboard')
      .mockRejectedValueOnce(new Error('Network down'))
      .mockResolvedValueOnce({
        farmer: { id: 1, full_name: 'Gurpreet', village: 'Sahnewal', district: 'Ludhiana' },
        has_active_booking: false,
        active_booking: null,
        latest_booking: null,
        queue: null,
        latest_procurement: null,
        statistics: { total_bookings: 0, completed_bookings: 0, total_quantity: '0.00', total_earnings: '0.00', pending_payments: '0.00' },
      });

    renderWithProviders(<FarmerDashboard />);

    expect(await screen.findByText(/something went wrong/i)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /retry/i }));
    expect(await screen.findByText(/no active slot booking/i)).toBeInTheDocument();
  });

  it('completes slot booking workflow and shows token confirmation', async () => {
    vi.spyOn(centreService, 'listActive').mockResolvedValue([
      { id: 1, code: 'LDH', name: 'Ludhiana Grain Mandi', location: 'Gill Rd', opening_time: '08:00:00', closing_time: '18:00:00', contact_number: '9815100101' },
    ]);
    vi.spyOn(slotService, 'getAvailable').mockResolvedValue({
      dates: [
        {
          date: '2026-12-03',
          slots: [{ id: 10, start_time: '09:00:00', end_time: '11:00:00', max_farmers: 5, available_count: 3, is_full: false }],
        },
      ],
    });
    vi.spyOn(bookingService, 'create').mockResolvedValue({
      id: 55,
      token_number: 'LDH-1203-003',
      centre_name: 'Ludhiana Grain Mandi',
      slot_date: '2026-12-03',
      slot_start_time: '09:00:00',
      slot_end_time: '11:00:00',
      status: 'confirmed',
    });

    renderWithProviders(<BookSlot />);

    const bookBtn = await screen.findByRole('button', { name: /book this slot/i });
    await userEvent.click(bookBtn);

    expect(await screen.findByText(/slot booking confirmed/i)).toBeInTheDocument();
    expect(screen.getByText('LDH-1203-003')).toBeInTheDocument();
  });

  it('displays live queue updates from mocked WebSocket hook', async () => {
    vi.spyOn(farmerService, 'getDashboard').mockResolvedValue({
      farmer: { id: 1, full_name: 'Gurpreet' },
      has_active_booking: true,
      active_booking: {
        id: 99,
        slot_id: 10,
        token_number: 'LDH-1201-005',
        centre_name: 'Ludhiana Grain Mandi',
        slot_date: '2026-12-01',
        slot_start_time: '09:00:00',
        slot_end_time: '12:00:00',
        status: 'waiting',
      },
      queue: { people_ahead: 2, estimated_wait_minutes: 20, current_token: 'LDH-1201-002' },
    });
    vi.spyOn(queueService, 'getStatus').mockResolvedValue(null);

    renderWithProviders(<LiveQueue />);

    expect((await screen.findAllByText('LDH-1201-005')).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('LDH-1201-002').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Live')).toBeInTheDocument();
  });

  it('computes preview total in ProcurementForm from quantity and rate', async () => {
    vi.spyOn(cropPriceService, 'getCurrent').mockResolvedValue([
      { id: 1, crop_name: 'Wheat', unit: 'Quintal', price_per_unit: '2275.00' },
    ]);

    renderWithProviders(
      <ProcurementForm
        booking={{ booking_id: 1, farmer_name: 'Gurpreet', token_number: 'LDH-1201-001' }}
        onSubmit={vi.fn()}
        onCancel={vi.fn()}
      />,
    );

    await waitFor(() => expect(screen.getByDisplayValue('2275.00')).toBeInTheDocument());
    await userEvent.type(screen.getByLabelText(/quantity/i), '10');
    expect(screen.getByText(/22,750\.00/)).toBeInTheDocument();
  });

  it('renders farmer payment history with record-keeping notice', async () => {
    vi.spyOn(paymentService, 'listMine').mockResolvedValue({
      count: 1,
      results: [
        {
          id: 7,
          procurement_id: 12,
          receipt_number: 'RCP-LDH-20261201-0001',
          crop_name: 'Wheat',
          centre_name: 'Ludhiana Grain Mandi',
          amount: '10000.00',
          procurement_paid: '10000.00',
          procurement_total: '22750.00',
          payment_method: 'upi',
          transaction_id: 'UPI-999',
          procurement_status: 'partial',
          payment_date: '2026-12-01T12:00:00Z',
        },
      ],
    });

    renderWithProviders(<Payments />);

    expect(await screen.findByText('RCP-LDH-20261201-0001')).toBeInTheDocument();
    expect(screen.getByText(/record-keeping notice/i)).toBeInTheDocument();
  });

  it('renders public landing page with features, workflow, roles, and auth links', () => {
    renderWithProviders(<LandingPage />, { authValue: { isAuthenticated: false, user: null, role: null } });

    expect(screen.getByText(/zero-chaos grain procurement/i)).toBeInTheDocument();
    expect(screen.getByText(/how mandiflow manages every grain delivery/i)).toBeInTheDocument();
    expect(screen.getAllByText(/ludhiana grain mandi/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByRole('link', { name: /register as farmer/i }).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByRole('link', { name: /sign in/i }).length).toBeGreaterThanOrEqual(1);
  });
});
