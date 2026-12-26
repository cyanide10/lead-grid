"""
Custom exception handlers for CRM API
"""

from functools import wraps
from http import HTTPStatus

from rest_framework import exceptions
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import PermissionDenied, ValidationError as DjangoValidationError
from django.http import Http404
from django.db import IntegrityError
import logging

logger = logging.getLogger(__name__)


class RequestError(exceptions.APIException):
    """
    Raise it in a view to answer a request with an error, titled with the name of
    its status: {"error": "Not Found", "details": details}
    """
    
    def __init__(self, status_code, details):
        super().__init__(details)
        self.status_code = status_code
        self.details = details


def custom_exception_handler(exc, context):
    """
    Custom exception handler for DRF
    
    Provides consistent error response format:
    {
        "error": "Error message",
        "details": {...},
        "status_code": 400
    }
    """
    # Call REST framework's default exception handler first
    response = exception_handler(exc, context)
    
    if isinstance(exc, RequestError):
        data = {'error': HTTPStatus(exc.status_code).phrase, 'details': exc.details}
        return Response(data, status=exc.status_code)
    
    # Handle Django ValidationError
    if isinstance(exc, DjangoValidationError):
        data = {
            'error': 'Validation Error',
            'details': exc.message_dict if hasattr(exc, 'message_dict') else str(exc),
            'status_code': status.HTTP_400_BAD_REQUEST
        }
        return Response(data, status=status.HTTP_400_BAD_REQUEST)
    
    # Handle 404 errors
    if isinstance(exc, Http404):
        data = {
            'error': 'Not Found',
            'details': str(exc),
            'status_code': status.HTTP_404_NOT_FOUND
        }
        return Response(data, status=status.HTTP_404_NOT_FOUND)
    
    # Handle IntegrityError (database constraints)
    if isinstance(exc, IntegrityError):
        data = {
            'error': 'Database Integrity Error',
            'details': 'A database constraint was violated. This may be due to duplicate data or invalid foreign key references.',
            'status_code': status.HTTP_400_BAD_REQUEST
        }
        logger.error(f"IntegrityError: {str(exc)}")
        return Response(data, status=status.HTTP_400_BAD_REQUEST)
    
    # If response is available, format it consistently
    if response is not None:
        # A ValidationError with only a text has a list
        detail = response.data.get('detail', 'An error occurred') if isinstance(response.data, dict) else 'An error occurred'
        custom_response_data = {
            'error': detail,
            'details': response.data,
            'status_code': response.status_code
        }
        response.data = custom_response_data
        
        # Log error for debugging with full details
        logger.error(
            f"API Error: {custom_response_data['error']} - "
            f"Status: {response.status_code} - "
            f"View: {context.get('view', 'Unknown')} - "
            f"Full Details: {response.data}"
        )
    
    return response


def handle_unexpected_errors(error='Internal Server Error', details='{e}'):
    """
    Decorator for views: answer an unexpected error with JSON instead of Django's HTML page.

    Errors that tell the client something, like 'not found' or 'permission
    denied', are left to custom_exception_handler.

    Args:
        error, details: The fields of the response, which has status 500.
            '{e}' stands for the error message. Pass None to leave out the details.

    Usage:
        @action(detail=True, methods=['post'])
        @handle_unexpected_errors()
        def complete(self, request, pk=None):
    """
    def decorate(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            try:
                return view(*args, **kwargs)
            except (exceptions.APIException, Http404, PermissionDenied):
                raise
            except Exception as e:
                logger.error(f"{view.__qualname__} failed: {e}", exc_info=True)
                body = {'error': error.format(e=e)}
                if details is not None:
                    body['details'] = details.format(e=e)
                return Response(body, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return wrapper
    return decorate


class APIException(Exception):
    """
    Base exception for API errors
    """
    default_message = 'An error occurred'
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    
    def __init__(self, message=None, status_code=None):
        self.message = message or self.default_message
        if status_code:
            self.status_code = status_code
        super().__init__(self.message)


class ValidationException(APIException):
    """Exception for validation errors"""
    default_message = 'Validation failed'
    status_code = status.HTTP_400_BAD_REQUEST


class AuthenticationException(APIException):
    """Exception for authentication errors"""
    default_message = 'Authentication failed'
    status_code = status.HTTP_401_UNAUTHORIZED


class PermissionException(APIException):
    """Exception for permission errors"""
    default_message = 'Permission denied'
    status_code = status.HTTP_403_FORBIDDEN


class NotFoundException(APIException):
    """Exception for not found errors"""
    default_message = 'Resource not found'
    status_code = status.HTTP_404_NOT_FOUND


class ConflictException(APIException):
    """Exception for conflict errors"""
    default_message = 'Resource conflict'
    status_code = status.HTTP_409_CONFLICT
