import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Megaphone, Play, Radio, UserX, Wheat } from 'lucide-react';

import Button from '../../components/common/Button';
import Card, { CardBody, CardHeader, CardTitle } from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import Loader from '../../components/common/Loader';
import Modal from '../../components/common/Modal';
import PageHeader from '../../components/common/PageHeader';
import Select from '../../components/common/Select';
import StatusBadge from '../../components/common/StatusBadge';
import ProcurementForm from '../../components/procurement/ProcurementForm';
import ConnectionStatus from '../../components/queue/ConnectionStatus';
import TokenPill from '../../components/queue/TokenPill';
import { useToast } from '../../context/ToastContext';
import { useAuth } from '../../hooks/useAuth';
import { usePageTitle } from '../../hooks/usePageTitle';
import { useQueueSocket } from '../../hooks/useQueueSocket';
import { getErrorMessage } from '../../services/api';
import { centreService } from '../../services/centreService';
import { procurementService } from '../../services/procurementService';
import { queueService } from '../../services/queueService';
import { slotService } from '../../services/slotService';
import { ROLES } from '../../utils/constants';
import { formatTime } from '../../utils/formatters';

const todayISO = () => new Date().toISOString().slice(0, 10);

const QueueControl = () => {
  usePageTitle('Queue Control');
  const toast = useToast();
  const { user, role } = useAuth();

  const [centres, setCentres] = useState([]);
  const [centreId, setCentreId] = useState('');
  const [date, setDate] = useState(todayISO());
  const [slots, setSlots] = useState([]);
  const [slotId, setSlotId] = useState('');

  const [restQueue, setRestQueue] = useState(null);
  const [isLoadingSlots, setIsLoadingSlots] = useState(false);
  const [error, setError] = useState('');
  const [actionBusy, setActionBusy] = useState(false);

  const [procurementTarget, setProcurementTarget] = useState(null);
  const [isSavingProc, setIsSavingProc] = useState(false);

  useEffect(() => {
    if (role === ROLES.STAFF && user?.assigned_centres?.length) {
      setCentres(user.assigned_centres);
      setCentreId(String(user.assigned_centres[0].id));
    } else {
      centreService
        .listActive()
        .then((list) => {
          setCentres(list);
          if (list.length) setCentreId(String(list[0].id));
        })
        .catch((err) => toast.error(getErrorMessage(err)));
    }
  }, [role, user, toast]);

  useEffect(() => {
    if (!centreId || !date) return;
    let cancelled = false;
    Promise.resolve()
      .then(() => {
        if (!cancelled) setIsLoadingSlots(true);
        return slotService.list({ centreId, dateFrom: date, dateTo: date, status: 'ACTIVE', pageSize: 50 });
      })
      .then((res) => {
        if (cancelled) return;
        setSlots(res.results || []);
        setSlotId((prev) => (res.results?.some((s) => String(s.id) === String(prev)) ? prev : res.results?.[0] ? String(res.results[0].id) : ''));
      })
      .catch((err) => {
        if (!cancelled) setError(getErrorMessage(err));
      })
      .finally(() => {
        if (!cancelled) setIsLoadingSlots(false);
      });
    return () => {
      cancelled = true;
    };
  }, [centreId, date]);

  const fetchQueue = useCallback(async () => {
    if (!slotId) {
      setRestQueue(null);
      return;
    }
    try {
      const data = await queueService.getStatus(slotId);
      setRestQueue(data);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }, [slotId]);

  useEffect(() => {
    fetchQueue();
  }, [fetchQueue]);

  const { queueData: wsQueue, connectionStatus } = useQueueSocket(slotId || null, {
    onReconnect: fetchQueue,
  });

  const queue = wsQueue || restQueue;

  const handleCallNext = async () => {
    if (!slotId) return;
    setActionBusy(true);
    try {
      const res = await queueService.callNext(Number(slotId));
      toast.success(`Called token ${res.token_number} (${res.farmer_name}).`);
      fetchQueue();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setActionBusy(false);
    }
  };

  const handleOpenCheckIn = async () => {
    if (!slotId) return;
    setActionBusy(true);
    try {
      const res = await queueService.openCheckIn(Number(slotId));
      toast.success(`Checked in ${res.checked_in_count} confirmed booking(s).`);
      fetchQueue();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setActionBusy(false);
    }
  };

  const handleMarkServing = async (bookingId) => {
    setActionBusy(true);
    try {
      await queueService.markServing(bookingId);
      toast.success('Farmer marked as serving.');
      fetchQueue();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setActionBusy(false);
    }
  };

  const handleMarkNoShow = async (bookingId) => {
    setActionBusy(true);
    try {
      await queueService.markNoShow(bookingId);
      toast.success('Booking marked as no-show.');
      fetchQueue();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setActionBusy(false);
    }
  };

  const handleRecordProcurement = async (payload) => {
    setIsSavingProc(true);
    try {
      const created = await procurementService.create(payload);
      toast.success(`Procurement saved (${created.receipt_number}). Booking completed.`);
      setProcurementTarget(null);
      fetchQueue();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setIsSavingProc(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Live Queue Control" subtitle="Call next farmer, start counter service, mark no-shows, and record procurement">
        {slotId && <ConnectionStatus status={connectionStatus} />}
      </PageHeader>

      <Card>
        <CardBody className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Select
            label="Centre"
            value={centreId}
            onChange={(e) => setCentreId(e.target.value)}
            options={centres.map((c) => ({ value: String(c.id), label: `${c.name} (${c.code})` }))}
          />
          <Input type="date" label="Date" value={date} onChange={(e) => setDate(e.target.value)} />
          <Select
            label="Time Slot"
            value={slotId}
            onChange={(e) => setSlotId(e.target.value)}
            placeholder={isLoadingSlots ? 'Loading slots...' : slots.length ? 'Choose a slot...' : 'No active slots'}
            options={slots.map((s) => ({
              value: String(s.id),
              label: `${formatTime(s.start_time)} – ${formatTime(s.end_time)} (${s.booked_count}/${s.max_farmers})`,
            }))}
          />
        </CardBody>
      </Card>

      {error && <ErrorState message={error} onRetry={fetchQueue} />}

      {!slotId ? (
        <EmptyState icon={Radio} title="Select a slot" message="Choose a centre, date, and active slot to control its queue." />
      ) : !queue ? (
        <Loader message="Loading slot queue..." fullPage={false} />
      ) : (
        <div className="space-y-6">
          <Card dark>
            <CardBody className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
              <div className="flex flex-wrap items-center gap-6">
                <div>
                  <div className="text-xs text-white/70">Now Serving Token</div>
                  <div className="mt-1">
                    <TokenPill token={queue.current_token || 'None'} highlight size="lg" />
                  </div>
                </div>
                <div>
                  <div className="text-xs text-white/70">Waiting</div>
                  <div className="text-2xl font-bold text-lime">{queue.waiting_count}</div>
                </div>
                <div>
                  <div className="text-xs text-white/70">Confirmed (Not Checked In)</div>
                  <div className="text-2xl font-bold text-white">{queue.confirmed_count}</div>
                </div>
              </div>
              <div className="flex flex-wrap gap-2.5">
                {queue.confirmed_count > 0 && (
                  <Button variant="secondary" onClick={handleOpenCheckIn} isLoading={actionBusy}>
                    <CheckCircle2 className="h-4 w-4" />
                    Check In All Confirmed
                  </Button>
                )}
                <Button variant="lime" onClick={handleCallNext} isLoading={actionBusy}>
                  <Megaphone className="h-4 w-4" />
                  Call Next Farmer
                </Button>
              </div>
            </CardBody>
          </Card>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Active Counter ({queue.currently_serving.length})</CardTitle>
              </CardHeader>
              <CardBody className="space-y-3">
                {queue.currently_serving.length ? (
                  queue.currently_serving.map((b) => (
                    <div key={b.booking_id} className="space-y-3 rounded-2xl border border-border bg-cream/60 p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          <TokenPill token={b.token_number} highlight />
                          <div>
                            <div className="font-bold text-ink">{b.farmer_name}</div>
                            <div className="text-xs text-muted">{b.farmer_phone}</div>
                          </div>
                        </div>
                        <StatusBadge status={b.status} />
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {b.status === 'called' && (
                          <>
                            <Button size="sm" variant="primary" onClick={() => handleMarkServing(b.booking_id)} disabled={actionBusy}>
                              <Play className="h-3.5 w-3.5" />
                              Mark Serving
                            </Button>
                            <Button size="sm" variant="danger" onClick={() => handleMarkNoShow(b.booking_id)} disabled={actionBusy}>
                              <UserX className="h-3.5 w-3.5" />
                              No-Show
                            </Button>
                          </>
                        )}
                        {b.status === 'serving' && (
                          <Button size="sm" variant="lime" onClick={() => setProcurementTarget(b)}>
                            <Wheat className="h-3.5 w-3.5" />
                            Record Procurement &amp; Complete
                          </Button>
                        )}
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="text-sm text-muted">No farmer currently called or serving. Click &ldquo;Call Next Farmer&rdquo; to begin.</p>
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Waiting Queue ({queue.waiting.length})</CardTitle>
              </CardHeader>
              <CardBody className="space-y-2.5">
                {queue.waiting.length ? (
                  queue.waiting.map((b) => (
                    <div key={b.booking_id} className="flex items-center justify-between rounded-xl border border-border px-4 py-3">
                      <div className="flex items-center gap-3">
                        <TokenPill token={b.token_number} />
                        <div>
                          <div className="font-semibold text-ink">{b.farmer_name}</div>
                          <div className="text-xs text-muted">{b.farmer_phone}</div>
                        </div>
                      </div>
                      <StatusBadge status={b.status} />
                    </div>
                  ))
                ) : (
                  <p className="text-sm text-muted">No farmers waiting right now.</p>
                )}
              </CardBody>
            </Card>
          </div>

          {queue.history?.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Slot Queue History ({queue.history.length})</CardTitle>
              </CardHeader>
              <CardBody className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                {queue.history.map((b) => (
                  <div key={b.booking_id} className="flex items-center justify-between rounded-xl border border-border bg-cream/40 px-3.5 py-2.5 text-sm">
                    <div className="flex items-center gap-2.5">
                      <TokenPill token={b.token_number} />
                      <span className="font-medium text-ink">{b.farmer_name}</span>
                    </div>
                    <StatusBadge status={b.status} />
                  </div>
                ))}
              </CardBody>
            </Card>
          )}
        </div>
      )}

      <Modal
        isOpen={Boolean(procurementTarget)}
        onClose={() => setProcurementTarget(null)}
        title="Record Crop Procurement"
      >
        {procurementTarget && (
          <ProcurementForm
            booking={procurementTarget}
            onSubmit={handleRecordProcurement}
            onCancel={() => setProcurementTarget(null)}
            isSubmitting={isSavingProc}
          />
        )}
      </Modal>
    </div>
  );
};

export default QueueControl;
