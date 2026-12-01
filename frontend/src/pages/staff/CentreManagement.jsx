import { useCallback, useEffect, useState } from 'react';
import { Building2, Edit2, Plus, Search, Trash2 } from 'lucide-react';

import CentreForm from '../../components/centres/CentreForm';
import Button from '../../components/common/Button';
import Card from '../../components/common/Card';
import ConfirmDialog from '../../components/common/ConfirmDialog';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import Modal from '../../components/common/Modal';
import PageHeader from '../../components/common/PageHeader';
import Pagination from '../../components/common/Pagination';
import { SkeletonTableRows } from '../../components/common/Skeleton';
import StatusBadge from '../../components/common/StatusBadge';
import Table from '../../components/common/Table';
import ToggleSwitch from '../../components/common/ToggleSwitch';
import { useToast } from '../../context/ToastContext';
import { useAuth } from '../../hooks/useAuth';
import { useDebounce } from '../../hooks/useDebounce';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { centreService } from '../../services/centreService';
import { ROLES } from '../../utils/constants';
import { formatTime } from '../../utils/formatters';

const CentreManagement = () => {
  usePageTitle('Procurement Centres');
  const toast = useToast();
  const { user, role } = useAuth();
  const isAdmin = role === ROLES.ADMIN;
  const assignedIds = new Set((user?.assigned_centres || []).map((c) => c.id));

  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ count: 0, results: [] });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [isSaving, setIsSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const loadCentres = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const res = await centreService.list({ q: debouncedSearch || undefined, page: targetPage, pageSize: 15 });
      setData(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, page]);

  useEffect(() => {
    loadCentres(page);
  }, [loadCentres, page]);

  const handleSave = async (payload) => {
    setIsSaving(true);
    try {
      if (editing) {
        await centreService.update(editing.id, payload);
        toast.success('Centre updated.');
      } else {
        await centreService.create(payload);
        toast.success('Centre created.');
      }
      setModalOpen(false);
      setEditing(null);
      loadCentres(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setIsSaving(false);
    }
  };

  const handleToggle = async (centre, isActive) => {
    try {
      await centreService.setStatus(centre.id, isActive);
      toast.success(`${centre.name} ${isActive ? 'activated' : 'deactivated'}.`);
      loadCentres(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      await centreService.remove(deleteTarget.id);
      toast.success('Centre deleted.');
      setDeleteTarget(null);
      loadCentres(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Procurement Centres"
        subtitle={isAdmin ? 'Manage all regional procurement centres' : 'View centres and edit your assigned centre details'}
      >
        <div className="relative w-full sm:w-64">
          <Search className="pointer-events-none absolute top-3.5 left-3.5 h-4 w-4 text-muted" />
          <Input
            placeholder="Search centre or code..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="pl-10"
          />
        </div>
        {isAdmin && (
          <Button
            onClick={() => {
              setEditing(null);
              setModalOpen(true);
            }}
          >
            <Plus className="h-4 w-4" />
            Add Centre
          </Button>
        )}
      </PageHeader>

      {error && <ErrorState message={error} onRetry={() => loadCentres(page)} />}

      <Card>
        {isLoading ? (
          <Table columns={[{ label: 'Code' }, { label: 'Name' }, { label: 'Hours' }, { label: 'Status' }, { label: 'Actions' }]}>
            <SkeletonTableRows rows={4} cols={5} />
          </Table>
        ) : data.results.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={Building2} title="No centres found" message="No procurement centres match your search." />
          </div>
        ) : (
          <>
            <Table
              columns={[
                { label: 'Code' },
                { label: 'Name & Location' },
                { label: 'Hours & Contact' },
                { label: 'Status' },
                { label: 'Actions' },
              ]}
            >
              {data.results.map((c) => {
                const canEdit = isAdmin || assignedIds.has(c.id);
                return (
                  <tr key={c.id} className="hover:bg-cream/40">
                    <td className="px-4 py-3.5 font-mono text-sm font-bold text-forest">{c.code}</td>
                    <td className="px-4 py-3.5 text-sm">
                      <div className="font-semibold text-ink">{c.name}</div>
                      <div className="text-muted">{c.location}</div>
                    </td>
                    <td className="px-4 py-3.5 text-sm text-muted">
                      <div>
                        {formatTime(c.opening_time)} – {formatTime(c.closing_time)}
                      </div>
                      <div>{c.contact_number}</div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2.5">
                        <StatusBadge status={c.is_active ? 'active' : 'inactive'} />
                        {canEdit && (
                          <ToggleSwitch
                            checked={c.is_active}
                            onChange={(val) => handleToggle(c, val)}
                            label={`Toggle ${c.name}`}
                          />
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2">
                        {canEdit && (
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => {
                              setEditing(c);
                              setModalOpen(true);
                            }}
                          >
                            <Edit2 className="h-3.5 w-3.5" />
                            Edit
                          </Button>
                        )}
                        {isAdmin && (
                          <Button size="sm" variant="ghost" onClick={() => setDeleteTarget(c)}>
                            <Trash2 className="h-3.5 w-3.5 text-red-700" />
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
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
        title={editing ? 'Edit Procurement Centre' : 'Create Procurement Centre'}
      >
        <CentreForm
          initialData={editing}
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
        title="Delete Centre"
        message={`Delete ${deleteTarget?.name}? Centres with existing slots or bookings cannot be deleted.`}
        confirmLabel="Delete"
        isConfirming={isDeleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
};

export default CentreManagement;
