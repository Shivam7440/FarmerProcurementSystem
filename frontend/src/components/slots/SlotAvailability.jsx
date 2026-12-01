import { Calendar, Clock, Users } from 'lucide-react';
import Button from '../common/Button';
import EmptyState from '../common/EmptyState';
import StatusBadge from '../common/StatusBadge';
import { formatDate, formatTime } from '../../utils/formatters';

const SlotAvailability = ({ dates = [], bookingSlotId, onBook }) => {
  if (!dates.length) {
    return (
      <EmptyState
        icon={Calendar}
        title="No upcoming slots available"
        message="This centre has no open upcoming slots right now. Please select another centre or date."
      />
    );
  }

  return (
    <div className="space-y-6">
      {dates.map((group) => (
        <div key={group.date} className="space-y-3">
          <h3 className="flex items-center gap-2 text-base font-bold text-ink">
            <Calendar className="h-4 w-4 text-forest" />
            {formatDate(group.date)}
          </h3>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
            {group.slots.map((slot) => {
              const isFull = slot.is_full || slot.available_count <= 0;
              return (
                <div
                  key={slot.id}
                  className="flex flex-col justify-between rounded-2xl border border-border bg-surface p-5 transition-colors hover:border-forest/40"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-1.5 text-base font-bold text-ink">
                        <Clock className="h-4 w-4 text-forest" />
                        {formatTime(slot.start_time)} – {formatTime(slot.end_time)}
                      </span>
                      <StatusBadge status={isFull ? 'full' : 'active'} />
                    </div>
                    <div className="mt-3 flex items-center gap-2 text-sm text-muted">
                      <Users className="h-4 w-4 text-forest" />
                      <span>
                        Available:{' '}
                        <strong className="text-ink">
                          {slot.available_count}/{slot.max_farmers}
                        </strong>
                      </span>
                    </div>
                  </div>
                  <div className="mt-4">
                    <Button
                      variant={isFull ? 'secondary' : 'primary'}
                      disabled={isFull}
                      isLoading={bookingSlotId === slot.id}
                      onClick={() => onBook(slot)}
                      className="w-full"
                    >
                      {isFull ? 'Slot Full' : 'Book This Slot'}
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
};

export default SlotAvailability;
