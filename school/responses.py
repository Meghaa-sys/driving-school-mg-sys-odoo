from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler
from rest_framework.pagination import PageNumberPagination

def exception_handler(exc, context):
    response = drf_handler(exc, context)
    if response is not None:
        detail = response.data
        message = str(detail.get('detail')) if isinstance(detail, dict) and 'detail' in detail else 'Validation failed.'
        response.data = {'success': False, 'message': message, 'errors': detail}
    return response

class EnvelopeMixin:
    def finalize_response(self, request, response, *args, **kwargs):
        response['Cache-Control'] = 'private, no-store'
        if isinstance(response, Response) and response.status_code < 400 and response.status_code != 204:
            response.data = {'success': True, 'message': 'Success', 'data': response.data}
        return super().finalize_response(request, response, *args, **kwargs)
