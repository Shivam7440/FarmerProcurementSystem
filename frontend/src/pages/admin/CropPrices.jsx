import { useCallback, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { Plus, Tags } from 'lucide-react';

import Button from '../../components/common/Button';
import Card, { CardBody, CardHeader, CardTitle } from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import Modal from '../../components/common/Modal';
import PageHeader from '../../components/common/PageHeader';
import Pagination from '../../components/common/Pagination';
import Select from '../../components/common/Select';
import { SkeletonTableRows } from '../../components/common/Skeleton';
import Table from '../../components/common/Table';
import { useToast } from '../../context/ToastContext';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { cropPriceService } from '../../services/cropPriceService';
import { CROP_OPTIONS } from '../../utils/constants';
import { formatCurrency, formatDate } from '../../utils/formatters';

const CropPrices = () => {
  usePageTitle('Crop Price Management');
  const toast = useToast();

  const [currentPrices, setCurrentPrices] = useState([]);
  const [history, setHistory] = useState({ count: 0, results: [] });
  const [page, setPage] = useState(1);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [modalOpen, setModalOpen] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm({
    defaultValues: {
      crop_name: 'Wheat',
      unit: 'Quintal',
      price_per_unit: '',
      effective_from: new Date().toISOString().slice(0, 10),
      notes: '',
    },
  });

  const loadData = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const [curr, hist] = await Promise.all([
        cropPriceService.getCurrent(),
        cropPriceService.list({ page: targetPage, pageSize: 15 }),
      ]);
      setCurrentPrices(curr);
      setHistory(hist);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [page]);

  useEffect(() => {
    loadData(page);
  }, [loadData, page]);

  const onSubmit = async (values) => {
    try {
      await cropPriceService.create(values);
      toast.success('New crop price saved.');
      setModalOpen(false);
      reset();
      loadData(1);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Crop Price Management"
        subtitle="Maintain reference MSP prices with effective dates; historical procurement totals remain immutable"
      >
        <Button onClick={() => setModalOpen(true)}>
          <Plus className="h-4 w-4" />
          Set New Price
        </Button>
      </PageHeader>

      {error && <ErrorState message={error} onRetry={() => loadData(page)} />}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {currentPrices.map((cp) => (
          <Card key={cp.id} dark>
            <CardBody className="p-4">
              <div className="text-xs font-bold uppercase tracking-wider text-lime">{cp.crop_name}</div>
              <div className="mt-1 text-2xl font-bold">{formatCurrency(cp.price_per_unit)}</div>
              <div className="mt-1 text-xs text-white/75">
                per {cp.unit} • from {formatDate(cp.effective_from)}
              </div>
            </CardBody>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Tags className="h-5 w-5 text-forest" />
            Price Revision History
          </CardTitle>
        </CardHeader>
        {isLoading ? (
          <Table columns={[{ label: 'Crop' }, { label: 'Unit' }, { label: 'Rate' }, { label: 'Effective' }, { label: 'Notes' }]}>
            <SkeletonTableRows rows={5} cols={5} />
          </Table>
        ) : history.results.length === 0 ? (
          <CardBody>
            <EmptyState icon={Tags} title="No crop prices configured" message="Add your first crop price rate." />
          </CardBody>
        ) : (
          <>
            <Table columns={[{ label: 'Crop' }, { label: 'Unit' }, { label: 'Price' }, { label: 'Effective From' }, { label: 'Notes' }]}>
              {history.results.map((item) => (
                <tr key={item.id} className="hover:bg-cream/40">
                  <td className="px-4 py-3.5 font-semibold text-ink">{item.crop_name}</td>
                  <td className="px-4 py-3.5 text-sm text-muted">{item.unit}</td>
                  <td className="px-4 py-3.5 font-bold text-forest">{formatCurrency(item.price_per_unit)}</td>
                  <td className="px-4 py-3.5 text-sm text-ink">{formatDate(item.effective_from)}</td>
                  <td className="px-4 py-3.5 text-sm text-muted">{item.notes || '—'}</td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={15} count={history.count} onPageChange={setPage} />
          </>
        )}
      </Card>

      <Modal isOpen={modalOpen} onClose={() => setModalOpen(false)} title="Add Crop Reference Price">
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <Select
            label="Crop"
            options={CROP_OPTIONS.map((c) => ({ value: c, label: c }))}
            {...register('crop_name', { required: 'Crop is required.' })}
          />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input label="Unit" error={errors.unit?.message} {...register('unit', { required: 'Required.' })} />
            <Input
              type="number"
              step="0.01"
              label="Price per Unit (INR)"
              error={errors.price_per_unit?.message}
              {...register('price_per_unit', { required: 'Price is required.', min: { value: 1, message: 'Must be positive.' } })}
            />
          </div>
          <Input
            type="date"
            label="Effective From"
            error={errors.effective_from?.message}
            {...register('effective_from', { required: 'Effective date is required.' })}
          />
          <Input label="Notes (optional)" placeholder="Rabi MSP revision" {...register('notes')} />
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={isSubmitting}>
              Save Price
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

export default CropPrices;
