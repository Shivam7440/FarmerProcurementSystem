import { useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  BarChart3,
  Building2,
  CheckCircle2,
  ClipboardList,
  IndianRupee,
  RefreshCw,
  ShieldCheck,
  Tags,
  UserCog,
  Users,
  Wheat,
} from 'lucide-react';

import Button from '../../components/common/Button';
import Card, { CardBody, CardHeader, CardTitle } from '../../components/common/Card';
import ErrorState from '../../components/common/ErrorState';
import PageHeader from '../../components/common/PageHeader';
import { SkeletonStatRow } from '../../components/common/Skeleton';
import StatCard from '../../components/common/StatCard';
import { useFetch } from '../../hooks/useFetch';
import { usePageTitle } from '../../hooks/usePageTitle';
import { adminService } from '../../services/adminService';
import { formatCurrency } from '../../utils/formatters';

const AdminDashboard = () => {
  usePageTitle('Admin Dashboard');
  const fetchReport = useCallback(() => adminService.getReport(), []);
  const { data, isLoading, error, refetch } = useFetch(fetchReport);

  if (isLoading && !data) {
    return <SkeletonStatRow count={8} />;
  }

  if (error && !data) {
    return <ErrorState message={error} onRetry={refetch} />;
  }

  const { platform_totals: pt, booking_summary: bs, procurement_summary: ps, payment_summary: pays } = data || {};

  return (
    <div className="space-y-6">
      <PageHeader title="Admin Control Center" subtitle="System-wide metrics across all Punjab procurement centres">
        <Button variant="secondary" size="sm" onClick={refetch} disabled={isLoading}>
          <RefreshCw className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
        <Link to="/admin/reports">
          <Button variant="lime" size="sm">
            <BarChart3 className="h-4 w-4" />
            View Analytics
          </Button>
        </Link>
      </PageHeader>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          icon={Users}
          label="Registered Farmers"
          value={pt?.total_farmers ?? 0}
          subtext={`${pt?.total_staff ?? 0} staff accounts`}
        />
        <StatCard
          icon={Building2}
          label="Active Centres"
          value={`${pt?.active_centres ?? 0} / ${pt?.total_centres ?? 0}`}
          subtext="Punjab Mandi Network"
        />
        <StatCard
          icon={ClipboardList}
          label="Total Bookings"
          value={bs?.total ?? 0}
          subtext={`${bs?.completed ?? 0} completed • ${bs?.cancelled ?? 0} cancelled`}
        />
        <StatCard
          icon={CheckCircle2}
          label="Completion Rate"
          value={`${bs?.completion_rate ?? 0}%`}
          subtext={`${bs?.no_show ?? 0} no-shows`}
        />
        <StatCard
          icon={Wheat}
          label="Procurement Quantity"
          value={`${ps?.total_quantity ?? '0.00'} Qtl`}
          subtext={`${ps?.total_records ?? 0} deliveries`}
        />
        <StatCard
          icon={IndianRupee}
          label="Total Procurement Value"
          value={formatCurrency(ps?.total_value ?? 0)}
          subtext="Verified server totals"
          highlight
        />
        <StatCard
          icon={IndianRupee}
          label="Total Paid Out"
          value={formatCurrency(pays?.total_paid_amount ?? 0)}
          subtext={`${pays?.total_entries ?? 0} payment entries`}
        />
        <StatCard
          icon={IndianRupee}
          label="Pending / Partial Balance"
          value={formatCurrency(pays?.pending_amount ?? 0)}
          subtext={`${pays?.pending_count ?? 0} procurements open`}
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Administration Shortcuts</CardTitle>
        </CardHeader>
        <CardBody className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[
            { to: '/admin/users', icon: Users, title: 'User Management', desc: 'Search, inspect, and activate/deactivate accounts' },
            { to: '/admin/staff', icon: UserCog, title: 'Staff & Centre Assignment', desc: 'Create staff accounts and assign centres' },
            { to: '/admin/centres', icon: Building2, title: 'Centres & Monitoring', desc: 'Add, configure, and monitor mandi centres' },
            { to: '/admin/crop-prices', icon: Tags, title: 'Crop Price Table', desc: 'Maintain MSP & reference prices with history' },
            { to: '/admin/reports', icon: BarChart3, title: 'Analytics & CSV Exports', desc: 'Charts by crop, centre, month, and status' },
            { to: '/admin/audit-logs', icon: ShieldCheck, title: 'Audit Logs', desc: 'Inspect immutable operational audit trails' },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.to}
                to={item.to}
                className="flex items-start gap-3.5 rounded-2xl border border-border bg-cream/40 p-4 transition-colors hover:border-forest hover:bg-cream"
              >
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-forest text-lime">
                  <Icon className="h-5 w-5" />
                </div>
                <div>
                  <div className="font-bold text-ink">{item.title}</div>
                  <div className="mt-0.5 text-xs text-muted">{item.desc}</div>
                </div>
              </Link>
            );
          })}
        </CardBody>
      </Card>
    </div>
  );
};

export default AdminDashboard;
