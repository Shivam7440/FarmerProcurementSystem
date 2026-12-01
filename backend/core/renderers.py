from rest_framework.renderers import JSONRenderer


class StandardJSONRenderer(JSONRenderer):
    def render(self, data, accepted_media_type=None, renderer_context=None):
        if renderer_context is None:
            return super().render(data, accepted_media_type, renderer_context)

        response = renderer_context.get('response')
        if response is not None and response.status_code == 204:
            return b''

        if isinstance(data, dict) and 'success' in data and isinstance(data['success'], bool):
            return super().render(data, accepted_media_type, renderer_context)

        is_error = response is not None and response.status_code >= 400
        if is_error:
            envelope = {
                'success': False,
                'message': data.get('message', 'An error occurred.') if isinstance(data, dict) else 'An error occurred.',
                'errors': data if isinstance(data, dict) else {'non_field_errors': [str(data)]},
            }
        else:
            message = 'Success.'
            if isinstance(data, dict) and '_message' in data:
                data = dict(data)
                message = data.pop('_message')
            envelope = {
                'success': True,
                'message': message,
                'data': data if data is not None else {},
            }

        return super().render(envelope, accepted_media_type, renderer_context)
