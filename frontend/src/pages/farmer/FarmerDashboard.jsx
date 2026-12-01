import { useCallback, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CalendarPlus,
  CheckCircle2,
  Clock,
  IndianRupee,
  Radio,
  Receipt,
  RefreshCw,
  Users,
  Wheat,
} from 'lucide-react';

import Button from '../../components/common/Button';
import Card, { CardBody, CardHeader, CardTitle } from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import PageHeader from '../../components/common/PageHeader';
import { SkeletonStatRow } from '../../components/common/Skeleton';
import StatCard from '../../components/common/StatCard';
import StatusBadge from '../../components/common/StatusBadge';
import ConnectionStatus from '../../components/queue/ConnectionStatus';
import TokenPill from '../../components/queue/TokenPill';
import { useToast } from '../../context/ToastContext';
import { useFetch } from '../../hooks/useFetch';
import { usePageTitle } from '../../hooks/usePageTitle';
import { useQueueSocket } from '../../hooks/useQueueSocket';
import { getErrorMessage } from '../../services/api';
import { bookingService } from '../../services/bookingService';
import { farmerService } from '../../services/farmerService';
import { formatCurrency, formatDate, formatDuration, formatTime } from '../../utils/formatters';

const FarmerDashboard = () => {
  usePageTitle('Farmer Dashboard');
  const toast = useToast();

  const fetchDashboard = useCallback(() => farmerService.getDashboard(), []);
  const { data, isLoading, error, refetch } = useFetch(fetchDashboard);

  const activeBooking = data?.active_booking;
  const socketSlotId = data?.has_active_booking ? activeBooking?.slot_id : null;

  const { queueData: liveQueue, connectionStatus } = useQueueSocket(socketSlotId, {
    onReconnect: refetch,
    onCalled: (payload) => {
      if (payload?.booking_id === activeBooking?.id) {
        toast.success(`Token ${payload.token_number} called! Proceed to the counter.`);
        refetch();
      }
    },
  });

  useEffect(() => {
    if (liveQueue) {
      refetch();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [liveQueue?.current_token, liveQueue?.waiting_count]);

  const handleCheckIn = async () => {
    if (!activeBooking) return;
    try {
      await bookingService.checkIn(activeBooking.id);
      toast.success('Checked in! You are now in the waiting queue.');
      refetch();
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  if (isLoading && !data) {
    return (
      <div className="space-y-6">
        <SkeletonStatRow count={4} />
      </div>
    );
  }

  if (error && !data) {
    return <ErrorState message={error} onRetry={refetch} />;
  }

  const { farmer, latest_booking: latestBooking, queue, latest_procurement: latestProc, statistics } = data || {};
  const myWaitingRow = liveQueue?.waiting?.find((w) => w.booking_id === activeBooking?.id);
  const effectivePeopleAhead = myWaitingRow ? myWaitingRow.people_ahead : queue?.people_ahead;
  const effectiveEta = myWaitingRow ? myWaitingRow.estimated_wait_minutes : queue?.estimated_wait_minutes;
  const effectiveCurrentToken = liveQueue?.current_token ?? queue?.current_token;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome, ${farmer?.full_name || 'Farmer'}`}
        subtitle={`${farmer?.village || ''}, ${farmer?.district || ''} — Your procurement & queue overview`}
      >
        <Button variant="secondary" size="sm" onClick={refetch} disabled={isLoading}>
          <RefreshCw className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
        <Link to="/book-slot">
          <Button variant="lime" size="sm">
            <CalendarPlus className="h-4 w-4" />
            Book New Slot
          </Button>
        </Link>
      </PageHeader>

      {activeBooking ? (
        <Card dark className="overflow-hidden">
          <CardBody className="flex flex-col justify-between gap-6 p-6 md:flex-row md:items-center">
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="text-xs font-bold uppercase tracking-wider text-lime">
                  {activeBooking.status === 'confirmed' ? 'Upcoming Booking' : 'Live Queue Active'}
                </span>
                <StatusBadge status={activeBooking.status} />
                <ConnectionStatus status={connectionStatus} />
              </div>
              <div className="text-2xl font-bold">{activeBooking.centre_name}</div>
              <div className="flex flex-wrap items-center gap-4 text-sm text-white/80">
                <span>{formatDate(activeBooking.slot_date)}</span>
                <span>
                  {formatTime(activeBooking.slot_start_time)} – {formatTime(activeBooking.slot_end_time)}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <div>
                  <div className="text-xs text-white/70">My Token</div>
                  <div className="mt-1">
                    <TokenPill token={activeBooking.token_number} highlight size="lg" />
                  </div>
                </div>
                <div className="rounded-2xl bg-white/10 px-4 py-2">
                  <div className="text-xs text-white/70">Now Serving</div>
                  <div className="font-mono text-lg font-bold text-white">{effectiveCurrentToken || 'Waiting'}</div>
                </div>
                <div className="rounded-2xl bg-white/10 px-4 py-2">
                  <div className="text-xs text-white/70">People Ahead</div>
                  <div className="text-lg font-bold text-white">{effectivePeopleAhead ?? 0}</div>
                </div>
                <div className="rounded-2xl bg-white/10 px-4 py-2">
                  <div className="text-xs text-white/70">Estimated Wait</div>
                  <div className="text-lg font-bold text-lime">{formatDuration(effectiveEta ?? 0)}</div>
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              {activeBooking.status === 'confirmed' && (
                <Button variant="lime" onClick={handleCheckIn}>
                  <CheckCircle2 className="h-4 w-4" />
                  Check In Now
                </Button>
              )}
              <Link to="/queue">
                <Button variant="secondary" className="border-white/20 bg-white/10 text-white hover:bg-white/20">
                  <Radio className="h-4 w-4 text-lime" />
                  Live Queue
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
            </div>
          </CardBody>
        </Card>
      ) : (
        <EmptyState
          icon={CalendarPlus}
          title="No active slot booking"
          message="Book a procurement slot at your nearest Punjab mandi to get a queue token and skip waiting lines."
          action={
            <Link to="/book-slot">
              <Button variant="primary">Book a Slot Now</Button>
            </Link>
          }
        />
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          icon={Wheat}
          label="Total Quantity Sold"
          value={`${statistics?.total_quantity ?? '0.00'} Qtl`}
          subtext={`${statistics?.completed_bookings ?? 0} completed visits`}
        />
        <StatCard
          icon={IndianRupee}
          label="Total Earnings Received"
          value={formatCurrency(statistics?.total_earnings ?? 0)}
          subtext="Verified installments"
          highlight
        />
        <StatCard
          icon={Clock}
          label="Pending Payments"
          value={formatCurrency(statistics?.pending_payments ?? 0)}
          subtext="Outstanding balance"
        />
        <StatCard
          icon={Users}
          label="Total Bookings"
          value={statistics?.total_bookings ?? 0}
          subtext="All-time visits"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Latest Booking</CardTitle>
            <Link to="/my-bookings" className="text-sm font-semibold text-forest hover:underline">
              View all
            </Link>
          </CardHeader>
          <CardBody>
            {latestBooking ? (
              <div className="space-y-3 text-sm">
                <div className="flex items-center justify-between">
                  <TokenPill token={latestBooking.token_number} />
                  <StatusBadge status={latestBooking.status} />
                </div>
                <div className="font-semibold text-ink">{latestBooking.centre_name}</div>
                <div className="text-muted">
                  {formatDate(latestBooking.slot_date)} • {formatTime(latestBooking.slot_start_time)} –{' '}
                  {formatTime(latestBooking.slot_end_time)}
                </div>
              </div>
            ) : (
              <p className="text-sm text-muted">No bookings recorded yet.</p>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Latest Procurement &amp; Receipt</CardTitle>
            <Link to="/procurement" className="text-sm font-semibold text-forest hover:underline">
              View history
            </Link>
          </CardHeader>
          <CardBody>
            {latestProc ? (
              <div className="space-y-3 text-sm">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-forest">{latestProc.receipt_number}</span>
                  <StatusBadge status={latestProc.payment_status} />
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-ink font-semibold">
                    {latestProc.crop_name} — {latestProc.quantity} {latestProc.unit}
                  </span>
                  <span className="text-base font-bold text-ink">{formatCurrency(latestProc.total_amount)}</span>
                </div>
                <div className="flex items-center justify-between text-muted">
                  <span>Paid: {formatCurrency(latestProc.paid_amount)}</span>
                  <Link to={`/receipts/${latestProc.id}`} className="inline-flex items-center gap-1 font-semibold text-forest hover:underline">
                    <Receipt className="h-4 w-4" />
                    Printable Receipt
                  </Link>
                </div>
              </div>
            ) : (
              <p className="text-sm text-muted">No procurement records yet.</p>
            )}
          </CardBody>
        </Card>
      </div>
    </div>
  );
};

export default FarmerDashboard;
