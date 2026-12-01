import { useCallback, useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Download, Filter } from 'lucide-react';

import Button from '../../components/common/Button';
import Card, { CardBody, CardHeader, CardTitle } from '../../components/common/Card';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import PageHeader from '../../components/common/PageHeader';
import Select from '../../components/common/Select';
import { SkeletonStatRow } from '../../components/common/Skeleton';
import StatCard from '../../components/common/StatCard';
import { useToast } from '../../context/ToastContext';
import { usePageTitle } from '../../hooks/usePageTitle';
import { adminService } from '../../services/adminService';
import { getErrorMessage } from '../../services/api';
import { centreService } from '../../services/centreService';
import { formatCurrency } from '../../utils/formatters';

const CHART_COLORS = ['#164B37', '#C8F451', '#2E7D32', '#103B2C', '#7A867D'];

const Reports = () => {
  usePageTitle('System Analytics');
  const toast = useToast();

  const [centres, setCentres] = useState([]);
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [centreId, setCentreId] = useState('');

  const [report, setReport] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    centreService.listActive().then(setCentres).catch(() => {});
  }, []);

  const loadReport = useCallback(async () => {
    setIsLoading(true);
    setError('');
    try {
      const data = await adminService.getReport({
        dateFrom: dateFrom || undefined,
        dateTo: dateTo || undefined,
        centreId: centreId || undefined,
      });
      setReport(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [dateFrom, dateTo, centreId]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const handleExport = async (reportType) => {
    try {
      await adminService.exportReportCSV({
        reportType,
        dateFrom: dateFrom || undefined,
        dateTo: dateTo || undefined,
        centreId: centreId || undefined,
      });
      toast.success(`Exported ${reportType.replace('_', ' ')} CSV.`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const dailyData = (report?.daily_volume || []).map((d) => ({
    ...d,
    valueNum: Number(d.value),
    qtyNum: Number(d.quantity),
  }));

  const monthlyData = (report?.monthly_trend || []).map((m) => ({
    ...m,
    valueNum: Number(m.value),
    qtyNum: Number(m.quantity),
  }));

  const cropData = (report?.procurement_summary?.by_crop || []).map((c) => ({
    ...c,
    valueNum: Number(c.total_value),
    qtyNum: Number(c.total_quantity),
  }));

  const centreData = (report?.centre_breakdown || []).map((c) => ({
    ...c,
    valueNum: Number(c.procurement_value),
    paidNum: Number(c.paid_amount),
  }));

  const paymentData = (report?.payment_summary?.by_status || []).map((p) => ({
    name: p.status.toUpperCase(),
    count: p.count,
    amountNum: Number(p.total_amount),
  }));

  const growthData = report?.farmer_registration_growth || [];

  return (
    <div className="space-y-6">
      <PageHeader title="System Analytics &amp; Reports" subtitle="Real-time PostgreSQL aggregations across all centres, crops, and payments">
        <Button variant="secondary" size="sm" onClick={() => handleExport('centre_performance')}>
          <Download className="h-4 w-4" />
          Export Centres CSV
        </Button>
      </PageHeader>

      <Card>
        <CardBody className="grid grid-cols-1 items-end gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Input type="date" label="From Date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          <Input type="date" label="To Date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          <Select
            label="Centre"
            placeholder="All centres"
            value={centreId}
            onChange={(e) => setCentreId(e.target.value)}
            options={centres.map((c) => ({ value: String(c.id), label: `${c.name} (${c.code})` }))}
          />
          <Button onClick={loadReport} isLoading={isLoading}>
            <Filter className="h-4 w-4" />
            Apply Filters
          </Button>
        </CardBody>
      </Card>

      {error && <ErrorState message={error} onRetry={loadReport} />}

      {isLoading && !report ? (
        <SkeletonStatRow count={4} />
      ) : report ? (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Total Procurement Value"
              value={formatCurrency(report.procurement_summary.total_value)}
              subtext={`${report.procurement_summary.total_quantity} Qtl across ${report.procurement_summary.total_records} records`}
              highlight
            />
            <StatCard
              label="Total Paid Out"
              value={formatCurrency(report.payment_summary.total_paid_amount)}
              subtext={`Pending: ${formatCurrency(report.payment_summary.pending_amount)}`}
            />
            <StatCard
              label="Booking Completion Rate"
              value={`${report.booking_summary.completion_rate}%`}
              subtext={`${report.booking_summary.completed} / ${report.booking_summary.total} bookings`}
            />
            <StatCard
              label="Registered Farmers"
              value={report.platform_totals.total_farmers}
              subtext={`${report.platform_totals.active_centres} active centres`}
            />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Daily Procurement Volume (INR)</CardTitle>
                <Button variant="ghost" size="sm" onClick={() => handleExport('daily_volume')}>
                  <Download className="h-4 w-4" /> CSV
                </Button>
              </CardHeader>
              <CardBody className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={dailyData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5EBDD" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val) => formatCurrency(val)} />
                    <Area type="monotone" dataKey="valueNum" name="Value" stroke="#164B37" fill="#C8F451" fillOpacity={0.65} />
                  </AreaChart>
                </ResponsiveContainer>
              </CardBody>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Monthly Procurement Trend</CardTitle>
                <Button variant="ghost" size="sm" onClick={() => handleExport('monthly_trend')}>
                  <Download className="h-4 w-4" /> CSV
                </Button>
              </CardHeader>
              <CardBody className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={monthlyData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5EBDD" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Line type="monotone" dataKey="valueNum" name="Value (INR)" stroke="#164B37" strokeWidth={2.5} />
                    <Line type="monotone" dataKey="qtyNum" name="Quantity (Qtl)" stroke="#65a30d" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </CardBody>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Crop Distribution (Value)</CardTitle>
                <Button variant="ghost" size="sm" onClick={() => handleExport('crop_distribution')}>
                  <Download className="h-4 w-4" /> CSV
                </Button>
              </CardHeader>
              <CardBody className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={cropData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5EBDD" />
                    <XAxis dataKey="crop_name" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val) => formatCurrency(val)} />
                    <Bar dataKey="valueNum" name="Procurement Value" fill="#164B37" radius={[8, 8, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardBody>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Centre Performance</CardTitle>
                <Button variant="ghost" size="sm" onClick={() => handleExport('centre_performance')}>
                  <Download className="h-4 w-4" /> CSV
                </Button>
              </CardHeader>
              <CardBody className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={centreData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5EBDD" />
                    <XAxis dataKey="centre_code" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val) => formatCurrency(val)} />
                    <Legend />
                    <Bar dataKey="valueNum" name="Billed Value" fill="#164B37" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="paidNum" name="Paid Out" fill="#C8F451" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardBody>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Payment Status Breakdown</CardTitle>
                <Button variant="ghost" size="sm" onClick={() => handleExport('payment_status')}>
                  <Download className="h-4 w-4" /> CSV
                </Button>
              </CardHeader>
              <CardBody className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={paymentData} dataKey="count" nameKey="name" cx="50%" cy="50%" outerRadius={90} label>
                      {paymentData.map((entry, idx) => (
                        <Cell key={entry.name} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              </CardBody>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Farmer Registration Growth</CardTitle>
              </CardHeader>
              <CardBody className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={growthData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5EBDD" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="registrations" name="New Farmers" fill="#103B2C" radius={[8, 8, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardBody>
            </Card>
          </div>
        </>
      ) : null}
    </div>
  );
};

export default Reports;
