import { useForm } from 'react-hook-form';
import { Info } from 'lucide-react';

import Button from '../common/Button';
import Input from '../common/Input';
import Select from '../common/Select';
import { PAYMENT_METHODS } from '../../utils/constants';
import { formatCurrency } from '../../utils/formatters';

const PaymentForm = ({ procurement, onSubmit, onCancel, isSubmitting }) => {
  const remaining = Number(procurement?.outstanding_amount ?? 0);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({
    defaultValues: {
      amount: remaining > 0 ? remaining.toFixed(2) : '',
      payment_method: 'upi',
      transaction_id: '',
      notes: '',
    },
  });

  return (
    <form
      onSubmit={handleSubmit((vals) =>
        onSubmit({
          procurement_id: procurement.id,
          amount: vals.amount,
          payment_method: vals.payment_method,
          transaction_id: vals.transaction_id || undefined,
          notes: vals.notes,
          idempotency_key: `pay-${procurement.id}-${Date.now()}`,
        }),
      )}
      className="space-y-4"
      noValidate
    >
      <div className="flex items-start gap-2.5 rounded-xl border border-border bg-cream/70 p-3 text-xs text-ink">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-forest" />
        <span>
          Record-keeping only: this logs an offline payment installment and updates the procurement balance.
        </span>
      </div>

      <div className="grid grid-cols-2 gap-3 rounded-2xl border border-border bg-surface p-3.5 text-sm">
        <div>
          <div className="text-xs text-muted">Receipt</div>
          <div className="font-mono font-bold text-forest">{procurement.receipt_number}</div>
        </div>
        <div>
          <div className="text-xs text-muted">Outstanding Balance</div>
          <div className="font-bold text-ink">{formatCurrency(remaining)}</div>
        </div>
      </div>

      <Input
        type="number"
        step="0.01"
        label="Installment Amount (INR)"
        error={errors.amount?.message}
        {...register('amount', {
          required: 'Amount is required.',
          min: { value: 0.01, message: 'Must be greater than 0.' },
          max: { value: remaining, message: `Cannot exceed ${formatCurrency(remaining)}.` },
        })}
      />

      <Select
        label="Payment Method"
        options={PAYMENT_METHODS}
        error={errors.payment_method?.message}
        {...register('payment_method', { required: 'Method is required.' })}
      />

      <Input
        label="Transaction / Reference ID (optional)"
        placeholder="e.g. UPI-88492011"
        {...register('transaction_id')}
      />

      <Input
        label="Notes (optional)"
        placeholder="First installment / Final settlement"
        {...register('notes')}
      />

      <div className="flex justify-end gap-2 pt-2">
        <Button variant="secondary" onClick={onCancel} disabled={isSubmitting}>
          Cancel
        </Button>
        <Button type="submit" isLoading={isSubmitting}>
          Record Payment
        </Button>
      </div>
    </form>
  );
};

export default PaymentForm;
