import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, ClipboardList, Receipt, Search, XCircle } from 'lucide-react';

import Button from '../../components/common/Button';
import Card from '../../components/common/Card';
import ConfirmDialog from '../../components/common/ConfirmDialog';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import PageHeader from '../../components/common/PageHeader';
import Pagination from '../../components/common/Pagination';
import { SkeletonTableRows } from '../../components/common/Skeleton';
import StatusBadge from '../../components/common/StatusBadge';
import Table from '../../components/common/Table';
import Tabs from '../../components/common/Tabs';
import TokenPill from '../../components/queue/TokenPill';
import { useToast } from '../../context/ToastContext';
import { useDebounce } from '../../hooks/useDebounce';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { bookingService } from '../../services/bookingService';
import { formatDate, formatTime } from '../../utils/formatters';

const STATUS_TABS = [
  { value: '', label: 'All' },
  { value: 'confirmed,waiting,called,serving', label: 'Active' },
  { value: 'completed', label: 'Completed' },
  { value: 'cancelled,no_show', label: 'Cancelled / No-Show' },
];

const MyBookings = () => {
  usePageTitle('My Bookings');
  const toast = useToast();

  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [page, setPage] = useState(1);

  const [result, setResult] = useState({ count: 0, results: [] });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const [cancelTarget, setCancelTarget] = useState(null);
  const [isCancelling, setIsCancelling] = useState(false);

  const loadBookings = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const data = await bookingService.listMine({
        status: statusFilter || undefined,
        q: debouncedSearch || undefined,
        page: targetPage,
        pageSize: 10,
      });
      setResult(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [statusFilter, debouncedSearch, page]);

  useEffect(() => {
    loadBookings(page);
  }, [loadBookings, page]);

  const handleCheckIn = async (booking) => {
    try {
      await bookingService.checkIn(booking.id);
      toast.success(`Checked in with token ${booking.token_number}.`);
      loadBookings(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleConfirmCancel = async () => {
    if (!cancelTarget) return;
    setIsCancelling(true);
    try {
      await bookingService.cancel(cancelTarget.id, 'Cancelled by farmer');
      toast.success(`Booking ${cancelTarget.token_number} cancelled.`);
      setCancelTarget(null);
      loadBookings(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setIsCancelling(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="My Bookings" subtitle="View your tokens, check in for your slot, or download receipts">
        <Link to="/book-slot">
          <Button variant="primary" size="sm">Book New Slot</Button>
        </Link>
      </PageHeader>

      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <Tabs
          activeTab={statusFilter}
          onChange={(val) => {
            setStatusFilter(val);
            setPage(1);
          }}
          tabs={STATUS_TABS}
        />
        <div className="relative w-full md:w-72">
          <Search className="pointer-events-none absolute top-3.5 left-3.5 h-4 w-4 text-muted" />
          <Input
            placeholder="Search token or centre..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="pl-10"
          />
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={() => loadBookings(page)} />}

      <Card>
        {isLoading ? (
          <Table columns={[{ label: 'Token' }, { label: 'Centre' }, { label: 'Slot' }, { label: 'Status' }, { label: 'Actions' }]}>
            <SkeletonTableRows rows={5} cols={5} />
          </Table>
        ) : result.results.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={ClipboardList}
              title="No bookings found"
              message="Try clearing filters or book a new slot to get started."
            />
          </div>
        ) : (
          <>
            <Table
              columns={[
                { label: 'Token' },
                { label: 'Centre' },
                { label: 'Date & Window' },
                { label: 'Status' },
                { label: 'Actions' },
              ]}
            >
              {result.results.map((b) => (
                <tr key={b.id} className="hover:bg-cream/40">
                  <td className="px-4 py-3.5">
                    <TokenPill token={b.token_number} />
                  </td>
                  <td className="px-4 py-3.5 font-medium text-ink">{b.centre_name}</td>
                  <td className="px-4 py-3.5 text-sm text-muted">
                    <div className="font-medium text-ink">{formatDate(b.slot_date)}</div>
                    <div>{formatTime(b.slot_start_time)} – {formatTime(b.slot_end_time)}</div>
                  </td>
                  <td className="px-4 py-3.5">
                    <StatusBadge status={b.status} />
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="flex flex-wrap items-center gap-2">
                      {b.status === 'confirmed' && (
                        <Button size="sm" variant="lime" onClick={() => handleCheckIn(b)}>
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Check In
                        </Button>
                      )}
                      {(b.status === 'confirmed' || b.status === 'waiting') && (
                        <Button size="sm" variant="secondary" onClick={() => setCancelTarget(b)}>
                          <XCircle className="h-3.5 w-3.5 text-red-700" />
                          Cancel
                        </Button>
                      )}
                      {b.procurement_id && (
                        <Link to={`/receipts/${b.procurement_id}`}>
                          <Button size="sm" variant="ghost">
                            <Receipt className="h-3.5 w-3.5" />
                            Receipt
                          </Button>
                        </Link>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={10} count={result.count} onPageChange={setPage} />
          </>
        )}
      </Card>

      <ConfirmDialog
        isOpen={Boolean(cancelTarget)}
        title="Cancel Booking"
        message={`Are you sure you want to cancel booking ${cancelTarget?.token_number}? Cancellations are only permitted up to 2 hours before slot start.`}
        confirmLabel="Cancel Booking"
        isConfirming={isCancelling}
        onConfirm={handleConfirmCancel}
        onCancel={() => setCancelTarget(null)}
      />
    </div>
  );
};

export default MyBookings;
