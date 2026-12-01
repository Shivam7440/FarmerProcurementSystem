from django.urls import path

from queue_management.views import (
    BookingCancelView,
    BookingCheckInView,
    BookingDetailView,
    BookingListCreateView,
    QueueCallNextView,
    QueueMarkNoShowView,
    QueueMarkServingView,
    QueueOpenCheckInView,
    QueueStatusView,
)

urlpatterns = [
    path('bookings/', BookingListCreateView.as_view(), name='booking-list-create'),
    path('bookings/<str:booking_id>/', BookingDetailView.as_view(), name='booking-detail'),
    path('bookings/<str:booking_id>/check-in/', BookingCheckInView.as_view(), name='booking-check-in'),
    path('bookings/<str:booking_id>/cancel/', BookingCancelView.as_view(), name='booking-cancel'),
    path('queue/status/', QueueStatusView.as_view(), name='queue-status'),
    path('queue/open-checkin/', QueueOpenCheckInView.as_view(), name='queue-open-checkin'),
    path('queue/call-next/', QueueCallNextView.as_view(), name='queue-call-next'),
    path('queue/<str:booking_id>/serve/', QueueMarkServingView.as_view(), name='queue-mark-serving'),
    path('queue/<str:booking_id>/no-show/', QueueMarkNoShowView.as_view(), name='queue-mark-no-show'),
]
