import { useEffect } from 'react';
import { useForm } from 'react-hook-form';

import Button from '../common/Button';
import Input from '../common/Input';

const CentreForm = ({ initialData, onSubmit, onCancel, isSubmitting }) => {
  const isEdit = Boolean(initialData);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm({
    defaultValues: {
      code: '',
      name: '',
      location: '',
      district: '',
      address: '',
      contact_number: '',
      opening_time: '08:00',
      closing_time: '18:00',
    },
  });

  useEffect(() => {
    if (initialData) {
      reset({
        code: initialData.code || '',
        name: initialData.name || '',
        location: initialData.location || '',
        district: initialData.district || '',
        address: initialData.address || '',
        contact_number: initialData.contact_number || '',
        opening_time: initialData.opening_time?.slice(0, 5) || '08:00',
        closing_time: initialData.closing_time?.slice(0, 5) || '18:00',
      });
    }
  }, [initialData, reset]);

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          label="Centre Code"
          placeholder="LDH"
          disabled={isEdit}
          error={errors.code?.message}
          {...register('code', {
            required: 'Code is required.',
            pattern: { value: /^[A-Za-z0-9]{2,10}$/, message: '2–10 alphanumeric chars.' },
          })}
        />
        <Input
          label="District"
          placeholder="Ludhiana"
          error={errors.district?.message}
          {...register('district', { required: 'District is required.' })}
        />
      </div>
      <Input
        label="Centre Name"
        placeholder="Ludhiana Grain Mandi"
        error={errors.name?.message}
        {...register('name', { required: 'Centre name is required.' })}
      />
      <Input
        label="Location / Market Area"
        placeholder="Gill Road, Ludhiana"
        error={errors.location?.message}
        {...register('location', { required: 'Location is required.' })}
      />
      <Input
        label="Full Address"
        placeholder="Plot 14, New Grain Market..."
        {...register('address')}
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Input
          label="Contact Number"
          placeholder="9815100101"
          error={errors.contact_number?.message}
          {...register('contact_number', {
            required: 'Contact number is required.',
            pattern: { value: /^\d{10,15}$/, message: '10–15 digits.' },
          })}
        />
        <Input
          type="time"
          label="Opening Time"
          error={errors.opening_time?.message}
          {...register('opening_time', { required: 'Required.' })}
        />
        <Input
          type="time"
          label="Closing Time"
          error={errors.closing_time?.message}
          {...register('closing_time', { required: 'Required.' })}
        />
      </div>
      <div className="flex justify-end gap-2 pt-2">
        <Button variant="secondary" onClick={onCancel} disabled={isSubmitting}>
          Cancel
        </Button>
        <Button type="submit" isLoading={isSubmitting}>
          {isEdit ? 'Save Changes' : 'Create Centre'}
        </Button>
      </div>
    </form>
  );
};

export default CentreForm;
