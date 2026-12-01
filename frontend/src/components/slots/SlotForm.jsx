import { useEffect } from 'react';
import { useForm } from 'react-hook-form';

import Button from '../common/Button';
import Input from '../common/Input';
import Select from '../common/Select';

const SlotForm = ({ initialData, centres = [], onSubmit, onCancel, isSubmitting }) => {
  const isEdit = Boolean(initialData);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm({
    defaultValues: {
      centre_id: centres[0]?.id ? String(centres[0].id) : '',
      date: new Date().toISOString().slice(0, 10),
      start_time: '09:00',
      end_time: '12:00',
      max_farmers: 10,
      max_concurrent_serving: 1,
    },
  });

  useEffect(() => {
    if (initialData) {
      reset({
        centre_id: String(initialData.centre_id),
        date: initialData.date,
        start_time: initialData.start_time?.slice(0, 5),
        end_time: initialData.end_time?.slice(0, 5),
        max_farmers: initialData.max_farmers,
        max_concurrent_serving: initialData.max_concurrent_serving || 1,
      });
    }
  }, [initialData, reset]);

  return (
    <form
      onSubmit={handleSubmit((vals) =>
        onSubmit({
          ...vals,
          centre_id: Number(vals.centre_id),
          max_farmers: Number(vals.max_farmers),
          max_concurrent_serving: Number(vals.max_concurrent_serving),
        }),
      )}
      className="space-y-4"
      noValidate
    >
      {!isEdit && (
        <Select
          label="Procurement Centre"
          placeholder="Choose centre..."
          options={centres.map((c) => ({ value: String(c.id), label: `${c.name} (${c.code})` }))}
          error={errors.centre_id?.message}
          {...register('centre_id', { required: 'Centre is required.' })}
        />
      )}
      <Input
        type="date"
        label="Date"
        error={errors.date?.message}
        {...register('date', { required: 'Date is required.' })}
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          type="time"
          label="Start Time"
          error={errors.start_time?.message}
          {...register('start_time', { required: 'Start time is required.' })}
        />
        <Input
          type="time"
          label="End Time"
          error={errors.end_time?.message}
          {...register('end_time', { required: 'End time is required.' })}
        />
      </div>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          type="number"
          label="Max Farmers (Capacity)"
          min={1}
          max={500}
          error={errors.max_farmers?.message}
          {...register('max_farmers', { required: 'Capacity is required.', min: { value: 1, message: 'At least 1.' } })}
        />
        <Input
          type="number"
          label="Simultaneous Counters"
          min={1}
          max={20}
          error={errors.max_concurrent_serving?.message}
          {...register('max_concurrent_serving', { required: 'Required.', min: { value: 1, message: 'At least 1.' } })}
        />
      </div>
      <div className="flex justify-end gap-2 pt-2">
        <Button variant="secondary" onClick={onCancel} disabled={isSubmitting}>
          Cancel
        </Button>
        <Button type="submit" isLoading={isSubmitting}>
          {isEdit ? 'Save Slot' : 'Create Slot'}
        </Button>
      </div>
    </form>
  );
};

export default SlotForm;
