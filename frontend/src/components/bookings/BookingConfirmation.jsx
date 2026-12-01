import { CheckCircle2, Calendar, Clock, MapPin } from 'lucide-react';
import { Link } from 'react-router-dom';

import Button from '../common/Button';
import Modal from '../common/Modal';
import StatusBadge from '../common/StatusBadge';
import TokenPill from '../queue/TokenPill';
import { formatDate, formatTime } from '../../utils/formatters';

const BookingConfirmation = ({ booking, onClose }) => {
  if (!booking) return null;

  return (
    <Modal
      isOpen={Boolean(booking)}
      onClose={onClose}
      title="Slot Booking Confirmed"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Close
          </Button>
          <Link to="/queue" onClick={onClose}>
            <Button variant="lime">Go to Live Queue</Button>
          </Link>
        </>
      }
    >
      <div className="space-y-4">
        <div className="flex items-center gap-3 rounded-2xl bg-forest p-4 text-white">
          <CheckCircle2 className="h-7 w-7 shrink-0 text-lime" />
          <div>
            <div className="text-sm text-white/80">Your Queue Token</div>
            <div className="mt-1">
              <TokenPill token={booking.token_number} highlight size="lg" />
            </div>
          </div>
        </div>

        <div className="space-y-2.5 rounded-2xl border border-border bg-cream/60 p-4 text-sm">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 text-muted">
              <MapPin className="h-4 w-4 text-forest" /> Centre
            </span>
            <span className="font-semibold text-ink">{booking.centre_name}</span>
          </div>
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 text-muted">
              <Calendar className="h-4 w-4 text-forest" /> Date
            </span>
            <span className="font-semibold text-ink">{formatDate(booking.slot_date)}</span>
          </div>
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 text-muted">
              <Clock className="h-4 w-4 text-forest" /> Time Window
            </span>
            <span className="font-semibold text-ink">
              {formatTime(booking.slot_start_time)} – {formatTime(booking.slot_end_time)}
            </span>
          </div>
          <div className="flex items-center justify-between gap-2">
            <span className="text-muted">Status</span>
            <StatusBadge status={booking.status} />
          </div>
        </div>
      </div>
    </Modal>
  );
};

export default BookingConfirmation;
