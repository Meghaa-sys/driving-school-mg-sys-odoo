import logging
from django.db import DatabaseError, IntegrityError
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler
from rest_framework.pagination import PageNumberPagination

def exception_handler(exc, context):
    response = drf_handler(exc, context)
    if response is None:
        if isinstance(exc, DjangoValidationError):
            return failure('Invalid field value.', 400)
        if isinstance(exc, IntegrityError):
            return failure('Record conflict. Refresh and check your changes.', 409)
        logging.getLogger('firstgear').error('API failure in %s (%s)',
            type(context.get('view')).__name__, type(exc).__name__)
        if isinstance(exc, DatabaseError):
            return failure('Database unavailable. Please retry shortly.', 503)
        return failure('Unable to complete your request.', 500)
    if response is not None:
        detail = response.data
        message = str(detail.get('detail')) if isinstance(detail, dict) and 'detail' in detail else 'Validation failed.'
        response.data = {'success': False, 'message': message, 'errors': detail}
    return response

def failure(message, status):
    return Response({'success': False, 'message': message, 'errors': {}}, status=status)


class EnvelopeMixin:
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.method in ('POST', 'PUT', 'PATCH') and not isinstance(request.data, dict):
            from rest_framework.exceptions import ValidationError
            raise ValidationError('Expected a JSON object.')

    def finalize_response(self, request, response, *args, **kwargs):
        response['Cache-Control'] = 'private, no-store'
        if isinstance(response, Response) and response.status_code < 400 and response.status_code != 204:
            response.data = {'success': True, 'message': 'Success', 'data': response.data}
        return super().finalize_response(request, response, *args, **kwargs)
