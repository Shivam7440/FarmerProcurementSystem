from rest_framework import status
from rest_framework.response import Response


def success_response(message='Success.', data=None, status_code=status.HTTP_200_OK):
    return Response(
        {
            'success': True,
            'message': message,
            'data': data if data is not None else {},
        },
        status=status_code,
    )


def error_response(message='An error occurred.', status_code=status.HTTP_400_BAD_REQUEST, errors=None):
    return Response(
        {
            'success': False,
            'message': message,
            'errors': errors or {},
        },
        status=status_code,
    )
