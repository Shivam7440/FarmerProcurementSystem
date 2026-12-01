from django.urls import path

from payments.views import (
    MyPaymentsView,
    PaymentDetailView,
    PaymentExportCSVView,
    PaymentListCreateView,
)

urlpatterns = [
    path('', PaymentListCreateView.as_view(), name='payment-list-create'),
    path('my/', MyPaymentsView.as_view(), name='payment-my'),
    path('export/', PaymentExportCSVView.as_view(), name='payment-export'),
    path('<str:payment_id>/', PaymentDetailView.as_view(), name='payment-detail'),
]
