import { useCallback, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { Building2, Plus, UserCog } from 'lucide-react';

import Button from '../../components/common/Button';
import Card from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import Modal from '../../components/common/Modal';
import PageHeader from '../../components/common/PageHeader';
import Pagination from '../../components/common/Pagination';
import { SkeletonTableRows } from '../../components/common/Skeleton';
import StatusBadge from '../../components/common/StatusBadge';
import Table from '../../components/common/Table';
import { useToast } from '../../context/ToastContext';
import { usePageTitle } from '../../hooks/usePageTitle';
import { adminService } from '../../services/adminService';
import { getErrorMessage } from '../../services/api';
import { centreService } from '../../services/centreService';

const StaffAccounts = () => {
  usePageTitle('Staff Accounts');
  const toast = useToast();

  const [centres, setCentres] = useState([]);
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ count: 0, results: [] });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const [createOpen, setCreateOpen] = useState(false);
  const [selectedCentres, setSelectedCentres] = useState([]);
  const [assignTarget, setAssignTarget] = useState(null);
  const [assignCentres, setAssignCentres] = useState([]);
  const [isAssigning, setIsAssigning] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm({
    defaultValues: { full_name: '', email: '', phone: '', password: '' },
  });

  useEffect(() => {
    centreService.listActive().then(setCentres).catch(() => {});
  }, []);

  const loadStaff = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const res = await adminService.listUsers({ role: 'STAFF', page: targetPage, pageSize: 15 });
      setData(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [page]);

  useEffect(() => {
    loadStaff(page);
  }, [loadStaff, page]);

  const toggleCentreSelection = (list, setList, id) => {
    setList(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };

  const handleCreateStaff = async (values) => {
    try {
      await adminService.createStaff({
        ...values,
        role: 'STAFF',
        centre_ids: selectedCentres,
      });
      toast.success('Staff account created and centres assigned.');
      setCreateOpen(false);
      setSelectedCentres([]);
      reset();
      loadStaff(1);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleSaveAssign = async () => {
    if (!assignTarget) return;
    setIsAssigning(true);
    try {
      await adminService.assignStaffCentres(assignTarget.id, assignCentres);
      toast.success(`Updated assigned centres for ${assignTarget.full_name}.`);
      setAssignTarget(null);
      loadStaff(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setIsAssigning(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Staff Accounts" subtitle="Create procurement staff accounts and assign them to centres">
        <Button onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" />
          Create Staff Account
        </Button>
      </PageHeader>

      {error && <ErrorState message={error} onRetry={() => loadStaff(page)} />}

      <Card>
        {isLoading ? (
          <Table columns={[{ label: 'Staff' }, { label: 'Assigned Centres' }, { label: 'Status' }, { label: 'Actions' }]}>
            <SkeletonTableRows rows={4} cols={4} />
          </Table>
        ) : data.results.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={UserCog} title="No staff accounts" message="Create your first procurement staff account." />
          </div>
        ) : (
          <>
            <Table
              columns={[
                { label: 'Staff Member' },
                { label: 'Assigned Centres' },
                { label: 'Status' },
                { label: 'Actions' },
              ]}
            >
              {data.results.map((s) => (
                <tr key={s.id} className="hover:bg-cream/40">
                  <td className="px-4 py-3.5 text-sm">
                    <div className="font-semibold text-ink">{s.full_name}</div>
                    <div className="text-muted">
                      {s.email} • {s.phone}
                    </div>
                  </td>
                  <td className="px-4 py-3.5 text-sm">
                    {s.assigned_centres?.length ? (
                      <div className="flex flex-wrap gap-1.5">
                        {s.assigned_centres.map((c) => (
                          <span key={c.id} className="rounded-lg bg-cream px-2.5 py-1 text-xs font-semibold text-forest">
                            {c.name} ({c.code})
                          </span>
                        ))}
                      </div>
                    ) : (
                      <span className="text-xs font-medium text-amber-800">Unassigned</span>
                    )}
                  </td>
                  <td className="px-4 py-3.5">
                    <StatusBadge status={s.is_active ? 'active' : 'inactive'} />
                  </td>
                  <td className="px-4 py-3.5">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setAssignTarget(s);
                        setAssignCentres((s.assigned_centres || []).map((c) => c.id));
                      }}
                    >
                      <Building2 className="h-3.5 w-3.5" />
                      Assign Centres
                    </Button>
                  </td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={15} count={data.count} onPageChange={setPage} />
          </>
        )}
      </Card>

      <Modal isOpen={createOpen} onClose={() => setCreateOpen(false)} title="Create Staff Account">
        <form onSubmit={handleSubmit(handleCreateStaff)} className="space-y-4" noValidate>
          <Input
            label="Full Name"
            error={errors.full_name?.message}
            {...register('full_name', { required: 'Full name is required.' })}
          />
          <Input
            type="email"
            label="Email"
            error={errors.email?.message}
            {...register('email', { required: 'Email is required.' })}
          />
          <Input
            label="Phone"
            error={errors.phone?.message}
            {...register('phone', {
              required: 'Phone is required.',
              pattern: { value: /^\d{10,15}$/, message: '10–15 digits required.' },
            })}
          />
          <Input
            type="password"
            label="Password"
            error={errors.password?.message}
            {...register('password', {
              required: 'Password is required.',
              minLength: { value: 6, message: 'At least 6 characters.' },
            })}
          />
          <div>
            <div className="mb-2 text-sm font-semibold text-ink">Assign Centres</div>
            <div className="space-y-2 rounded-xl border border-border bg-cream/40 p-3">
              {centres.map((c) => (
                <label key={c.id} className="flex items-center gap-2.5 text-sm cursor-pointer">
                  <input
                    type="checkbox"
                    checked={selectedCentres.includes(c.id)}
                    onChange={() => toggleCentreSelection(selectedCentres, setSelectedCentres, c.id)}
                    className="h-4 w-4 accent-forest"
                  />
                  <span>
                    {c.name} ({c.code})
                  </span>
                </label>
              ))}
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={isSubmitting}>
              Create Staff
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={Boolean(assignTarget)}
        onClose={() => setAssignTarget(null)}
        title={`Assign Centres — ${assignTarget?.full_name || ''}`}
        footer={
          <>
            <Button variant="secondary" onClick={() => setAssignTarget(null)}>
              Cancel
            </Button>
            <Button onClick={handleSaveAssign} isLoading={isAssigning}>
              Save Assignment
            </Button>
          </>
        }
      >
        <div className="space-y-2 rounded-xl border border-border bg-cream/40 p-3">
          {centres.map((c) => (
            <label key={c.id} className="flex items-center gap-2.5 text-sm cursor-pointer">
              <input
                type="checkbox"
                checked={assignCentres.includes(c.id)}
                onChange={() => toggleCentreSelection(assignCentres, setAssignCentres, c.id)}
                className="h-4 w-4 accent-forest"
              />
              <span>
                {c.name} ({c.code})
              </span>
            </label>
          ))}
        </div>
      </Modal>
    </div>
  );
};

export default StaffAccounts;
