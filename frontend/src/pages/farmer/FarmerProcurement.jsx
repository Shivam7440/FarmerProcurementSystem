import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Receipt, Search, Wheat } from 'lucide-react';

import Button from '../../components/common/Button';
import Card from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import PageHeader from '../../components/common/PageHeader';
import Pagination from '../../components/common/Pagination';
import { SkeletonTableRows } from '../../components/common/Skeleton';
import StatusBadge from '../../components/common/StatusBadge';
import Table from '../../components/common/Table';
import { useDebounce } from '../../hooks/useDebounce';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { procurementService } from '../../services/procurementService';
import { formatCurrency, formatDate } from '../../utils/formatters';

const FarmerProcurement = () => {
  usePageTitle('My Procurements');
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [page, setPage] = useState(1);

  const [result, setResult] = useState({ count: 0, results: [] });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const loadProcurements = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const data = await procurementService.list({
        q: debouncedSearch || undefined,
        page: targetPage,
        pageSize: 10,
      });
      setResult(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, page]);

  useEffect(() => {
    loadProcurements(page);
  }, [loadProcurements, page]);

  return (
    <div className="space-y-6">
      <PageHeader title="My Procurement History" subtitle="Verified crop deliveries, weights, rates, and printable receipts">
        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute top-3.5 left-3.5 h-4 w-4 text-muted" />
          <Input
            placeholder="Search receipt or crop..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="pl-10"
          />
        </div>
      </PageHeader>

      {error && <ErrorState message={error} onRetry={() => loadProcurements(page)} />}

      <Card>
        {isLoading ? (
          <Table columns={[{ label: 'Receipt' }, { label: 'Date' }, { label: 'Crop' }, { label: 'Total' }, { label: 'Payment' }, { label: '' }]}>
            <SkeletonTableRows rows={5} cols={6} />
          </Table>
        ) : result.results.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={Wheat}
              title="No procurement records yet"
              message="Once your grain is weighed and recorded at the mandi, your records and receipts will appear here."
            />
          </div>
        ) : (
          <>
            <Table
              columns={[
                { label: 'Receipt' },
                { label: 'Date & Centre' },
                { label: 'Crop & Qty' },
                { label: 'Rate / Total' },
                { label: 'Paid / Status' },
                { label: 'Receipt' },
              ]}
            >
              {result.results.map((item) => (
                <tr key={item.id} className="hover:bg-cream/40">
                  <td className="px-4 py-3.5 font-mono text-xs font-bold text-forest">{item.receipt_number}</td>
                  <td className="px-4 py-3.5 text-sm">
                    <div className="font-medium text-ink">{formatDate(item.procurement_date)}</div>
                    <div className="text-muted">{item.centre_name}</div>
                  </td>
                  <td className="px-4 py-3.5 text-sm">
                    <div className="font-semibold text-ink">{item.crop_name}</div>
                    <div className="text-muted">{item.quantity} {item.unit}</div>
                  </td>
                  <td className="px-4 py-3.5 text-sm">
                    <div className="font-bold text-ink">{formatCurrency(item.total_amount)}</div>
                    <div className="text-muted">@ {formatCurrency(item.price_per_unit)}/{item.unit}</div>
                  </td>
                  <td className="px-4 py-3.5 text-sm">
                    <div className="mb-1 font-medium text-ink">{formatCurrency(item.paid_amount)}</div>
                    <StatusBadge status={item.payment_status} />
                  </td>
                  <td className="px-4 py-3.5">
                    <Link to={`/receipts/${item.id}`}>
                      <Button size="sm" variant="secondary">
                        <Receipt className="h-3.5 w-3.5" />
                        View
                      </Button>
                    </Link>
                  </td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={10} count={result.count} onPageChange={setPage} />
          </>
        )}
      </Card>
    </div>
  );
};

export default FarmerProcurement;
