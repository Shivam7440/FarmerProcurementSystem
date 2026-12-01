import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download, IndianRupee, Plus, Receipt, Search, Wheat } from 'lucide-react';

import Button from '../../components/common/Button';
import Card, { CardBody } from '../../components/common/Card';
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
import PaymentForm from '../../components/payments/PaymentForm';
import ProcurementForm from '../../components/procurement/ProcurementForm';
import { useToast } from '../../context/ToastContext';
import { useAuth } from '../../hooks/useAuth';
import { useDebounce } from '../../hooks/useDebounce';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { centreService } from '../../services/centreService';
import { paymentService } from '../../services/paymentService';
import { procurementService } from '../../services/procurementService';
import { staffDashboardService } from '../../services/staffDashboardService';
import { CROP_OPTIONS, ROLES } from '../../utils/constants';
import { formatCurrency, formatDate } from '../../utils/formatters';

const ProcurementManagement = () => {
  usePageTitle('Procurement Records');
  const toast = useToast();
  const { user, role } = useAuth();

  const [centres, setCentres] = useState([]);
  const [farmers, setFarmers] = useState([]);

  const [centreFilter, setCentreFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [cropFilter, setCropFilter] = useState('');
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [page, setPage] = useState(1);

  const [data, setData] = useState({ count: 0, results: [] });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const [walkInOpen, setWalkInOpen] = useState(false);
  const [isSavingWalkIn, setIsSavingWalkIn] = useState(false);

  const [payTarget, setPayTarget] = useState(null);
  const [isSavingPay, setIsSavingPay] = useState(false);

  useEffect(() => {
    if (role === ROLES.STAFF && user?.assigned_centres?.length) {
      setCentres(user.assigned_centres);
    } else {
      centreService.listActive().then(setCentres).catch(() => {});
    }
    staffDashboardService
      .listFarmers({ pageSize: 100 })
      .then((res) => setFarmers(res.results || []))
      .catch(() => {});
  }, [role, user]);

  const loadProcurements = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const res = await procurementService.list({
        centreId: centreFilter || undefined,
        paymentStatus: statusFilter || undefined,
        cropName: cropFilter || undefined,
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
  }, [centreFilter, statusFilter, cropFilter, debouncedSearch, page]);

  useEffect(() => {
    loadProcurements(page);
  }, [loadProcurements, page]);

  const handleWalkInSubmit = async (payload) => {
    setIsSavingWalkIn(true);
    try {
      const created = await procurementService.create(payload);
      toast.success(`Walk-in procurement recorded (${created.receipt_number}).`);
      setWalkInOpen(false);
      loadProcurements(1);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setIsSavingWalkIn(false);
    }
  };

  const handlePaymentSubmit = async (payload) => {
    setIsSavingPay(true);
    try {
      await paymentService.create(payload);
      toast.success('Payment installment recorded.');
      setPayTarget(null);
      loadProcurements(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setIsSavingPay(false);
    }
  };

  const handleExport = async () => {
    try {
      await procurementService.exportCSV({
        centreId: centreFilter || undefined,
        paymentStatus: statusFilter || undefined,
        cropName: cropFilter || undefined,
        q: debouncedSearch || undefined,
      });
      toast.success('CSV export started.');
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Procurement Records" subtitle="Track weighed crop deliveries, record walk-ins, and settle payments">
        <Button variant="secondary" size="sm" onClick={handleExport}>
          <Download className="h-4 w-4" />
          Export CSV
        </Button>
        <Button size="sm" onClick={() => setWalkInOpen(true)}>
          <Plus className="h-4 w-4" />
          Walk-In Procurement
        </Button>
      </PageHeader>

      <Card>
        <CardBody className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative">
            <Search className="pointer-events-none absolute top-10 left-3.5 h-4 w-4 text-muted" />
            <Input
              label="Search"
              placeholder="Receipt or farmer..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="pl-10"
            />
          </div>
          <Select
            label="Centre"
            placeholder="All centres"
            value={centreFilter}
            onChange={(e) => {
              setCentreFilter(e.target.value);
              setPage(1);
            }}
            options={centres.map((c) => ({ value: String(c.id), label: c.name }))}
          />
          <Select
            label="Crop"
            placeholder="All crops"
            value={cropFilter}
            onChange={(e) => {
              setCropFilter(e.target.value);
              setPage(1);
            }}
            options={CROP_OPTIONS.map((c) => ({ value: c, label: c }))}
          />
          <Select
            label="Payment Status"
            placeholder="All statuses"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            options={[
              { value: 'pending', label: 'Pending' },
              { value: 'partial', label: 'Partial' },
              { value: 'paid', label: 'Paid' },
            ]}
          />
        </CardBody>
      </Card>

      {error && <ErrorState message={error} onRetry={() => loadProcurements(page)} />}

      <Card>
        {isLoading ? (
          <Table columns={[{ label: 'Receipt' }, { label: 'Farmer' }, { label: 'Crop' }, { label: 'Total / Paid' }, { label: 'Status' }, { label: 'Actions' }]}>
            <SkeletonTableRows rows={6} cols={6} />
          </Table>
        ) : data.results.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={Wheat} title="No procurements found" message="No records match the current filters." />
          </div>
        ) : (
          <>
            <Table
              columns={[
                { label: 'Receipt & Date' },
                { label: 'Farmer & Centre' },
                { label: 'Crop & Qty' },
                { label: 'Total / Paid' },
                { label: 'Status' },
                { label: 'Actions' },
              ]}
            >
              {data.results.map((item) => (
                <tr key={item.id} className="hover:bg-cream/40">
                  <td className="px-4 py-3.5 text-sm">
                    <div className="font-mono text-xs font-bold text-forest">{item.receipt_number}</div>
                    <div className="text-muted">
                      {formatDate(item.procurement_date)}
                      {item.is_walk_in && ' • Walk-In'}
                    </div>
                  </td>
                  <td className="px-4 py-3.5 text-sm">
                    <div className="font-semibold text-ink">{item.farmer_name}</div>
                    <div className="text-muted">{item.centre_name}</div>
                  </td>
                  <td className="px-4 py-3.5 text-sm">
                    <div className="font-semibold text-ink">{item.crop_name}</div>
                    <div className="text-muted">
                      {item.quantity} {item.unit} @ {formatCurrency(item.price_per_unit)}
                    </div>
                  </td>
                  <td className="px-4 py-3.5 text-sm">
                    <div className="font-bold text-ink">{formatCurrency(item.total_amount)}</div>
                    <div className="text-xs text-muted">Paid: {formatCurrency(item.paid_amount)}</div>
                  </td>
                  <td className="px-4 py-3.5">
                    <StatusBadge status={item.payment_status} />
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="flex flex-wrap items-center gap-2">
                      {item.payment_status !== 'paid' && (
                        <Button size="sm" variant="lime" onClick={() => setPayTarget(item)}>
                          <IndianRupee className="h-3.5 w-3.5" />
                          Pay
                        </Button>
                      )}
                      <Link to={`/receipts/${item.id}`}>
                        <Button size="sm" variant="secondary">
                          <Receipt className="h-3.5 w-3.5" />
                        </Button>
                      </Link>
                    </div>
                  </td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={15} count={data.count} onPageChange={setPage} />
          </>
        )}
      </Card>

      <Modal isOpen={walkInOpen} onClose={() => setWalkInOpen(false)} title="Record Walk-In Procurement">
        <ProcurementForm
          isWalkIn
          centres={centres}
          farmers={farmers}
          onSubmit={handleWalkInSubmit}
          onCancel={() => setWalkInOpen(false)}
          isSubmitting={isSavingWalkIn}
        />
      </Modal>

      <Modal isOpen={Boolean(payTarget)} onClose={() => setPayTarget(null)} title="Record Payment Installment">
        {payTarget && (
          <PaymentForm
            procurement={payTarget}
            onSubmit={handlePaymentSubmit}
            onCancel={() => setPayTarget(null)}
            isSubmitting={isSavingPay}
          />
        )}
      </Modal>
    </div>
  );
};

export default ProcurementManagement;
