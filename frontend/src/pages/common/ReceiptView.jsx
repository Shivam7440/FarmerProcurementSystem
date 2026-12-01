import { useCallback } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Printer, Sprout } from 'lucide-react';

import Button from '../../components/common/Button';
import ErrorState from '../../components/common/ErrorState';
import Loader from '../../components/common/Loader';
import StatusBadge from '../../components/common/StatusBadge';
import { useFetch } from '../../hooks/useFetch';
import { usePageTitle } from '../../hooks/usePageTitle';
import { procurementService } from '../../services/procurementService';
import { formatCurrency, formatDate, formatDateTime, humanizeStatus } from '../../utils/formatters';

const ReceiptView = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  usePageTitle('Procurement Receipt');

  const fetchReceipt = useCallback(() => procurementService.getReceipt(id), [id]);
  const { data: receipt, isLoading, error, refetch } = useFetch(fetchReceipt);

  if (isLoading) return <Loader message="Loading receipt..." />;
  if (error) return <ErrorState message={error} onRetry={refetch} />;
  if (!receipt) return null;

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="no-print flex flex-wrap items-center justify-between gap-3">
        <Button variant="secondary" size="sm" onClick={() => navigate(-1)}>
          <ArrowLeft className="h-4 w-4" />
          Back
        </Button>
        <Button variant="primary" size="sm" onClick={() => window.print()}>
          <Printer className="h-4 w-4" />
          Print Receipt
        </Button>
      </div>

      <div className="print-area rounded-3xl border border-border bg-surface p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border pb-6">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-forest text-lime">
              <Sprout className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-ink">{receipt.app_name}</h1>
              <p className="text-sm text-muted">
                {receipt.centre_name} ({receipt.centre_code}) • {receipt.centre_address}
              </p>
            </div>
          </div>
          <div className="text-left sm:text-right">
            <div className="text-xs font-bold uppercase tracking-wider text-muted">Receipt Number</div>
            <div className="font-mono text-lg font-bold text-forest">{receipt.receipt_number}</div>
            <div className="text-xs text-muted">{formatDateTime(receipt.created_at)}</div>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 border-b border-border py-5 text-sm sm:grid-cols-2">
          <div>
            <div className="text-xs font-bold uppercase text-muted">Farmer Details</div>
            <div className="mt-1 font-bold text-ink">{receipt.farmer_name}</div>
            <div className="text-muted">Phone: {receipt.farmer_phone}</div>
            <div className="text-muted">
              {receipt.farmer_village}, {receipt.farmer_district}
            </div>
          </div>
          <div>
            <div className="text-xs font-bold uppercase text-muted">Delivery Reference</div>
            <div className="mt-1 font-semibold text-ink">
              Token: {receipt.token_number || 'Walk-In Delivery'}
            </div>
            <div className="text-muted">Procurement Date: {formatDate(receipt.procurement_date)}</div>
            <div className="text-muted">Recorded By: {receipt.recorded_by_name}</div>
          </div>
        </div>

        <div className="py-5">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border text-xs uppercase text-muted">
                <th className="py-2">Crop</th>
                <th className="py-2">Quantity</th>
                <th className="py-2">Rate</th>
                <th className="py-2 text-right">Total</th>
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-border font-medium text-ink">
                <td className="py-3 font-bold">{receipt.crop_name}</td>
                <td className="py-3">
                  {receipt.quantity} {receipt.unit}
                </td>
                <td className="py-3">{formatCurrency(receipt.price_per_unit)}</td>
                <td className="py-3 text-right font-bold">{formatCurrency(receipt.total_amount)}</td>
              </tr>
            </tbody>
          </table>

          {receipt.quality_notes && (
            <div className="mt-3 text-xs text-muted">Quality Notes: {receipt.quality_notes}</div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-cream/70 p-4 text-sm">
          <div className="flex items-center gap-3">
            <span className="font-semibold text-ink">Payment Status:</span>
            <StatusBadge status={receipt.payment_status} />
          </div>
          <div className="text-right">
            <div>
              Paid: <strong>{formatCurrency(receipt.paid_amount)}</strong> / {formatCurrency(receipt.total_amount)}
            </div>
            <div className="text-xs text-muted">
              Outstanding: {formatCurrency(receipt.outstanding_amount)}
            </div>
          </div>
        </div>

        {receipt.payments?.length > 0 && (
          <div className="mt-5">
            <div className="mb-2 text-xs font-bold uppercase text-muted">Payment Installments</div>
            <div className="space-y-2 text-xs">
              {receipt.payments.map((p) => (
                <div key={p.id} className="flex items-center justify-between rounded-xl border border-border px-3 py-2">
                  <span>
                    {formatDateTime(p.payment_date)} • {humanizeStatus(p.payment_method)} ({p.transaction_id || 'No Txn ID'})
                  </span>
                  <span className="font-bold text-ink">{formatCurrency(p.amount)}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default ReceiptView;
