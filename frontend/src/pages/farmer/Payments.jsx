import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { IndianRupee, Info, Receipt } from 'lucide-react';

import Card from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import PageHeader from '../../components/common/PageHeader';
import Pagination from '../../components/common/Pagination';
import { SkeletonTableRows } from '../../components/common/Skeleton';
import StatusBadge from '../../components/common/StatusBadge';
import Table from '../../components/common/Table';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { paymentService } from '../../services/paymentService';
import { formatCurrency, formatDateTime, humanizeStatus } from '../../utils/formatters';

const Payments = () => {
  usePageTitle('My Payments');
  const [page, setPage] = useState(1);
  const [result, setResult] = useState({ count: 0, results: [] });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const loadPayments = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const data = await paymentService.listMine({ page: targetPage, pageSize: 10 });
      setResult(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [page]);

  useEffect(() => {
    loadPayments(page);
  }, [loadPayments, page]);

  return (
    <div className="space-y-6">
      <PageHeader title="My Payment History" subtitle="Installments and settlement status for your crop deliveries" />

      <div className="flex items-start gap-3 rounded-2xl border border-border bg-surface px-4 py-3 text-sm text-ink">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-forest" />
        <span>
          <strong>Record-keeping notice:</strong> Payments are settled offline via bank transfer, UPI, cash, or cheque at the procurement centre and recorded here for transparency.
        </span>
      </div>

      {error && <ErrorState message={error} onRetry={() => loadPayments(page)} />}

      <Card>
        {isLoading ? (
          <Table columns={[{ label: 'Receipt' }, { label: 'Crop' }, { label: 'Amount' }, { label: 'Method' }, { label: 'Status' }, { label: 'Date' }]}>
            <SkeletonTableRows rows={5} cols={6} />
          </Table>
        ) : result.results.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={IndianRupee}
              title="No payment entries yet"
              message="Payment installments recorded by mandi staff will appear here."
            />
          </div>
        ) : (
          <>
            <Table
              columns={[
                { label: 'Receipt' },
                { label: 'Centre & Crop' },
                { label: 'Installment' },
                { label: 'Method & Txn ID' },
                { label: 'Overall Status' },
                { label: 'Date' },
              ]}
            >
              {result.results.map((entry) => (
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
                    <div className="font-semibold text-ink">{entry.crop_name}</div>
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
            <Pagination page={page} pageSize={10} count={result.count} onPageChange={setPage} />
          </>
        )}
      </Card>
    </div>
  );
};

export default Payments;
