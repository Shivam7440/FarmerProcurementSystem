from django.urls import path

from core.views import AuditLogListView, DatabaseHealthView, HealthView

urlpatterns = [
    path('health/', HealthView.as_view(), name='health-check'),
    path('db-health/', DatabaseHealthView.as_view(), name='db-health-check'),
    path('audit-logs/', AuditLogListView.as_view(), name='audit-log-list'),
]
