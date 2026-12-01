import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';

import Button from '../common/Button';
import Input from '../common/Input';
import Select from '../common/Select';
import { cropPriceService } from '../../services/cropPriceService';
import { CROP_OPTIONS } from '../../utils/constants';
import { formatCurrency } from '../../utils/formatters';

const ProcurementForm = ({
  booking,
  isWalkIn = false,
  centres = [],
  farmers = [],
  onSubmit,
  onCancel,
  isSubmitting,
}) => {
  const [currentPrices, setCurrentPrices] = useState([]);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm({
    defaultValues: {
      crop_name: 'Wheat',
      quantity: '',
      unit: 'Quintal',
      price_per_unit: '',
      quality_notes: '',
      centre_id: centres[0]?.id ? String(centres[0].id) : '',
      farmer_id: farmers[0]?.id ? String(farmers[0].id) : '',
    },
  });

  useEffect(() => {
    cropPriceService
      .getCurrent()
      .then((prices) => {
        setCurrentPrices(prices || []);
      })
      .catch(() => {});
  }, []);

  const selectedCrop = watch('crop_name');
  const quantity = watch('quantity');
  const pricePerUnit = watch('price_per_unit');

  const refPrice = currentPrices.find((p) => p.crop_name.toLowerCase() === selectedCrop?.toLowerCase());

  useEffect(() => {
    if (refPrice && !pricePerUnit) {
      setValue('price_per_unit', refPrice.price_per_unit);
    }
  }, [refPrice, pricePerUnit, setValue]);

  const handleCropChange = (e) => {
    const crop = e.target.value;
    setValue('crop_name', crop);
    const match = currentPrices.find((p) => p.crop_name.toLowerCase() === crop.toLowerCase());
    if (match) {
      setValue('price_per_unit', match.price_per_unit);
    }
  };

  const qtyNum = Number(quantity || 0);
  const priceNum = Number(pricePerUnit || 0);
  const previewTotal = qtyNum > 0 && priceNum > 0 ? qtyNum * priceNum : 0;

  return (
    <form
      onSubmit={handleSubmit((vals) => {
        const payload = {
          crop_name: vals.crop_name,
          quantity: vals.quantity,
          unit: vals.unit,
          price_per_unit: vals.price_per_unit || undefined,
          quality_notes: vals.quality_notes,
        };
        if (isWalkIn) {
          payload.is_walk_in = true;
          payload.centre_id = Number(vals.centre_id);
          payload.farmer_id = Number(vals.farmer_id);
        } else {
          payload.booking_id = booking.booking_id;
        }
        return onSubmit(payload);
      })}
      className="space-y-4"
      noValidate
    >
      {booking && (
        <div className="rounded-2xl border border-border bg-cream/70 p-3.5 text-sm">
          <div className="font-bold text-ink">{booking.farmer_name}</div>
          <div className="font-mono text-xs font-semibold text-forest">Token: {booking.token_number}</div>
        </div>
      )}

      {isWalkIn && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Select
            label="Centre"
            options={centres.map((c) => ({ value: String(c.id), label: `${c.name} (${c.code})` }))}
            error={errors.centre_id?.message}
            {...register('centre_id', { required: 'Centre is required.' })}
          />
          <Select
            label="Farmer"
            options={farmers.map((f) => ({ value: String(f.id), label: `${f.full_name} (${f.phone})` }))}
            error={errors.farmer_id?.message}
            {...register('farmer_id', { required: 'Farmer is required.' })}
          />
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Select
          label="Crop"
          options={CROP_OPTIONS.map((c) => ({ value: c, label: c }))}
          value={selectedCrop}
          onChange={handleCropChange}
        />
        <Input
          label="Unit"
          error={errors.unit?.message}
          {...register('unit', { required: 'Unit is required.' })}
        />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          type="number"
          step="0.01"
          label="Quantity"
          placeholder="e.g. 15.50"
          error={errors.quantity?.message}
          {...register('quantity', {
            required: 'Quantity is required.',
            min: { value: 0.01, message: 'Must be greater than 0.' },
          })}
        />
        <Input
          type="number"
          step="0.01"
          label="Price per Unit (INR)"
          helperText={refPrice ? `Reference MSP: ${formatCurrency(refPrice.price_per_unit)}/${refPrice.unit}` : 'Enter rate per unit'}
          error={errors.price_per_unit?.message}
          {...register('price_per_unit', {
            required: 'Rate is required.',
            min: { value: 1, message: 'Rate must be positive.' },
          })}
        />
      </div>

      <Input
        label="Quality / Moisture Notes (optional)"
        placeholder="Grade A, moisture 11.5%"
        {...register('quality_notes')}
      />

      <div className="flex items-center justify-between rounded-2xl bg-forest px-4 py-3 text-white">
        <span className="text-sm text-white/80">Estimated Total (server verifies)</span>
        <span className="text-lg font-bold text-lime">{formatCurrency(previewTotal)}</span>
      </div>

      <div className="flex justify-end gap-2 pt-2">
        <Button variant="secondary" onClick={onCancel} disabled={isSubmitting}>
          Cancel
        </Button>
        <Button type="submit" isLoading={isSubmitting}>
          Record Procurement
        </Button>
      </div>
    </form>
  );
};

export default ProcurementForm;
