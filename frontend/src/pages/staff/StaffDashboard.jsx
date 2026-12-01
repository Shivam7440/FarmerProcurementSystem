import { useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Building2,
  CalendarClock,
  ClipboardList,
  Clock,
  IndianRupee,
  Radio,
  RefreshCw,
  Wheat,
} from 'lucide-react';

import Button from '../../components/common/Button';
import Card, { CardBody, CardHeader, CardTitle } from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import PageHeader from '../../components/common/PageHeader';
import { SkeletonStatRow } from '../../components/common/Skeleton';
import StatCard from '../../components/common/StatCard';
import Table from '../../components/common/Table';
import TokenPill from '../../components/queue/TokenPill';
import { useFetch } from '../../hooks/useFetch';
import { usePageTitle } from '../../hooks/usePageTitle';
import { staffDashboardService } from '../../services/staffDashboardService';
import { formatCurrency, formatTime } from '../../utils/formatters';

const StaffDashboard = () => {
  usePageTitle('Staff Operations');
  const fetchDashboard = useCallback(() => staffDashboardService.getDashboard(), []);
  const { data, isLoading, error, refetch } = useFetch(fetchDashboard);

  if (isLoading && !data) {
    return <SkeletonStatRow count={4} />;
  }

  if (error && !data) {
    return <ErrorState message={error} onRetry={refetch} />;
  }

  const { booking_stats: bs, active_slots: activeSlots, procurement_stats: ps, payment_stats: pays, active_centre_count: centreCount } =
    data || {};

  return (
    <div className="space-y-6">
      <PageHeader title="Staff Operations Dashboard" subtitle="Today's live queues, arrivals, procurement, and pending payouts">
        <Button variant="secondary" size="sm" onClick={refetch} disabled={isLoading}>
          <RefreshCw className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
        <Link to="/staff/queue">
          <Button variant="lime" size="sm">
            <Radio className="h-4 w-4" />
            Open Queue Control
          </Button>
        </Link>
      </PageHeader>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          icon={ClipboardList}
          label="Today's Bookings"
          value={bs?.total ?? 0}
          subtext={`${bs?.waiting ?? 0} waiting • ${bs?.completed ?? 0} completed`}
          highlight
        />
        <StatCard
          icon={Wheat}
          label="Procurement Today"
          value={`${ps?.total_quantity ?? '0.00'} Qtl`}
          subtext={`${ps?.total_records ?? 0} deliveries (${formatCurrency(ps?.total_value ?? 0)})`}
        />
        <StatCard
          icon={IndianRupee}
          label="Pending Payments"
          value={formatCurrency(pays?.pending_amount ?? 0)}
          subtext={`${pays?.pending_count ?? 0} unpaid/partial records`}
        />
        <StatCard
          icon={Building2}
          label="Active Centres / Slots"
          value={`${centreCount ?? 0} / ${activeSlots?.length ?? 0}`}
          subtext="Operational today"
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <CalendarClock className="h-5 w-5 text-forest" />
            Today&apos;s Active Queues
          </CardTitle>
          <Link to="/staff/queue" className="text-sm font-semibold text-forest hover:underline">
            Manage Queues
          </Link>
        </CardHeader>
        {activeSlots?.length ? (
          <Table
            columns={[
              { label: 'Centre' },
              { label: 'Time Window' },
              { label: 'Now Serving' },
              { label: 'Waiting' },
              { label: 'In Service' },
              { label: 'Capacity' },
            ]}
          >
            {activeSlots.map((slot) => (
              <tr key={slot.slot_id} className="hover:bg-cream/40">
                <td className="px-4 py-3.5 font-semibold text-ink">
                  {slot.centre_name} <span className="text-xs text-muted">({slot.centre_code})</span>
                </td>
                <td className="px-4 py-3.5 text-sm text-muted">
                  {formatTime(slot.start_time)} – {formatTime(slot.end_time)}
                </td>
                <td className="px-4 py-3.5">
                  <TokenPill token={slot.current_token} highlight={Boolean(slot.current_token)} />
                </td>
                <td className="px-4 py-3.5 font-bold text-amber-800">{slot.waiting_count}</td>
                <td className="px-4 py-3.5 font-bold text-forest">{slot.in_service_count}</td>
                <td className="px-4 py-3.5 text-sm font-medium text-ink">
                  {slot.booked_count} / {slot.max_farmers}
                </td>
              </tr>
            ))}
          </Table>
        ) : (
          <CardBody>
            <EmptyState
              icon={Clock}
              title="No active slots today"
              message="Create slots in Slot Management to start accepting farmer bookings."
            />
          </CardBody>
        )}
      </Card>
    </div>
  );
};

export default StaffDashboard;
