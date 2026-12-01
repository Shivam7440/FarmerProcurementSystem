import { useCallback, useEffect, useRef, useState } from 'react';
import { tokenStorage } from '../utils/tokenStorage';

const RECONNECT_BASE_DELAY_MS = 1000;
const RECONNECT_MAX_DELAY_MS = 15000;

export const useNotificationSocket = (enabled) => {
  const [unreadCount, setUnreadCount] = useState(0);
  const [latestNotification, setLatestNotification] = useState(null);
  const [connectionStatus, setConnectionStatus] = useState(enabled ? 'connecting' : 'idle');

  const socketRef = useRef(null);
  const reconnectAttemptRef = useRef(0);
  const reconnectTimerRef = useRef(null);
  const isUnmountedRef = useRef(false);

  useEffect(() => {
    isUnmountedRef.current = false;

    const clearReconnectTimer = () => {
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
    };

    if (!enabled) {
      return undefined;
    }

    const connectSocket = () => {
      const token = tokenStorage.getAccessToken();
      if (!token) {
        setConnectionStatus('error');
        return;
      }

      setConnectionStatus('connecting');
      const wsBase = import.meta.env.VITE_WS_URL;
      const socket = new WebSocket(`${wsBase}/notifications/?token=${token}`);
      socketRef.current = socket;

      socket.onopen = () => {
        reconnectAttemptRef.current = 0;
        setConnectionStatus('connected');
      };

      socket.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          if (message.type === 'notification_snapshot' || message.type === 'notification.snapshot') {
            setUnreadCount(message.data.unread_count);
          } else if (message.type === 'notification_created' || message.type === 'notification.new') {
            setLatestNotification(message.data);
            setUnreadCount((current) => current + 1);
          }
        } catch {
          // Ignore malformed frames
        }
      };

      socket.onclose = (event) => {
        if (isUnmountedRef.current) return;
        setConnectionStatus('disconnected');

        if (event.code === 4401) {
          setConnectionStatus('error');
          return;
        }

        const attempt = reconnectAttemptRef.current + 1;
        reconnectAttemptRef.current = attempt;
        const delay = Math.min(RECONNECT_BASE_DELAY_MS * 2 ** (attempt - 1), RECONNECT_MAX_DELAY_MS);
        clearReconnectTimer();
        reconnectTimerRef.current = setTimeout(connectSocket, delay);
      };

      socket.onerror = () => {};
    };

    connectSocket();

    return () => {
      isUnmountedRef.current = true;
      clearReconnectTimer();
      if (socketRef.current) {
        socketRef.current.onclose = null;
        socketRef.current.close();
        socketRef.current = null;
      }
    };
  }, [enabled]);

  const decrementUnreadCount = useCallback((by = 1) => {
    setUnreadCount((current) => Math.max(0, current - by));
  }, []);

  const resetUnreadCount = useCallback(() => setUnreadCount(0), []);

  return {
    unreadCount: enabled ? unreadCount : 0,
    latestNotification,
    connectionStatus: enabled ? connectionStatus : 'idle',
    decrementUnreadCount,
    resetUnreadCount,
  };
};
