import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, useNavigate } from 'react-router-dom';
import { Sprout, UserPlus } from 'lucide-react';

import Button from '../../components/common/Button';
import Input from '../../components/common/Input';
import { useToast } from '../../context/ToastContext';
import { useAuth } from '../../hooks/useAuth';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';

const Register = () => {
  usePageTitle('Farmer Registration');
  const navigate = useNavigate();
  const { register: registerFarmer } = useAuth();
  const toast = useToast();
  const [serverError, setServerError] = useState('');

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm({
    defaultValues: {
      full_name: '',
      email: '',
      phone: '',
      password: '',
      village: '',
      district: '',
      state: 'Punjab',
      address: '',
    },
  });

  const onSubmit = async (values) => {
    setServerError('');
    try {
      await registerFarmer(values);
      toast.success('Registration successful! Welcome aboard.');
      navigate('/dashboard', { replace: true });
    } catch (error) {
      setServerError(getErrorMessage(error));
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-cream p-4 sm:p-8">
      <div className="w-full max-w-2xl rounded-3xl border border-border bg-surface p-6 shadow-sm sm:p-8">
        <div className="mb-6 flex items-center justify-between gap-3">
          <Link to="/" className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-forest text-lime">
              <Sprout className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-ink">Farmer Registration</h1>
              <p className="text-sm text-muted">Register once to book mandi slots and track payments.</p>
            </div>
          </Link>
          <Link to="/" className="text-xs font-semibold text-forest hover:underline">
            Back to Home
          </Link>
        </div>

        {serverError && (
          <div role="alert" className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-800">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="grid grid-cols-1 gap-4 sm:grid-cols-2" noValidate>
          <Input
            label="Full Name"
            placeholder="Harpreet Singh"
            error={errors.full_name?.message}
            {...register('full_name', { required: 'Full name is required.' })}
          />
          <Input
            type="email"
            label="Email Address"
            placeholder="harpreet@example.com"
            error={errors.email?.message}
            {...register('email', {
              required: 'Email is required.',
              pattern: { value: /^\S+@\S+\.\S+$/, message: 'Enter a valid email address.' },
            })}
          />
          <Input
            label="Phone Number"
            placeholder="9876543210"
            error={errors.phone?.message}
            {...register('phone', {
              required: 'Phone number is required.',
              pattern: { value: /^\d{10,15}$/, message: 'Phone must be 10 to 15 digits.' },
            })}
          />
          <Input
            type="password"
            label="Password"
            placeholder="Minimum 6 characters"
            error={errors.password?.message}
            {...register('password', {
              required: 'Password is required.',
              minLength: { value: 6, message: 'Password must be at least 6 characters.' },
            })}
          />
          <Input
            label="Village"
            placeholder="Sahnewal"
            error={errors.village?.message}
            {...register('village', { required: 'Village is required.' })}
          />
          <Input
            label="District"
            placeholder="Ludhiana"
            error={errors.district?.message}
            {...register('district', { required: 'District is required.' })}
          />
          <Input
            label="State"
            placeholder="Punjab"
            error={errors.state?.message}
            {...register('state', { required: 'State is required.' })}
          />
          <Input
            label="Address (optional)"
            placeholder="Ward / Street"
            error={errors.address?.message}
            {...register('address')}
          />

          <div className="sm:col-span-2 mt-2">
            <Button type="submit" variant="primary" size="lg" isLoading={isSubmitting} className="w-full">
              <UserPlus className="h-4 w-4" />
              Create Farmer Account
            </Button>
          </div>
        </form>

        <p className="mt-6 text-center text-sm text-muted">
          Already registered?{' '}
          <Link to="/login" className="font-semibold text-forest hover:underline">
            Sign in here
          </Link>
        </p>
      </div>
    </div>
  );
};

export default Register;
