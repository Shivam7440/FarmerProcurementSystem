import { useCallback, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Clock, Radio, Users } from 'lucide-react';

import Button from '../../components/common/Button';
import Card, { CardBody, CardHeader, CardTitle } from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Loader from '../../components/common/Loader';
import PageHeader from '../../components/common/PageHeader';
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
import { queueService } from '../../services/queueService';
import { formatDate, formatDuration, formatTime } from '../../utils/formatters';

const STEPS = ['confirmed', 'waiting', 'called', 'serving', 'completed'];

const LiveQueue = () => {
  usePageTitle('Live Queue Tracker');
  const toast = useToast();

  const fetchDash = useCallback(() => farmerService.getDashboard(), []);
  const { data: dash, isLoading, error, refetch } = useFetch(fetchDash);

  const activeBooking = dash?.active_booking;
  const slotId = activeBooking?.slot_id || null;

  const fetchSnapshot = useCallback(async () => {
    if (!slotId) return null;
    return queueService.getStatus(slotId);
  }, [slotId]);

  const { data: restQueue, refetch: refetchQueue } = useFetch(fetchSnapshot, {
    immediate: Boolean(slotId),
  });

  useEffect(() => {
    if (slotId) refetchQueue();
  }, [slotId, refetchQueue]);

  const { queueData: wsQueue, connectionStatus } = useQueueSocket(slotId, {
    onReconnect: () => {
      refetch();
      refetchQueue();
    },
    onCalled: (payload) => {
      if (payload?.booking_id === activeBooking?.id) {
        toast.success(`Token ${payload.token_number} called! Proceed to the counter.`);
        refetch();
      }
    },
  });

  useEffect(() => {
    if (wsQueue) refetch();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wsQueue?.current_token, wsQueue?.waiting_count]);

  const handleCheckIn = async () => {
    if (!activeBooking) return;
    try {
      await bookingService.checkIn(activeBooking.id);
      toast.success('Checked in! You are now in the waiting queue.');
      refetch();
      refetchQueue();
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  if (isLoading && !dash) return <Loader message="Loading live queue..." />;
  if (error && !dash) return <ErrorState message={error} onRetry={refetch} />;

  if (!activeBooking) {
    return (
      <div className="space-y-6">
        <PageHeader title="Live Queue Tracker" subtitle="Track your live turn and waiting estimate" />
        <EmptyState
          icon={Radio}
          title="No active queue session"
          message="Book an upcoming slot first to monitor live queue progression here."
          action={
            <Link to="/book-slot">
              <Button>Book a Slot</Button>
            </Link>
          }
        />
      </div>
    );
  }

  const queue = wsQueue || restQueue;
  const currentStepIdx = Math.max(0, STEPS.indexOf(activeBooking.status));
  const myWaitingRow = queue?.waiting?.find((w) => w.booking_id === activeBooking.id);
  const peopleAhead = myWaitingRow ? myWaitingRow.people_ahead : dash?.queue?.people_ahead ?? 0;
  const etaMinutes = myWaitingRow ? myWaitingRow.estimated_wait_minutes : dash?.queue?.estimated_wait_minutes ?? 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Live Queue Tracker"
        subtitle={`${activeBooking.centre_name} • ${formatDate(activeBooking.slot_date)} (${formatTime(activeBooking.slot_start_time)} – ${formatTime(activeBooking.slot_end_time)})`}
      >
        <ConnectionStatus status={connectionStatus} />
        {activeBooking.status === 'confirmed' && (
          <Button variant="lime" onClick={handleCheckIn}>
            <CheckCircle2 className="h-4 w-4" />
            Check In Now
          </Button>
        )}
      </PageHeader>

      <Card dark>
        <CardBody className="space-y-6 p-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
            <div>
              <div className="text-xs text-white/70">Your Token</div>
              <div className="mt-1">
                <TokenPill token={activeBooking.token_number} highlight size="lg" />
              </div>
            </div>
            <div>
              <div className="text-xs text-white/70">Now Serving</div>
              <div className="mt-1 font-mono text-2xl font-bold text-white">
                {queue?.current_token || '—'}
              </div>
            </div>
            <div>
              <div className="text-xs text-white/70">People Ahead</div>
              <div className="mt-1 flex items-center gap-2 text-2xl font-bold text-white">
                <Users className="h-5 w-5 text-lime" />
                {peopleAhead}
              </div>
            </div>
            <div>
              <div className="text-xs text-white/70">Estimated Wait</div>
              <div className="mt-1 flex items-center gap-2 text-2xl font-bold text-lime">
                <Clock className="h-5 w-5" />
                {formatDuration(etaMinutes)}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-5 gap-2 pt-2">
            {STEPS.map((step, idx) => {
              const reached = idx <= currentStepIdx;
              return (
                <div key={step} className="space-y-1.5">
                  <div className={`h-2 rounded-full ${reached ? 'bg-lime' : 'bg-white/20'}`} />
                  <div className={`text-center text-xs font-semibold capitalize ${reached ? 'text-lime' : 'text-white/60'}`}>
                    {step}
                  </div>
                </div>
              );
            })}
          </div>
        </CardBody>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Currently At Counter</CardTitle>
          </CardHeader>
          <CardBody className="space-y-3">
            {queue?.currently_serving?.length ? (
              queue.currently_serving.map((item) => (
                <div key={item.booking_id} className="flex items-center justify-between rounded-xl border border-border bg-cream/60 px-4 py-3">
                  <div className="flex items-center gap-3">
                    <TokenPill token={item.token_number} />
                    <span className="font-semibold text-ink">
                      {item.booking_id === activeBooking.id ? 'You' : item.farmer_name}
                    </span>
                  </div>
                  <StatusBadge status={item.status} />
                </div>
              ))
            ) : (
              <p className="text-sm text-muted">No farmer is currently at the counter.</p>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Waiting Queue ({queue?.waiting_count ?? 0})</CardTitle>
          </CardHeader>
          <CardBody className="space-y-2.5">
            {queue?.waiting?.length ? (
              queue.waiting.map((item) => (
                <div
                  key={item.booking_id}
                  className={`flex items-center justify-between rounded-xl border px-4 py-3 ${
                    item.booking_id === activeBooking.id ? 'border-forest bg-lime/20' : 'border-border bg-surface'
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <TokenPill token={item.token_number} highlight={item.booking_id === activeBooking.id} />
                    <span className="font-semibold text-ink">
                      {item.booking_id === activeBooking.id ? 'You' : item.farmer_name}
                    </span>
                  </div>
                  <span className="text-xs font-semibold text-muted">
                    ~{formatDuration(item.estimated_wait_minutes)}
                  </span>
                </div>
              ))
            ) : (
              <p className="text-sm text-muted">Waiting queue is empty.</p>
            )}
          </CardBody>
        </Card>
      </div>
    </div>
  );
};

export default LiveQueue;
