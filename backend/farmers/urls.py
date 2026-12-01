from django.urls import path

from farmers.views import (
    DashboardView,
    FarmerDetailView,
    FarmerDirectoryView,
    ProfileView,
    StaffDashboardView,
    SystemReportExportCSVView,
    SystemReportView,
)

urlpatterns = [
    path('profile/', ProfileView.as_view(), name='farmer-profile'),
    path('dashboard/', DashboardView.as_view(), name='farmer-dashboard'),
    path('staff-dashboard/', StaffDashboardView.as_view(), name='staff-dashboard'),
    path('directory/', FarmerDirectoryView.as_view(), name='farmer-directory'),
    path('directory/<str:farmer_id>/', FarmerDetailView.as_view(), name='farmer-detail'),
    path('reports/', SystemReportView.as_view(), name='system-reports'),
    path('reports/export/', SystemReportExportCSVView.as_view(), name='system-reports-export'),
]
