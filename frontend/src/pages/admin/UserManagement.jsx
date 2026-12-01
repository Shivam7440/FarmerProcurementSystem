import { useCallback, useEffect, useState } from 'react';
import { Eye, Search, Users } from 'lucide-react';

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
import { useToast } from '../../context/ToastContext';
import { useAuth } from '../../hooks/useAuth';
import { useDebounce } from '../../hooks/useDebounce';
import { usePageTitle } from '../../hooks/usePageTitle';
import { adminService } from '../../services/adminService';
import { getErrorMessage } from '../../services/api';
import { formatDateTime } from '../../utils/formatters';

const UserManagement = () => {
  usePageTitle('User Management');
  const toast = useToast();
  const { user: currentUser } = useAuth();

  const [roleFilter, setRoleFilter] = useState('');
  const [activeFilter, setActiveFilter] = useState('');
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [page, setPage] = useState(1);

  const [data, setData] = useState({ count: 0, results: [] });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const [confirmTarget, setConfirmTarget] = useState(null);
  const [isUpdating, setIsUpdating] = useState(false);
  const [detailUser, setDetailUser] = useState(null);

  const loadUsers = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const res = await adminService.listUsers({
        role: roleFilter || undefined,
        isActive: activeFilter || undefined,
        q: debouncedSearch || undefined,
        page: targetPage,
        pageSize: 15,
      });
      setData(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [roleFilter, activeFilter, debouncedSearch, page]);

  useEffect(() => {
    loadUsers(page);
  }, [loadUsers, page]);

  const handleConfirmToggle = async () => {
    if (!confirmTarget) return;
    setIsUpdating(true);
    try {
      const nextState = !confirmTarget.is_active;
      await adminService.setUserStatus(confirmTarget.id, nextState);
      toast.success(`${confirmTarget.full_name} ${nextState ? 'activated' : 'deactivated'}.`);
      setConfirmTarget(null);
      loadUsers(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setIsUpdating(false);
    }
  };

  const handleOpenDetail = async (userId) => {
    try {
      const detail = await adminService.getUserDetail(userId);
      setDetailUser(detail);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="User Management" subtitle="Search, inspect, and activate or deactivate farmer, staff, and admin accounts" />

      <Card>
        <CardBody className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="relative">
            <Search className="pointer-events-none absolute top-10 left-3.5 h-4 w-4 text-muted" />
            <Input
              label="Search"
              placeholder="Name, email, or phone..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="pl-10"
            />
          </div>
          <Select
            label="Role"
            placeholder="All roles"
            value={roleFilter}
            onChange={(e) => {
              setRoleFilter(e.target.value);
              setPage(1);
            }}
            options={[
              { value: 'FARMER', label: 'Farmer' },
              { value: 'STAFF', label: 'Staff' },
              { value: 'ADMIN', label: 'Admin' },
            ]}
          />
          <Select
            label="Account Status"
            placeholder="All"
            value={activeFilter}
            onChange={(e) => {
              setActiveFilter(e.target.value);
              setPage(1);
            }}
            options={[
              { value: 'true', label: 'Active' },
              { value: 'false', label: 'Deactivated' },
            ]}
          />
        </CardBody>
      </Card>

      {error && <ErrorState message={error} onRetry={() => loadUsers(page)} />}

      <Card>
        {isLoading ? (
          <Table columns={[{ label: 'User' }, { label: 'Role' }, { label: 'Status' }, { label: 'Joined' }, { label: 'Actions' }]}>
            <SkeletonTableRows rows={6} cols={5} />
          </Table>
        ) : data.results.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={Users} title="No users found" message="Adjust filters to find accounts." />
          </div>
        ) : (
          <>
            <Table
              columns={[
                { label: 'User' },
                { label: 'Role & Centre' },
                { label: 'Status' },
                { label: 'Created' },
                { label: 'Details' },
              ]}
            >
              {data.results.map((u) => {
                const isSelf = u.id === currentUser?.id;
                return (
                  <tr key={u.id} className="hover:bg-cream/40">
                    <td className="px-4 py-3.5 text-sm">
                      <div className="font-semibold text-ink">{u.full_name}</div>
                      <div className="text-muted">
                        {u.email} • {u.phone}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-sm">
                      <div className="font-bold text-forest">{u.role}</div>
                      {u.assigned_centres?.length > 0 && (
                        <div className="text-xs text-muted">
                          {u.assigned_centres.map((c) => c.code).join(', ')}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2.5">
                        <StatusBadge status={u.is_active ? 'active' : 'inactive'} />
                        <ToggleSwitch
                          checked={u.is_active}
                          disabled={isSelf}
                          onChange={() => setConfirmTarget(u)}
                          label={`Toggle ${u.full_name}`}
                        />
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-sm text-muted">{formatDateTime(u.created_at)}</td>
                    <td className="px-4 py-3.5">
                      <Button size="sm" variant="secondary" onClick={() => handleOpenDetail(u.id)}>
                        <Eye className="h-3.5 w-3.5" />
                        Inspect
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </Table>
            <Pagination page={page} pageSize={15} count={data.count} onPageChange={setPage} />
          </>
        )}
      </Card>

      <ConfirmDialog
        isOpen={Boolean(confirmTarget)}
        title={confirmTarget?.is_active ? 'Deactivate User' : 'Activate User'}
        message={`Are you sure you want to ${confirmTarget?.is_active ? 'deactivate' : 'activate'} ${confirmTarget?.full_name}? Deactivated users are immediately blocked from signing in or refreshing tokens.`}
        confirmLabel={confirmTarget?.is_active ? 'Deactivate' : 'Activate'}
        variant={confirmTarget?.is_active ? 'danger' : 'primary'}
        isConfirming={isUpdating}
        onConfirm={handleConfirmToggle}
        onCancel={() => setConfirmTarget(null)}
      />

      <Modal isOpen={Boolean(detailUser)} onClose={() => setDetailUser(null)} title={detailUser?.full_name || 'User Details'}>
        {detailUser && (
          <div className="space-y-3 text-sm">
            <div className="grid grid-cols-2 gap-3 rounded-2xl border border-border bg-cream/60 p-4">
              <div>
                <div className="text-xs text-muted">Email</div>
                <div className="font-semibold">{detailUser.email}</div>
              </div>
              <div>
                <div className="text-xs text-muted">Phone</div>
                <div className="font-semibold">{detailUser.phone}</div>
              </div>
              <div>
                <div className="text-xs text-muted">Role</div>
                <div className="font-bold text-forest">{detailUser.role}</div>
              </div>
              <div>
                <div className="text-xs text-muted">Status</div>
                <StatusBadge status={detailUser.is_active ? 'active' : 'inactive'} />
              </div>
            </div>
            {detailUser.farmer_profile && (
              <div className="rounded-2xl border border-border p-4">
                <div className="font-bold text-ink">Farmer Location</div>
                <div className="mt-1 text-muted">
                  {detailUser.farmer_profile.village}, {detailUser.farmer_profile.district}, {detailUser.farmer_profile.state}
                </div>
              </div>
            )}
            {detailUser.assigned_centres?.length > 0 && (
              <div className="rounded-2xl border border-border p-4">
                <div className="font-bold text-ink">Assigned Centres</div>
                <div className="mt-1 text-muted">
                  {detailUser.assigned_centres.map((c) => `${c.name} (${c.code})`).join(', ')}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};

export default UserManagement;
