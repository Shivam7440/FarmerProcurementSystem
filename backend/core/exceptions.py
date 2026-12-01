import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from pymongo.errors import DuplicateKeyError
from rest_framework import status
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied,
    Throttled,
)
from rest_framework.exceptions import (
    ValidationError as DRFValidationError,
)
from rest_framework.response import Response

logger = logging.getLogger(__name__)


class AppException(Exception):
    status_code = status.HTTP_400_BAD_REQUEST
    default_message = 'An error occurred.'

    def __init__(self, message=None, status_code=None, errors=None):
        self.message = message or self.default_message
        if status_code is not None:
            self.status_code = status_code
        self.errors = errors or {}
        super().__init__(self.message)


class ValidationException(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_message = 'Validation failed.'


class AuthenticationException(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_message = 'Authentication credentials were not valid.'


class PermissionDeniedException(AppException):
    status_code = status.HTTP_403_FORBIDDEN
    default_message = 'You do not have permission to perform this action.'


class NotFoundException(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    default_message = 'Resource not found.'


class ConflictException(AppException):
    status_code = status.HTTP_409_CONFLICT
    default_message = 'Resource conflict.'


def _normalize_errors(data):
    if isinstance(data, dict):
        normalized = {}
        for key, value in data.items():
            if key == 'detail':
                normalized['non_field_errors'] = [str(value)]
            elif isinstance(value, list):
                normalized[key] = [str(item) for item in value]
            elif isinstance(value, dict):
                normalized[key] = [str(value)]
            else:
                normalized[key] = [str(value)]
        return normalized
    if isinstance(data, list):
        return {'non_field_errors': [str(item) for item in data]}
    return {'non_field_errors': [str(data)]}


def _first_message(errors, fallback='An error occurred.'):
    if not errors:
        return fallback
    for messages in errors.values():
        if isinstance(messages, list) and messages:
            return str(messages[0])
    return fallback


def custom_exception_handler(exc, context):
    if isinstance(exc, AppException):
        return Response(
            {
                'success': False,
                'message': exc.message,
                'errors': exc.errors,
            },
            status=exc.status_code,
        )

    if isinstance(exc, DjangoValidationError):
        errors = _normalize_errors(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)
        return Response(
            {
                'success': False,
                'message': _first_message(errors, 'Validation failed.'),
                'errors': errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if isinstance(exc, DuplicateKeyError):
        logger.warning('MongoDB duplicate key error: %s', exc)
        return Response(
            {
                'success': False,
                'message': 'This operation conflicts with an existing record.',
                'errors': {'non_field_errors': ['Unique constraint violation.']},
            },
            status=status.HTTP_409_CONFLICT,
        )

    from rest_framework.views import exception_handler as drf_exception_handler

    response = drf_exception_handler(exc, context)
    if response is not None:
        if isinstance(exc, (NotAuthenticated, AuthenticationFailed)):
            status_code = status.HTTP_401_UNAUTHORIZED
        elif isinstance(exc, PermissionDenied):
            status_code = status.HTTP_403_FORBIDDEN
        elif isinstance(exc, Throttled):
            status_code = status.HTTP_429_TOO_MANY_REQUESTS
        elif isinstance(exc, DRFValidationError):
            status_code = status.HTTP_400_BAD_REQUEST
        else:
            status_code = response.status_code

        errors = _normalize_errors(response.data)
        message = _first_message(errors)
        if isinstance(exc, Throttled):
            message = f'Too many requests. Try again in {int(exc.wait or 60)} seconds.'
        return Response(
            {
                'success': False,
                'message': message,
                'errors': errors,
            },
            status=status_code,
        )

    logger.error('Unhandled exception: %s', exc, exc_info=True)
    return Response(
        {
            'success': False,
            'message': 'An internal server error occurred.',
            'errors': {},
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
