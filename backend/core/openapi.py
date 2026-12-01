from drf_spectacular.utils import OpenApiExample, inline_serializer
from rest_framework import serializers


def api_envelope(name, data_serializer=None, example=None):
    fields = {
        'success': serializers.BooleanField(default=True),
        'message': serializers.CharField(),
    }
    if data_serializer is not None:
        fields['data'] = data_serializer
    else:
        fields['data'] = serializers.DictField()
    return inline_serializer(name=name, fields=fields)


def error_example(name='ErrorExample', message='Validation failed.'):
    return OpenApiExample(
        name=name,
        value={'success': False, 'message': message, 'errors': {}},
        response_only=True,
        status_codes=['400', '401', '403', '404', '409'],
    )
