import { createContext, useContext, useEffect } from 'react';
import { useAuth } from '../hooks/useAuth';
import { useNotificationSocket } from '../hooks/useNotificationSocket';
import { useToast } from './ToastContext';

const NotificationContext = createContext(null);

export const NotificationProvider = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const toast = useToast();

  const {
    unreadCount,
    latestNotification,
    connectionStatus,
    decrementUnreadCount,
    resetUnreadCount,
  } = useNotificationSocket(isAuthenticated);

  useEffect(() => {
    if (latestNotification) {
      toast.info(`${latestNotification.title}: ${latestNotification.message}`);
    }
  }, [latestNotification, toast]);

  const value = {
    unreadCount,
    latestNotification,
    connectionStatus,
    decrementUnreadCount,
    resetUnreadCount,
  };

  return (
    <NotificationContext.Provider value={value}>{children}</NotificationContext.Provider>
  );
};

export const useNotifications = () => {
  const context = useContext(NotificationContext);
  if (!context) {
    throw new Error('useNotifications must be used inside a <NotificationProvider>.');
  }
  return context;
};
