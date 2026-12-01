import { useCallback, useEffect, useState } from 'react';
import { CalendarClock, Edit2, Plus, Trash2 } from 'lucide-react';

import Button from '../../components/common/Button';
import Card, { CardBody } from '../../components/common/Card';
import ConfirmDialog from '../../components/common/ConfirmDialog';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import Modal from '../../components/common/Modal';
import PageHeader from '../../components/common/PageHeader';
import Pagination from '../../components/common/Pagination';
import Select from '../../components/common/Select';
import { SkeletonTableRows } from '../../components/common/Skeleton';
import StatusBadge from '../../components/common/StatusBadge';
import Table from '../../components/common/Table';
import ToggleSwitch from '../../components/common/ToggleSwitch';
import SlotForm from '../../components/slots/SlotForm';
import { useToast } from '../../context/ToastContext';
import { useAuth } from '../../hooks/useAuth';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { centreService } from '../../services/centreService';
import { slotService } from '../../services/slotService';
import { ROLES } from '../../utils/constants';
import { formatDate, formatTime } from '../../utils/formatters';

const SlotManagement = () => {
  usePageTitle('Slot Management');
  const toast = useToast();
  const { user, role } = useAuth();

  const [centres, setCentres] = useState([]);
  const [centreFilter, setCentreFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(1);

  const [data, setData] = useState({ count: 0, results: [] });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [isSaving, setIsSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    if (role === ROLES.STAFF && user?.assigned_centres?.length) {
      setCentres(user.assigned_centres);
    } else {
      centreService.listActive().then(setCentres).catch(() => {});
    }
  }, [role, user]);

  const loadSlots = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const res = await slotService.list({
        centreId: centreFilter || undefined,
        dateFrom: dateFrom || undefined,
        status: statusFilter || undefined,
        page: targetPage,
        pageSize: 15,
      });
      setData(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [centreFilter, dateFrom, statusFilter, page]);

  useEffect(() => {
    loadSlots(page);
  }, [loadSlots, page]);

  const handleSave = async (payload) => {
    setIsSaving(true);
    try {
      if (editing) {
        await slotService.update(editing.id, payload);
        toast.success('Slot updated.');
      } else {
        await slotService.create(payload);
        toast.success('Slot created.');
      }
      setModalOpen(false);
      setEditing(null);
      loadSlots(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setIsSaving(false);
    }
  };

  const handleToggle = async (slot, isActive) => {
    try {
      await slotService.setStatus(slot.id, isActive);
      toast.success(`Slot ${isActive ? 'activated' : 'deactivated'}.`);
      loadSlots(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      await slotService.remove(deleteTarget.id);
      toast.success('Slot deleted.');
      setDeleteTarget(null);
      loadSlots(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Slot Management" subtitle="Create non-overlapping booking windows and monitor capacity">
        <Button
          onClick={() => {
            setEditing(null);
            setModalOpen(true);
          }}
        >
          <Plus className="h-4 w-4" />
          New Slot
        </Button>
      </PageHeader>

      <Card>
        <CardBody className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <Select
            label="Centre"
            placeholder="All assigned centres"
            value={centreFilter}
            onChange={(e) => {
              setCentreFilter(e.target.value);
              setPage(1);
            }}
            options={centres.map((c) => ({ value: String(c.id), label: `${c.name} (${c.code})` }))}
          />
          <Input
            type="date"
            label="From Date"
            value={dateFrom}
            onChange={(e) => {
              setDateFrom(e.target.value);
              setPage(1);
            }}
          />
          <Select
            label="Status"
            placeholder="All statuses"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            options={[
              { value: 'ACTIVE', label: 'Active' },
              { value: 'INACTIVE', label: 'Inactive' },
              { value: 'FULL', label: 'Full' },
            ]}
          />
        </CardBody>
      </Card>

      {error && <ErrorState message={error} onRetry={() => loadSlots(page)} />}

      <Card>
        {isLoading ? (
          <Table columns={[{ label: 'Centre' }, { label: 'Date' }, { label: 'Time' }, { label: 'Booked' }, { label: 'Status' }, { label: '' }]}>
            <SkeletonTableRows rows={5} cols={6} />
          </Table>
        ) : data.results.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={CalendarClock} title="No slots found" message="Adjust filters or create a new slot." />
          </div>
        ) : (
          <>
            <Table
              columns={[
                { label: 'Centre' },
                { label: 'Date' },
                { label: 'Window' },
                { label: 'Booked / Max' },
                { label: 'Status' },
                { label: 'Actions' },
              ]}
            >
              {data.results.map((slot) => (
                <tr key={slot.id} className="hover:bg-cream/40">
                  <td className="px-4 py-3.5 font-semibold text-ink">
                    {slot.centre_name} <span className="font-mono text-xs text-forest">({slot.centre_code})</span>
                  </td>
                  <td className="px-4 py-3.5 text-sm text-ink">{formatDate(slot.date)}</td>
                  <td className="px-4 py-3.5 text-sm text-muted">
                    {formatTime(slot.start_time)} – {formatTime(slot.end_time)}
                  </td>
                  <td className="px-4 py-3.5 text-sm font-bold text-ink">
                    {slot.booked_count} / {slot.max_farmers}
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="flex items-center gap-2">
                      <StatusBadge status={slot.is_full ? 'full' : slot.is_active ? 'active' : 'inactive'} />
                      <ToggleSwitch
                        checked={slot.is_active}
                        onChange={(val) => handleToggle(slot, val)}
                        label="Toggle slot"
                      />
                    </div>
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => {
                          setEditing(slot);
                          setModalOpen(true);
                        }}
                      >
                        <Edit2 className="h-3.5 w-3.5" />
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => setDeleteTarget(slot)}>
                        <Trash2 className="h-3.5 w-3.5 text-red-700" />
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={15} count={data.count} onPageChange={setPage} />
          </>
        )}
      </Card>

      <Modal
        isOpen={modalOpen}
        onClose={() => {
          setModalOpen(false);
          setEditing(null);
        }}
        title={editing ? 'Edit Slot' : 'Create Slot'}
      >
        <SlotForm
          initialData={editing}
          centres={centres}
          onSubmit={handleSave}
          onCancel={() => {
            setModalOpen(false);
            setEditing(null);
          }}
          isSubmitting={isSaving}
        />
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        title="Delete Slot"
        message="Delete this unbooked slot? Slots with existing bookings cannot be deleted."
        confirmLabel="Delete"
        isConfirming={isDeleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
};

export default SlotManagement;
