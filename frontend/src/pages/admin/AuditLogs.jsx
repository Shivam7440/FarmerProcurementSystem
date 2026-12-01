import { useCallback, useEffect, useState } from 'react';
import { Search, ShieldCheck } from 'lucide-react';

import Card, { CardBody } from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import PageHeader from '../../components/common/PageHeader';
import Pagination from '../../components/common/Pagination';
import Select from '../../components/common/Select';
import { SkeletonTableRows } from '../../components/common/Skeleton';
import Table from '../../components/common/Table';
import { useDebounce } from '../../hooks/useDebounce';
import { usePageTitle } from '../../hooks/usePageTitle';
import { adminService } from '../../services/adminService';
import { getErrorMessage } from '../../services/api';
import { formatDateTime } from '../../utils/formatters';

const RESOURCE_TYPES = ['user', 'centre', 'slot', 'booking', 'procurement', 'payment', 'crop_price', 'farmer_profile'];

const AuditLogs = () => {
  usePageTitle('Audit Logs');

  const [resourceType, setResourceType] = useState('');
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [page, setPage] = useState(1);

  const [data, setData] = useState({ count: 0, results: [] });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const loadLogs = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const res = await adminService.listAuditLogs({
        resourceType: resourceType || undefined,
        q: debouncedSearch || undefined,
        page: targetPage,
        pageSize: 20,
      });
      setData(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [resourceType, debouncedSearch, page]);

  useEffect(() => {
    loadLogs(page);
  }, [loadLogs, page]);

  return (
    <div className="space-y-6">
      <PageHeader title="System Audit Logs" subtitle="Immutable trail of account, centre, slot, queue, procurement, and payment actions" />

      <Card>
        <CardBody className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="relative">
            <Search className="pointer-events-none absolute top-10 left-3.5 h-4 w-4 text-muted" />
            <Input
              label="Search Actor Email or Resource ID"
              placeholder="staff.ludhiana@procurement.in..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="pl-10"
            />
          </div>
          <Select
            label="Resource Type"
            placeholder="All resources"
            value={resourceType}
            onChange={(e) => {
              setResourceType(e.target.value);
              setPage(1);
            }}
            options={RESOURCE_TYPES.map((r) => ({ value: r, label: r }))}
          />
        </CardBody>
      </Card>

      {error && <ErrorState message={error} onRetry={() => loadLogs(page)} />}

      <Card>
        {isLoading ? (
          <Table columns={[{ label: 'Timestamp' }, { label: 'Actor' }, { label: 'Action' }, { label: 'Resource' }, { label: 'Details' }]}>
            <SkeletonTableRows rows={6} cols={5} />
          </Table>
        ) : data.results.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={ShieldCheck} title="No audit logs" message="No audit entries match the current filters." />
          </div>
        ) : (
          <>
            <Table columns={[{ label: 'Timestamp' }, { label: 'Actor' }, { label: 'Action' }, { label: 'Resource' }, { label: 'Details' }]}>
              {data.results.map((log) => (
                <tr key={log.id} className="hover:bg-cream/40">
                  <td className="px-4 py-3 text-xs text-muted whitespace-nowrap">{formatDateTime(log.created_at)}</td>
                  <td className="px-4 py-3 text-sm">
                    <div className="font-semibold text-ink">{log.actor_name}</div>
                    <div className="text-xs text-muted">{log.actor_email || 'system'}</div>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs font-bold text-forest">{log.action}</td>
                  <td className="px-4 py-3 text-sm text-ink">
                    {log.resource_type} #{log.resource_id}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-muted max-w-xs truncate">
                    {JSON.stringify(log.details)}
                  </td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={20} count={data.count} onPageChange={setPage} />
          </>
        )}
      </Card>
    </div>
  );
};

export default AuditLogs;
