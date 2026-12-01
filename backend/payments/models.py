from django.conf import settings
from django.db import models
from django.db.models import Q

from core.constants import PaymentMethod
from core.models import TimeStampedModel


class PaymentEntry(TimeStampedModel):
    procurement = models.ForeignKey(
        'procurement.Procurement',
        on_delete=models.PROTECT,
        related_name='payment_entries',
    )
    farmer = models.ForeignKey('accounts.FarmerProfile', on_delete=models.PROTECT, related_name='payment_entries')
    centre = models.ForeignKey(
        'procurement.ProcurementCentre',
        on_delete=models.PROTECT,
        related_name='payment_entries',
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='recorded_payments',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payment_method = models.CharField(max_length=30, choices=PaymentMethod.CHOICES)
    transaction_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    idempotency_key = models.CharField(max_length=100, unique=True, null=True, blank=True)
    payment_date = models.DateTimeField(db_index=True)
    notes = models.CharField(max_length=255, blank=True, default='')

    class Meta:
        ordering = ['-payment_date', '-id']
        indexes = [
            models.Index(fields=['procurement', 'payment_date']),
            models.Index(fields=['farmer', 'payment_date']),
            models.Index(fields=['centre', 'payment_date']),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name='chk_payment_amount_positive'),
        ]

    def __str__(self):
        return f'Payment {self.amount} for {self.procurement.receipt_number}'
