import { useForm } from 'react-hook-form';
import { KeyRound } from 'lucide-react';

import Button from '../common/Button';
import Card, { CardBody, CardHeader, CardTitle } from '../common/Card';
import Input from '../common/Input';
import { useToast } from '../../context/ToastContext';
import { getErrorMessage } from '../../services/api';
import { authService } from '../../services/authService';

const AccountSecurity = () => {
  const toast = useToast();
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm({
    defaultValues: { current_password: '', new_password: '', confirm_password: '' },
  });

  const onSubmit = async (values) => {
    if (values.new_password !== values.confirm_password) {
      toast.error('New password and confirmation do not match.');
      return;
    }
    try {
      await authService.changePassword({
        current_password: values.current_password,
        new_password: values.new_password,
      });
      toast.success('Password changed successfully.');
      reset();
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <KeyRound className="h-5 w-5 text-forest" />
          Change Password
        </CardTitle>
      </CardHeader>
      <CardBody>
        <form onSubmit={handleSubmit(onSubmit)} className="max-w-md space-y-4" noValidate>
          <Input
            type="password"
            label="Current Password"
            error={errors.current_password?.message}
            {...register('current_password', { required: 'Current password is required.' })}
          />
          <Input
            type="password"
            label="New Password"
            error={errors.new_password?.message}
            {...register('new_password', {
              required: 'New password is required.',
              minLength: { value: 6, message: 'Minimum 6 characters required.' },
            })}
          />
          <Input
            type="password"
            label="Confirm New Password"
            error={errors.confirm_password?.message}
            {...register('confirm_password', { required: 'Please confirm your new password.' })}
          />
          <Button type="submit" isLoading={isSubmitting}>
            Update Password
          </Button>
        </form>
      </CardBody>
    </Card>
  );
};

export default AccountSecurity;
