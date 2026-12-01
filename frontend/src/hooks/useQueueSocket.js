import { useEffect, useRef, useState } from 'react';
import { tokenStorage } from '../utils/tokenStorage';

const RECONNECT_BASE_DELAY_MS = 1000;
const RECONNECT_MAX_DELAY_MS = 15000;

export const useQueueSocket = (slotId, { onReconnect, onCalled } = {}) => {
  const [queueData, setQueueData] = useState(null);
  const [connectionStatus, setConnectionStatus] = useState(slotId ? 'connecting' : 'idle');

  const socketRef = useRef(null);
  const reconnectAttemptRef = useRef(0);
  const reconnectTimerRef = useRef(null);
  const isUnmountedRef = useRef(false);
  const hasConnectedOnceRef = useRef(false);
  const onReconnectRef = useRef(onReconnect);
  const onCalledRef = useRef(onCalled);

  useEffect(() => {
    onReconnectRef.current = onReconnect;
    onCalledRef.current = onCalled;
  }, [onReconnect, onCalled]);

  useEffect(() => {
    isUnmountedRef.current = false;
    hasConnectedOnceRef.current = false;

    const clearReconnectTimer = () => {
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
    };

    if (!slotId) {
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
      const socket = new WebSocket(`${wsBase}/queue/${slotId}/?token=${token}`);
      socketRef.current = socket;

      socket.onopen = () => {
        const wasReconnect = hasConnectedOnceRef.current;
        hasConnectedOnceRef.current = true;
        reconnectAttemptRef.current = 0;
        setConnectionStatus('connected');
        if (wasReconnect && onReconnectRef.current) {
          onReconnectRef.current();
        }
      };

      socket.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          if (
            message.type === 'queue_updated' ||
            message.type === 'queue.snapshot' ||
            message.type === 'queue.update'
          ) {
            setQueueData(message.data);
          } else if (message.type === 'booking_called' && onCalledRef.current) {
            onCalledRef.current(message.data);
          }
        } catch {
          // Ignore malformed frames
        }
      };

      socket.onclose = (event) => {
        if (isUnmountedRef.current) return;
        setConnectionStatus('disconnected');

        if (event.code === 4401 || event.code === 4403) {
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
  }, [slotId]);

  return {
    queueData: slotId ? queueData : null,
    connectionStatus: slotId ? connectionStatus : 'idle',
  };
};
