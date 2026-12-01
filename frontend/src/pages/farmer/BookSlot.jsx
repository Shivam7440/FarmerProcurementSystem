import { useCallback, useEffect, useState } from 'react';
import { Clock, MapPin, Phone } from 'lucide-react';

import BookingConfirmation from '../../components/bookings/BookingConfirmation';
import Card, { CardBody } from '../../components/common/Card';
import EmptyState from '../../components/common/EmptyState';
import ErrorState from '../../components/common/ErrorState';
import Input from '../../components/common/Input';
import Loader from '../../components/common/Loader';
import PageHeader from '../../components/common/PageHeader';
import Select from '../../components/common/Select';
import SlotAvailability from '../../components/slots/SlotAvailability';
import { useToast } from '../../context/ToastContext';
import { usePageTitle } from '../../hooks/usePageTitle';
import { getErrorMessage } from '../../services/api';
import { bookingService } from '../../services/bookingService';
import { centreService } from '../../services/centreService';
import { slotService } from '../../services/slotService';
import { formatTime } from '../../utils/formatters';

const BookSlot = () => {
  usePageTitle('Book a Slot');
  const toast = useToast();

  const [centres, setCentres] = useState([]);
  const [selectedCentreId, setSelectedCentreId] = useState('');
  const [selectedDate, setSelectedDate] = useState('');
  const [availability, setAvailability] = useState(null);

  const [isLoadingCentres, setIsLoadingCentres] = useState(true);
  const [isLoadingSlots, setIsLoadingSlots] = useState(false);
  const [error, setError] = useState('');
  const [bookingSlotId, setBookingSlotId] = useState(null);
  const [confirmedBooking, setConfirmedBooking] = useState(null);

  useEffect(() => {
    centreService
      .listActive()
      .then((list) => {
        setCentres(list);
        if (list.length > 0) setSelectedCentreId(String(list[0].id));
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setIsLoadingCentres(false));
  }, []);

  const loadSlots = useCallback(async (centreId, date) => {
    if (!centreId) {
      setAvailability(null);
      return;
    }
    setIsLoadingSlots(true);
    setError('');
    try {
      const result = await slotService.getAvailable(centreId, date || undefined);
      setAvailability(result);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoadingSlots(false);
    }
  }, []);

  useEffect(() => {
    loadSlots(selectedCentreId, selectedDate);
  }, [selectedCentreId, selectedDate, loadSlots]);

  const handleBook = async (slot) => {
    setBookingSlotId(slot.id);
    try {
      const booking = await bookingService.create(slot.id);
      setConfirmedBooking(booking);
      toast.success(`Slot booked! Token: ${booking.token_number}`);
      loadSlots(selectedCentreId, selectedDate);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBookingSlotId(null);
    }
  };

  const selectedCentre = centres.find((c) => String(c.id) === String(selectedCentreId));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Book a Procurement Slot"
        subtitle="Browse Punjab procurement centres and reserve an available time window"
      />

      <Card>
        <CardBody className="space-y-4">
          {isLoadingCentres ? (
            <Loader message="Loading procurement centres..." fullPage={false} />
          ) : centres.length === 0 ? (
            <EmptyState
              title="No active centres"
              message="No procurement centres are open for booking right now."
            />
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <div className="md:col-span-2">
                <Select
                  label="Select Procurement Centre"
                  value={selectedCentreId}
                  onChange={(e) => setSelectedCentreId(e.target.value)}
                  options={centres.map((c) => ({
                    value: String(c.id),
                    label: `${c.name} (${c.code}) — ${c.location}`,
                  }))}
                />
              </div>
              <Input
                type="date"
                label="Filter Date (optional)"
                value={selectedDate}
                onChange={(e) => setSelectedDate(e.target.value)}
              />
            </div>
          )}

          {selectedCentre && (
            <div className="flex flex-wrap items-center gap-4 rounded-2xl border border-border bg-cream/70 px-4 py-3 text-sm text-ink">
              <span className="flex items-center gap-1.5">
                <MapPin className="h-4 w-4 text-forest" />
                {selectedCentre.address || selectedCentre.location}
              </span>
              <span className="flex items-center gap-1.5">
                <Clock className="h-4 w-4 text-forest" />
                Hours: {formatTime(selectedCentre.opening_time)} – {formatTime(selectedCentre.closing_time)}
              </span>
              <span className="flex items-center gap-1.5">
                <Phone className="h-4 w-4 text-forest" />
                {selectedCentre.contact_number}
              </span>
            </div>
          )}
        </CardBody>
      </Card>

      {error && <ErrorState message={error} onRetry={() => loadSlots(selectedCentreId, selectedDate)} />}

      {isLoadingSlots ? (
        <Loader message="Checking live slot availability..." fullPage={false} />
      ) : availability ? (
        <SlotAvailability
          dates={availability.dates}
          bookingSlotId={bookingSlotId}
          onBook={handleBook}
        />
      ) : null}

      <BookingConfirmation booking={confirmedBooking} onClose={() => setConfirmedBooking(null)} />
    </div>
  );
};

export default BookSlot;
