import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, ShieldCheck, Sprout } from 'lucide-react';

import Button from '../../components/common/Button';
import Input from '../../components/common/Input';
import Tabs from '../../components/common/Tabs';
import { useToast } from '../../context/ToastContext';
import { useAuth } from '../../hooks/useAuth';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { ROLE_HOME_ROUTE } from '../../utils/constants';

const Login = () => {
  usePageTitle('Sign In');
  const navigate = useNavigate();
  const { login } = useAuth();
  const toast = useToast();
  const [portal, setPortal] = useState('farmer');
  const [serverError, setServerError] = useState('');

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm({
    defaultValues: { identifier: '', password: '' },
  });

  const onSubmit = async (values) => {
    setServerError('');
    try {
      const user = await login(values, { staffPortal: portal === 'staff' });
      toast.success(`Welcome back, ${user.full_name}`);
      navigate(ROLE_HOME_ROUTE[user.role] || '/dashboard', { replace: true });
    } catch (error) {
      setServerError(getErrorMessage(error));
    }
  };

  return (
    <div className="grid min-h-screen bg-cream lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-forest-dark p-10 text-white lg:flex">
        <Link to="/" className="flex items-center gap-3 w-fit">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-lime text-forest-dark">
            <Sprout className="h-6 w-6" />
          </div>
          <div>
            <div className="text-xl font-bold tracking-tight">MandiFlow</div>
            <div className="text-sm text-white/75">Smart Farmer Procurement System</div>
          </div>
        </Link>

        <div className="max-w-md space-y-5">
          <span className="inline-flex items-center gap-2 rounded-full bg-forest px-3.5 py-1.5 text-xs font-semibold text-lime">
            <ShieldCheck className="h-4 w-4" />
            Real-Time Queue &amp; Digital Mandi Records
          </span>
          <h1 className="text-4xl font-bold leading-tight">
            Zero-chaos grain procurement, from slot booking to final receipt.
          </h1>
          <p className="text-base text-white/80">
            Book your mandi slot online, track your live token position from home, and access transparent procurement and payment records.
          </p>
        </div>

        <div className="text-sm text-white/60">Punjab Agricultural Procurement Network</div>
      </div>

      <div className="flex items-center justify-center p-5 sm:p-8">
        <div className="w-full max-w-md rounded-3xl border border-border bg-surface p-6 shadow-sm sm:p-8">
          <div className="mb-6 flex items-center justify-between gap-3 lg:hidden">
            <Link to="/" className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-forest text-lime">
                <Sprout className="h-6 w-6" />
              </div>
              <div className="text-lg font-bold text-ink">MandiFlow</div>
            </Link>
            <Link to="/" className="text-xs font-semibold text-forest hover:underline">
              Home
            </Link>
          </div>

          <h2 className="text-2xl font-bold text-ink">Sign in to your account</h2>
          <p className="mt-1 text-sm text-muted">Use your registered email or phone number.</p>

          <div className="mt-5">
            <Tabs
              activeTab={portal}
              onChange={(value) => {
                setPortal(value);
                setServerError('');
              }}
              tabs={[
                { value: 'farmer', label: 'Farmer Sign In' },
                { value: 'staff', label: 'Staff / Admin Portal' },
              ]}
            />
          </div>

          {serverError && (
            <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-800">
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="mt-5 space-y-4" noValidate>
            <Input
              label="Email or Phone Number"
              placeholder={portal === 'staff' ? 'staff.ludhiana@procurement.in' : 'gurpreet@farmer.in or 9876500101'}
              error={errors.identifier?.message}
              {...register('identifier', { required: 'Email or phone is required.' })}
            />

            <Input
              type="password"
              label="Password"
              placeholder="Enter your password"
              error={errors.password?.message}
              {...register('password', { required: 'Password is required.' })}
            />

            <Button type="submit" variant="primary" size="lg" isLoading={isSubmitting} className="w-full">
              Sign In
              <ArrowRight className="h-4 w-4" />
            </Button>
          </form>

          {portal === 'farmer' && (
            <p className="mt-6 text-center text-sm text-muted">
              New farmer?{' '}
              <Link to="/register" className="font-semibold text-forest hover:underline">
                Create a farmer account
              </Link>
            </p>
          )}
        </div>
      </div>
    </div>
  );
};

export default Login;
