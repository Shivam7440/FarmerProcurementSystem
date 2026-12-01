import AccountSecurity from '../../components/common/AccountSecurity';
import PageHeader from '../../components/common/PageHeader';
import { usePageTitle } from '../../hooks/usePageTitle';

const SecurityPage = () => {
  usePageTitle('Account Security');
  return (
    <div className="space-y-6">
      <PageHeader title="Account Security" subtitle="Update your password to keep your account protected" />
      <AccountSecurity />
    </div>
  );
};

export default SecurityPage;
