from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from core.constants import PaymentStatus
from core.models import TimeStampedModel


class ProcurementCentre(TimeStampedModel):
    code = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=150, unique=True)
    location = models.CharField(max_length=255)
    address = models.TextField(blank=True, default='')
    district = models.CharField(max_length=120, db_index=True, default='')
    contact_number = models.CharField(max_length=20)
    opening_time = models.TimeField(default='08:00')
    closing_time = models.TimeField(default='18:00')
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.code})'


class Slot(TimeStampedModel):
    centre = models.ForeignKey(ProcurementCentre, on_delete=models.PROTECT, related_name='slots')
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    max_farmers = models.PositiveIntegerField()
    booked_count = models.PositiveIntegerField(default=0)
    next_token_seq = models.PositiveIntegerField(default=0)
    max_concurrent_serving = models.PositiveIntegerField(default=1)
    current_token = models.CharField(max_length=32, blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ['date', 'start_time', 'id']
        indexes = [
            models.Index(fields=['centre', 'date']),
            models.Index(fields=['date', 'is_active']),
        ]
        constraints = [
            models.UniqueConstraint(fields=['centre', 'date', 'start_time'], name='uq_slot_centre_date_start'),
            models.CheckConstraint(condition=Q(booked_count__lte=F('max_farmers')), name='chk_slot_capacity'),
            models.CheckConstraint(condition=Q(end_time__gt=F('start_time')), name='chk_slot_time_order'),
        ]

    @property
    def available_count(self):
        return max(0, self.max_farmers - self.booked_count)

    @property
    def is_full(self):
        return self.booked_count >= self.max_farmers

    def __str__(self):
        return f'{self.centre.code} {self.date} {self.start_time}-{self.end_time}'


class CropPrice(TimeStampedModel):
    crop_name = models.CharField(max_length=80, db_index=True)
    unit = models.CharField(max_length=30, default='Quintal')
    price_per_unit = models.DecimalField(max_digits=10, decimal_places=2)
    effective_from = models.DateField(db_index=True)
    notes = models.CharField(max_length=255, blank=True, default='')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='crop_prices',
    )

    class Meta:
        ordering = ['crop_name', '-effective_from', '-id']
        constraints = [
            models.UniqueConstraint(fields=['crop_name', 'unit', 'effective_from'], name='uq_crop_unit_effective'),
            models.CheckConstraint(condition=Q(price_per_unit__gt=0), name='chk_crop_price_positive'),
        ]

    def __str__(self):
        return f'{self.crop_name} ({self.unit}): {self.price_per_unit} from {self.effective_from}'


class Procurement(TimeStampedModel):
    receipt_number = models.CharField(max_length=40, unique=True)
    booking = models.OneToOneField(
        'queue_management.Booking',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='procurement',
    )
    is_walk_in = models.BooleanField(default=False)
    farmer = models.ForeignKey('accounts.FarmerProfile', on_delete=models.PROTECT, related_name='procurements')
    centre = models.ForeignKey(ProcurementCentre, on_delete=models.PROTECT, related_name='procurements')
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='recorded_procurements',
    )
    crop_name = models.CharField(max_length=80, db_index=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit = models.CharField(max_length=30, default='Quintal')
    reference_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    price_per_unit = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.CHOICES,
        default=PaymentStatus.PENDING,
        db_index=True,
    )
    quality_notes = models.TextField(blank=True, default='')
    procurement_date = models.DateField(db_index=True)

    class Meta:
        ordering = ['-procurement_date', '-created_at', '-id']
        indexes = [
            models.Index(fields=['centre', 'procurement_date']),
            models.Index(fields=['farmer', 'procurement_date']),
            models.Index(fields=['payment_status', 'procurement_date']),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name='chk_proc_quantity_positive'),
            models.CheckConstraint(condition=Q(price_per_unit__gt=0), name='chk_proc_price_positive'),
            models.CheckConstraint(condition=Q(total_amount__gt=0), name='chk_proc_total_positive'),
            models.CheckConstraint(condition=Q(paid_amount__gte=0), name='chk_proc_paid_non_negative'),
        ]

    @property
    def outstanding_amount(self):
        return max(Decimal('0.00'), self.total_amount - self.paid_amount)

    def __str__(self):
        return f'{self.receipt_number} - {self.crop_name} ({self.total_amount})'
