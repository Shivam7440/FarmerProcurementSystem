from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

v1_patterns = [
    path('', include('core.urls')),
    path('auth/', include('accounts.urls')),
    path('farmers/', include('farmers.urls')),
    path('', include('procurement.urls')),
    path('', include('queue_management.urls')),
    path('payments/', include('payments.urls')),
    path('notifications/', include('notifications.urls')),
]

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/v1/', include(v1_patterns)),
]
