from rest_framework.permissions import BasePermission

from core.constants import Roles
from core.exceptions import PermissionDeniedException


class IsAuthenticatedUser(BasePermission):
    message = 'Authentication is required to access this resource.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_active)


class RoleRequiredPermission(IsAuthenticatedUser):
    allowed_roles = []
    message = 'You do not have permission to perform this action.'

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role in self.allowed_roles


class IsFarmer(RoleRequiredPermission):
    allowed_roles = [Roles.FARMER]
    message = 'This action is available to farmers only.'


class IsStaff(RoleRequiredPermission):
    allowed_roles = [Roles.STAFF]
    message = 'This action is available to procurement staff only.'


class IsAdmin(RoleRequiredPermission):
    allowed_roles = [Roles.ADMIN]
    message = 'This action is available to administrators only.'


class IsStaffOrAdmin(RoleRequiredPermission):
    allowed_roles = [Roles.STAFF, Roles.ADMIN]
    message = 'This action is available to staff and administrators only.'


def get_assigned_centre_ids(user):
    if user.role == Roles.ADMIN:
        return None
    if user.role == Roles.STAFF and hasattr(user, 'staff_profile'):
        return list(user.staff_profile.assigned_centres.values_list('id', flat=True))
    return []


def ensure_centre_access(user, centre_id):
    if user.role == Roles.ADMIN:
        return
    if user.role != Roles.STAFF:
        raise PermissionDeniedException('You do not have permission to manage this centre.')
    assigned_ids = get_assigned_centre_ids(user)
    if int(centre_id) not in assigned_ids:
        raise PermissionDeniedException('You are not assigned to this procurement centre.')
