from django.urls import path

from accounts.views import (
    AdminStaffCentreAssignView,
    AdminStaffCreateView,
    AdminUserDetailView,
    AdminUserListView,
    AdminUserStatusView,
    ChangePasswordView,
    CurrentUserView,
    LoginView,
    LogoutView,
    RefreshTokenView,
    RegisterView,
    StaffLoginView,
)

urlpatterns = [
    path('register/', RegisterView.as_view(), name='auth-register'),
    path('login/', LoginView.as_view(), name='auth-login'),
    path('staff-login/', StaffLoginView.as_view(), name='auth-staff-login'),
    path('refresh/', RefreshTokenView.as_view(), name='auth-refresh'),
    path('logout/', LogoutView.as_view(), name='auth-logout'),
    path('me/', CurrentUserView.as_view(), name='auth-me'),
    path('change-password/', ChangePasswordView.as_view(), name='auth-change-password'),
    path('admin/users/', AdminUserListView.as_view(), name='admin-user-list'),
    path('admin/users/<int:user_id>/', AdminUserDetailView.as_view(), name='admin-user-detail'),
    path('admin/users/<int:user_id>/status/', AdminUserStatusView.as_view(), name='admin-user-status'),
    path('admin/staff/', AdminStaffCreateView.as_view(), name='admin-staff-create'),
    path('admin/staff/<int:user_id>/centres/', AdminStaffCentreAssignView.as_view(), name='admin-staff-centres'),
]
