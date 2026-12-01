from django.db import models
from django.db.models import Q

from core.constants import BookingStatus
from core.models import TimeStampedModel


class Booking(TimeStampedModel):
    farmer = models.ForeignKey('accounts.FarmerProfile', on_delete=models.PROTECT, related_name='bookings')
    centre = models.ForeignKey('procurement.ProcurementCentre', on_delete=models.PROTECT, related_name='bookings')
    slot = models.ForeignKey('procurement.Slot', on_delete=models.PROTECT, related_name='bookings')
    booking_date = models.DateField(db_index=True)
    token_sequence = models.PositiveIntegerField()
    token_number = models.CharField(max_length=32)
    status = models.CharField(
        max_length=20,
        choices=BookingStatus.CHOICES,
        default=BookingStatus.CONFIRMED,
        db_index=True,
    )
    checked_in_at = models.DateTimeField(null=True, blank=True)
    called_at = models.DateTimeField(null=True, blank=True)
    serving_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    no_show_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=255, blank=True, default='')

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['slot', 'status', 'token_sequence']),
            models.Index(fields=['farmer', 'booking_date', 'status']),
            models.Index(fields=['centre', 'booking_date', 'status']),
        ]
        constraints = [
            models.UniqueConstraint(fields=['slot', 'token_sequence'], name='uq_booking_slot_seq'),
            models.UniqueConstraint(fields=['slot', 'token_number'], name='uq_booking_slot_token'),
            models.UniqueConstraint(
                fields=['farmer', 'slot'],
                condition=Q(status__in=BookingStatus.ACTIVE),
                name='uq_active_booking_farmer_slot',
            ),
        ]

    def __str__(self):
        return f'{self.token_number} ({self.status})'
