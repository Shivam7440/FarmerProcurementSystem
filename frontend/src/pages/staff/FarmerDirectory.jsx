import { useCallback, useEffect, useState } from 'react';
import { Eye, Search, Users } from 'lucide-react';

import Button from '../../components/common/Button';
import Card, { CardBody } from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import Loader from '../../components/common/Loader';
import Modal from '../../components/common/Modal';
import PageHeader from '../../components/common/PageHeader';
import Pagination from '../../components/common/Pagination';
import Select from '../../components/common/Select';
import { SkeletonTableRows } from '../../components/common/Skeleton';
import StatusBadge from '../../components/common/StatusBadge';
import Table from '../../components/common/Table';
import Tabs from '../../components/common/Tabs';
import TokenPill from '../../components/queue/TokenPill';
import { useDebounce } from '../../hooks/useDebounce';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { staffDashboardService } from '../../services/staffDashboardService';
import { formatCurrency, formatDate } from '../../utils/formatters';

const PUNJAB_DISTRICTS = ['Ludhiana', 'Jalandhar', 'Amritsar', 'Patiala'];

const FarmerDirectory = () => {
  usePageTitle('Farmer Directory');

  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [district, setDistrict] = useState('');
  const [village, setVillage] = useState('');
  const debouncedVillage = useDebounce(village, 300);
  const [page, setPage] = useState(1);

  const [data, setData] = useState({ count: 0, results: [] });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const [detail, setDetail] = useState(null);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);
  const [detailTab, setDetailTab] = useState('bookings');

  const loadFarmers = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const res = await staffDashboardService.listFarmers({
        q: debouncedSearch || undefined,
        district: district || undefined,
        village: debouncedVillage || undefined,
        page: targetPage,
        pageSize: 15,
      });
      setData(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, district, debouncedVillage, page]);

  useEffect(() => {
    loadFarmers(page);
  }, [loadFarmers, page]);

  const openDetail = async (farmer) => {
    setIsLoadingDetail(true);
    setDetailTab('bookings');
    setDetail({ farmer });
    try {
      const full = await staffDashboardService.getFarmerDetail(farmer.id);
      setDetail(full);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoadingDetail(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Farmer Directory" subtitle="Search farmers by name or phone and filter by Punjab district or village" />

      <Card>
        <CardBody className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="relative">
            <Search className="pointer-events-none absolute top-10 left-3.5 h-4 w-4 text-muted" />
            <Input
              label="Search Name or Phone"
              placeholder="Gurpreet or 98765..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="pl-10"
            />
          </div>
          <Select
            label="District"
            placeholder="All districts"
            value={district}
            onChange={(e) => {
              setDistrict(e.target.value);
              setPage(1);
            }}
            options={PUNJAB_DISTRICTS.map((d) => ({ value: d, label: d }))}
          />
          <Input
            label="Village"
            placeholder="e.g. Sahnewal"
            value={village}
            onChange={(e) => {
              setVillage(e.target.value);
              setPage(1);
            }}
          />
        </CardBody>
      </Card>

      {error && <ErrorState message={error} onRetry={() => loadFarmers(page)} />}

      <Card>
        {isLoading ? (
          <Table columns={[{ label: 'Name' }, { label: 'Phone' }, { label: 'Location' }, { label: 'Bookings' }, { label: 'History' }]}>
            <SkeletonTableRows rows={6} cols={5} />
          </Table>
        ) : data.results.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={Users} title="No farmers found" message="Try clearing search filters." />
          </div>
        ) : (
          <>
            <Table
              columns={[
                { label: 'Farmer' },
                { label: 'Contact' },
                { label: 'Village & District' },
                { label: 'Bookings' },
                { label: 'Details' },
              ]}
            >
              {data.results.map((f) => (
                <tr key={f.id} className="hover:bg-cream/40">
                  <td className="px-4 py-3.5 font-semibold text-ink">{f.full_name}</td>
                  <td className="px-4 py-3.5 text-sm text-muted">
                    <div>{f.phone}</div>
                    <div className="text-xs">{f.email}</div>
                  </td>
                  <td className="px-4 py-3.5 text-sm text-ink">
                    {f.village}, {f.district}
                  </td>
                  <td className="px-4 py-3.5 text-sm">
                    <span className="font-bold text-ink">{f.completed_count}</span> completed / {f.booking_count} total
                  </td>
                  <td className="px-4 py-3.5">
                    <Button size="sm" variant="secondary" onClick={() => openDetail(f)}>
                      <Eye className="h-3.5 w-3.5" />
                      History
                    </Button>
                  </td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={15} count={data.count} onPageChange={setPage} />
          </>
        )}
      </Card>

      <Modal
        isOpen={Boolean(detail)}
        onClose={() => setDetail(null)}
        title={detail?.farmer?.full_name || 'Farmer History'}
        maxWidth="max-w-2xl"
      >
        {isLoadingDetail ? (
          <Loader message="Loading farmer history..." fullPage={false} />
        ) : detail ? (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 rounded-2xl border border-border bg-cream/60 p-4 text-sm">
              <div>
                <div className="text-xs text-muted">Phone</div>
                <div className="font-semibold">{detail.farmer.phone}</div>
              </div>
              <div>
                <div className="text-xs text-muted">Location</div>
                <div className="font-semibold">
                  {detail.farmer.village}, {detail.farmer.district}
                </div>
              </div>
            </div>

            <Tabs
              activeTab={detailTab}
              onChange={setDetailTab}
              tabs={[
                { value: 'bookings', label: `Bookings (${detail.bookings?.length || 0})` },
                { value: 'procurements', label: `Procurements (${detail.procurements?.length || 0})` },
                { value: 'payments', label: `Payments (${detail.payments?.length || 0})` },
              ]}
            />

            {detailTab === 'bookings' && (
              <div className="space-y-2">
                {detail.bookings?.length ? (
                  detail.bookings.map((b) => (
                    <div key={b.id} className="flex items-center justify-between rounded-xl border border-border p-3 text-sm">
                      <div className="flex items-center gap-3">
                        <TokenPill token={b.token_number} />
                        <div>
                          <div className="font-semibold text-ink">{b.centre_name}</div>
                          <div className="text-xs text-muted">{formatDate(b.slot_date)}</div>
                        </div>
                      </div>
                      <StatusBadge status={b.status} />
                    </div>
                  ))
                ) : (
                  <p className="text-sm text-muted">No bookings found.</p>
                )}
              </div>
            )}

            {detailTab === 'procurements' && (
              <div className="space-y-2">
                {detail.procurements?.length ? (
                  detail.procurements.map((p) => (
                    <div key={p.id} className="flex items-center justify-between rounded-xl border border-border p-3 text-sm">
                      <div>
                        <div className="font-mono text-xs font-bold text-forest">{p.receipt_number}</div>
                        <div className="font-semibold text-ink">
                          {p.crop_name} — {p.quantity} {p.unit}
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="font-bold text-ink">{formatCurrency(p.total_amount)}</div>
                        <StatusBadge status={p.payment_status} />
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="text-sm text-muted">No procurements found.</p>
                )}
              </div>
            )}

            {detailTab === 'payments' && (
              <div className="space-y-2">
                {detail.payments?.length ? (
                  detail.payments.map((pay) => (
                    <div key={pay.id} className="flex items-center justify-between rounded-xl border border-border p-3 text-sm">
                      <div>
                        <div className="font-mono text-xs font-bold text-forest">{pay.receipt_number}</div>
                        <div className="text-xs text-muted">{pay.transaction_id || pay.payment_method}</div>
                      </div>
                      <div className="text-right font-bold text-ink">{formatCurrency(pay.amount)}</div>
                    </div>
                  ))
                ) : (
                  <p className="text-sm text-muted">No payments found.</p>
                )}
              </div>
            )}
          </div>
        ) : null}
      </Modal>
    </div>
  );
};

export default FarmerDirectory;
