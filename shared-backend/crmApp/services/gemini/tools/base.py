"""
Building blocks for the assistant's tools.

A tool is a ToolSet method marked with @tool. The decorator holds everything
Gemini is told about the tool, so its description, parameters, permission and
code stay together:

    class CustomerTools(ToolSet):
        @tool(
            "Delete a customer from the CRM",
            permission='customer:delete',
            customer_id=integer("Customer ID to delete"),
        )
        def delete_customer(self, customer_id: int):
            ...
"""

import inspect
from functools import wraps
from typing import Any, Awaitable, Callable, Dict, List, Optional

from asgiref.sync import sync_to_async
from google.genai import types


def string(description: str) -> types.Schema:
    return types.Schema(type=types.Type.STRING, description=description)


def integer(description: str) -> types.Schema:
    return types.Schema(type=types.Type.INTEGER, description=description)


def number(description: str) -> types.Schema:
    return types.Schema(type=types.Type.NUMBER, description=description)


def boolean(description: str) -> types.Schema:
    return types.Schema(type=types.Type.BOOLEAN, description=description)


def integer_list(description: str) -> types.Schema:
    return types.Schema(
        type=types.Type.ARRAY,
        items=types.Schema(type=types.Type.INTEGER),
        description=description,
    )


def tool(description: str, /, *, permission: Optional[str] = None, **parameters: types.Schema):
    """
    Let Gemini call a ToolSet method.

    Args:
        description: What Gemini is told the tool does.
        permission: The 'resource:action' the user needs. Without it, every user can call the tool.
        parameters: A schema for each parameter of the method. Those without a
            default value are declared as required.
    """
    def decorate(method):
        _self, *arguments = inspect.signature(method).parameters.values()
        if [argument.name for argument in arguments] != list(parameters):
            raise TypeError(f"{method.__qualname__}: the declared parameters don't match its signature")

        # The chat is async and the ORM is not, so tools run in a worker thread.
        # Not the thread-sensitive one: waiting for it can deadlock.
        run_in_thread = sync_to_async(method, thread_sensitive=False)

        @wraps(method)
        async def handler(self, *args, **kwargs):
            if permission:
                denied = self.permission_error(*permission.split(':'))
                if denied:
                    return denied
            return await run_in_thread(self, *args, **kwargs)

        handler.declaration = types.FunctionDeclaration(
            name=method.__name__,
            description=description,
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties=parameters,
                required=[a.name for a in arguments if a.default is a.empty] or None,
            ),
        )
        return handler

    return decorate


class ToolSet:
    """The tools for one area of the CRM, bound to the user who is chatting."""

    def __init__(self, user_context: Dict[str, Any]):
        self.user_context = user_context
        self.org_id = user_context.get('organization_id')
        self.role = user_context.get('role')

    @classmethod
    def declarations(cls) -> List[types.FunctionDeclaration]:
        return [member.declaration for member in vars(cls).values() if hasattr(member, 'declaration')]

    def handlers(self) -> Dict[str, Callable[..., Awaitable[Any]]]:
        return {declaration.name: getattr(self, declaration.name) for declaration in self.declarations()}

    def permission_error(self, resource: str, action: str) -> Optional[Dict[str, str]]:
        """Return an error for Gemini if the user may not do this, or None if they may."""
        if self.user_context.get('is_superuser') or self.user_context.get('is_staff'):
            return None

        # Vendors can do everything in their organization, except create issues
        if self.role == 'vendor':
            if (resource, action) == ('issue', 'create'):
                return {"error": "Permission denied: Vendors cannot create issues. Only customers can create issues."}
            return None

        # Employees can read everything. The rest needs an explicit permission.
        if self.role == 'employee':
            if action == 'read':
                return None
            if (resource, action) == ('issue', 'create'):
                return {"error": "Permission denied: Only customers can create issues. Employees can view and manage existing issues."}
            permissions = self.user_context.get('permissions', [])
            if f"{resource}:{action}" in permissions or f"{resource}:*" in permissions:
                return None
            return {"error": f"Permission denied: Employees cannot {action} {resource} records without explicit permission"}

        # Customers can create issues, and read their own records (the tools restrict which ones)
        if self.role == 'customer':
            if resource == 'issue' and action in ('create', 'read'):
                return None
            if resource in ('customer', 'order', 'payment', 'vendor') and action == 'read':
                return None
            return {"error": f"Permission denied: Customers cannot {action} {resource} records"}

        return {"error": f"Permission denied: Role '{self.role}' cannot {action} {resource}"}
