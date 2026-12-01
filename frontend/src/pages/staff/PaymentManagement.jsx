import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download, IndianRupee, Info, Receipt, Search } from 'lucide-react';

import Button from '../../components/common/Button';
import Card, { CardBody } from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import PageHeader from '../../components/common/PageHeader';
import Pagination from '../../components/common/Pagination';
import Select from '../../components/common/Select';
import { SkeletonTableRows } from '../../components/common/Skeleton';
import StatusBadge from '../../components/common/StatusBadge';
import Table from '../../components/common/Table';
import { useToast } from '../../context/ToastContext';
import { useAuth } from '../../hooks/useAuth';
import { useDebounce } from '../../hooks/useDebounce';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { centreService } from '../../services/centreService';
import { paymentService } from '../../services/paymentService';
import { PAYMENT_METHODS, ROLES } from '../../utils/constants';
import { formatCurrency, formatDateTime, humanizeStatus } from '../../utils/formatters';

const PaymentManagement = () => {
  usePageTitle('Payment Management');
  const toast = useToast();
  const { user, role } = useAuth();

  const [centres, setCentres] = useState([]);
  const [centreFilter, setCentreFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [methodFilter, setMethodFilter] = useState('');
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [page, setPage] = useState(1);

  const [data, setData] = useState({ count: 0, results: [] });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (role === ROLES.STAFF && user?.assigned_centres?.length) {
      setCentres(user.assigned_centres);
    } else {
      centreService.listActive().then(setCentres).catch(() => {});
    }
  }, [role, user]);

  const loadPayments = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const res = await paymentService.list({
        centreId: centreFilter || undefined,
        status: statusFilter || undefined,
        paymentMethod: methodFilter || undefined,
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
  }, [centreFilter, statusFilter, methodFilter, debouncedSearch, page]);

  useEffect(() => {
    loadPayments(page);
  }, [loadPayments, page]);

  const handleExport = async () => {
    try {
      await paymentService.exportCSV({
        centreId: centreFilter || undefined,
        status: statusFilter || undefined,
        paymentMethod: methodFilter || undefined,
        q: debouncedSearch || undefined,
      });
      toast.success('Payments CSV export started.');
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Payment Ledger" subtitle="Recorded payment installments across procurements (record-keeping only)">
        <Button variant="secondary" size="sm" onClick={handleExport}>
          <Download className="h-4 w-4" />
          Export CSV
        </Button>
        <Link to="/staff/procurement">
          <Button size="sm">Record Installment</Button>
        </Link>
      </PageHeader>

      <div className="flex items-start gap-3 rounded-2xl border border-border bg-surface px-4 py-3 text-sm text-ink">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-forest" />
        <span>
          <strong>Note:</strong> This ledger records offline payments (UPI, Bank Transfer, Cash, Cheque). No live payment gateway transactions are executed here.
        </span>
      </div>

      <Card>
        <CardBody className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative">
            <Search className="pointer-events-none absolute top-10 left-3.5 h-4 w-4 text-muted" />
            <Input
              label="Search"
              placeholder="Receipt, farmer, or Txn ID..."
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
            label="Method"
            placeholder="All methods"
            value={methodFilter}
            onChange={(e) => {
              setMethodFilter(e.target.value);
              setPage(1);
            }}
            options={PAYMENT_METHODS}
          />
          <Select
            label="Procurement Status"
            placeholder="All statuses"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            options={[
              { value: 'partial', label: 'Partial' },
              { value: 'paid', label: 'Paid' },
            ]}
          />
        </CardBody>
      </Card>

      {error && <ErrorState message={error} onRetry={() => loadPayments(page)} />}

      <Card>
        {isLoading ? (
          <Table columns={[{ label: 'Receipt' }, { label: 'Farmer' }, { label: 'Amount' }, { label: 'Method' }, { label: 'Status' }, { label: 'Date' }]}>
            <SkeletonTableRows rows={6} cols={6} />
          </Table>
        ) : data.results.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={IndianRupee} title="No payment entries found" message="Try adjusting your filters or record a payment from Procurement." />
          </div>
        ) : (
          <>
            <Table
              columns={[
                { label: 'Receipt' },
                { label: 'Farmer & Centre' },
                { label: 'Installment' },
                { label: 'Method & Txn ID' },
                { label: 'Overall Status' },
                { label: 'Recorded At' },
              ]}
            >
              {data.results.map((entry) => (
                <tr key={entry.id} className="hover:bg-cream/40">
                  <td className="px-4 py-3.5">
                    <Link
                      to={`/receipts/${entry.procurement_id}`}
                      className="inline-flex items-center gap-1 font-mono text-xs font-bold text-forest hover:underline"
                    >
                      <Receipt className="h-3.5 w-3.5" />
                      {entry.receipt_number}
                    </Link>
                  </td>
                  <td className="px-4 py-3.5 text-sm">
                    <div className="font-semibold text-ink">{entry.farmer_name}</div>
                    <div className="text-muted">{entry.centre_name}</div>
                  </td>
                  <td className="px-4 py-3.5 text-sm">
                    <div className="font-bold text-ink">{formatCurrency(entry.amount)}</div>
                    <div className="text-xs text-muted">
                      Paid {formatCurrency(entry.procurement_paid)} / {formatCurrency(entry.procurement_total)}
                    </div>
                  </td>
                  <td className="px-4 py-3.5 text-sm">
                    <div className="font-medium text-ink">{humanizeStatus(entry.payment_method)}</div>
                    <div className="font-mono text-xs text-muted">{entry.transaction_id || '—'}</div>
                  </td>
                  <td className="px-4 py-3.5">
                    <StatusBadge status={entry.procurement_status} />
                  </td>
                  <td className="px-4 py-3.5 text-sm text-muted">{formatDateTime(entry.payment_date)}</td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={15} count={data.count} onPageChange={setPage} />
          </>
        )}
      </Card>
    </div>
  );
};

export default PaymentManagement;
