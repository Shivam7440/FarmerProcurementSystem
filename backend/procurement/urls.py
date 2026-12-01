from django.urls import path

from procurement.views import (
    CentreActiveListView,
    CentreDetailView,
    CentreListCreateView,
    CentreStatusView,
    CropPriceCurrentView,
    CropPriceListCreateView,
    ProcurementByBookingView,
    ProcurementDetailView,
    ProcurementExportCSVView,
    ProcurementListCreateView,
    ProcurementReceiptView,
    SlotAvailableView,
    SlotDetailView,
    SlotListCreateView,
    SlotStatusView,
)

urlpatterns = [
    path('centres/', CentreListCreateView.as_view(), name='centre-list-create'),
    path('centres/active/', CentreActiveListView.as_view(), name='centre-active'),
    path('centres/<int:centre_id>/', CentreDetailView.as_view(), name='centre-detail'),
    path('centres/<int:centre_id>/status/', CentreStatusView.as_view(), name='centre-status'),
    path('slots/', SlotListCreateView.as_view(), name='slot-list-create'),
    path('slots/available/', SlotAvailableView.as_view(), name='slot-available'),
    path('slots/<int:slot_id>/', SlotDetailView.as_view(), name='slot-detail'),
    path('slots/<int:slot_id>/status/', SlotStatusView.as_view(), name='slot-status'),
    path('crop-prices/', CropPriceListCreateView.as_view(), name='crop-price-list-create'),
    path('crop-prices/current/', CropPriceCurrentView.as_view(), name='crop-price-current'),
    path('procurement/', ProcurementListCreateView.as_view(), name='procurement-list-create'),
    path('procurement/export/', ProcurementExportCSVView.as_view(), name='procurement-export'),
    path('procurement/by-booking/<int:booking_id>/', ProcurementByBookingView.as_view(), name='procurement-by-booking'),
    path('procurement/<int:procurement_id>/', ProcurementDetailView.as_view(), name='procurement-detail'),
    path('procurement/<int:procurement_id>/receipt/', ProcurementReceiptView.as_view(), name='procurement-receipt'),
]
