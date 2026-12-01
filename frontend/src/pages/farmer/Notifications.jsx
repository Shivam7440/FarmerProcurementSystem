import { useCallback, useEffect, useState } from 'react';
import { Bell, CheckCheck } from 'lucide-react';

import Button from '../../components/common/Button';
import Card from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Loader from '../../components/common/Loader';
import PageHeader from '../../components/common/PageHeader';
import Pagination from '../../components/common/Pagination';
import Tabs from '../../components/common/Tabs';
import { useNotifications } from '../../context/NotificationContext';
import { useToast } from '../../context/ToastContext';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { notificationService } from '../../services/notificationService';
import { formatDateTime } from '../../utils/formatters';

const Notifications = () => {
  usePageTitle('Notifications');
  const toast = useToast();
  const { decrementUnreadCount, resetUnreadCount, latestNotification } = useNotifications();

  const [filter, setFilter] = useState('all');
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ count: 0, results: [], unread_count: 0 });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const loadNotifications = useCallback(async (targetPage = page) => {
    setIsLoading(true);
    setError('');
    try {
      const res = await notificationService.list({
        unreadOnly: filter === 'unread',
        page: targetPage,
        pageSize: 15,
      });
      setData(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [filter, page]);

  useEffect(() => {
    loadNotifications(page);
  }, [loadNotifications, page]);

  useEffect(() => {
    if (latestNotification && page === 1) {
      loadNotifications(1);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [latestNotification]);

  const handleMarkRead = async (item) => {
    if (item.is_read) return;
    try {
      await notificationService.markRead(item.id);
      decrementUnreadCount(1);
      setData((prev) => ({
        ...prev,
        unread_count: Math.max(0, prev.unread_count - 1),
        results: prev.results.map((n) => (n.id === item.id ? { ...n, is_read: true } : n)),
      }));
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await notificationService.markAllRead();
      resetUnreadCount();
      toast.success('All notifications marked as read.');
      loadNotifications(page);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Notifications" subtitle="Real-time alerts for bookings, queue calls, procurement, and payments">
        <Button variant="secondary" size="sm" onClick={handleMarkAllRead} disabled={data.unread_count === 0}>
          <CheckCheck className="h-4 w-4" />
          Mark All Read
        </Button>
      </PageHeader>

      <Tabs
        activeTab={filter}
        onChange={(v) => {
          setFilter(v);
          setPage(1);
        }}
        tabs={[
          { value: 'all', label: 'All' },
          { value: 'unread', label: `Unread (${data.unread_count ?? 0})` },
        ]}
      />

      {error && <ErrorState message={error} onRetry={() => loadNotifications(page)} />}

      {isLoading ? (
        <Loader message="Loading notifications..." fullPage={false} />
      ) : data.results.length === 0 ? (
        <EmptyState
          icon={Bell}
          title="No notifications"
          message={filter === 'unread' ? 'You are all caught up!' : 'Notifications about your queue and payments will appear here.'}
        />
      ) : (
        <Card>
          <div className="divide-y divide-border">
            {data.results.map((item) => (
              <div
                key={item.id}
                className={`flex flex-col justify-between gap-3 p-4 sm:flex-row sm:items-center ${
                  item.is_read ? 'bg-surface' : 'bg-lime/15'
                }`}
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    {!item.is_read && <span className="h-2 w-2 rounded-full bg-forest" />}
                    <span className="font-bold text-ink">{item.title}</span>
                  </div>
                  <p className="text-sm text-ink/90">{item.message}</p>
                  <div className="text-xs text-muted">{formatDateTime(item.created_at)}</div>
                </div>
                {!item.is_read && (
                  <Button size="sm" variant="secondary" onClick={() => handleMarkRead(item)}>
                    Mark read
                  </Button>
                )}
              </div>
            ))}
          </div>
          <Pagination page={page} pageSize={15} count={data.count} onPageChange={setPage} />
        </Card>
      )}
    </div>
  );
};

export default Notifications;
