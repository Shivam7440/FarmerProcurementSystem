import { useEffect } from 'react';
import { useForm } from 'react-hook-form';
import { User } from 'lucide-react';

import AccountSecurity from '../../components/common/AccountSecurity';
import Button from '../../components/common/Button';
import Card, { CardBody, CardHeader, CardTitle } from '../../components/common/Card';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import Loader from '../../components/common/Loader';
import PageHeader from '../../components/common/PageHeader';
import { useToast } from '../../context/ToastContext';
import { useAuth } from '../../hooks/useAuth';
import { useFetch } from '../../hooks/useFetch';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { farmerService } from '../../services/farmerService';

const Profile = () => {
  usePageTitle('My Profile');
  const toast = useToast();
  const { setUser } = useAuth();
  const { data: profile, isLoading, error, refetch } = useFetch(farmerService.getProfile);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm({
    defaultValues: { full_name: '', village: '', district: '', state: 'Punjab', address: '' },
  });

  useEffect(() => {
    if (profile) {
      reset({
        full_name: profile.full_name || '',
        village: profile.village || '',
        district: profile.district || '',
        state: profile.state || 'Punjab',
        address: profile.address || '',
      });
    }
  }, [profile, reset]);

  const onSubmit = async (values) => {
    try {
      const updated = await farmerService.updateProfile(values);
      setUser((prev) => (prev ? { ...prev, full_name: updated.full_name } : prev));
      toast.success('Profile updated successfully.');
      refetch();
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  if (isLoading && !profile) return <Loader message="Loading profile..." />;
  if (error && !profile) return <ErrorState message={error} onRetry={refetch} />;

  return (
    <div className="space-y-6">
      <PageHeader title="My Profile" subtitle="Manage your contact location and password" />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <User className="h-5 w-5 text-forest" />
              Farmer Details
            </CardTitle>
          </CardHeader>
          <CardBody>
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
              <Input
                label="Full Name"
                error={errors.full_name?.message}
                {...register('full_name', { required: 'Full name is required.' })}
              />
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Input label="Email" value={profile?.email || ''} disabled />
                <Input label="Phone" value={profile?.phone || ''} disabled />
              </div>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Input
                  label="Village"
                  error={errors.village?.message}
                  {...register('village', { required: 'Village is required.' })}
                />
                <Input
                  label="District"
                  error={errors.district?.message}
                  {...register('district', { required: 'District is required.' })}
                />
              </div>
              <Input
                label="State"
                error={errors.state?.message}
                {...register('state', { required: 'State is required.' })}
              />
              <Input label="Address" {...register('address')} />
              <Button type="submit" isLoading={isSubmitting}>
                Save Changes
              </Button>
            </form>
          </CardBody>
        </Card>

        <AccountSecurity />
      </div>
    </div>
  );
};

export default Profile;
