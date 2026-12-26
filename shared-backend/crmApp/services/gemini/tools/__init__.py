"""
The assistant's tools, one module per area of the CRM.

To add a tool, write a method with @tool in the right ToolSet (see base.py).
A new ToolSet also has to be added to TOOL_SETS.
"""

from typing import Any, Awaitable, Callable, Dict, List, Tuple

from google.genai import types

from .activities import ActivityTools
from .analytics import AnalyticsTools
from .customers import CustomerTools
from .deals import DealTools
from .employees import EmployeeTools
from .issues import IssueTools
from .leads import LeadTools
from .roles import RoleTools
from .vendors import VendorTools

# In the order Gemini sees them
TOOL_SETS = (
    CustomerTools,
    LeadTools,
    DealTools,
    IssueTools,
    AnalyticsTools,
    ActivityTools,
    VendorTools,
    EmployeeTools,
    RoleTools,
)


def create_tools(user_context: Dict[str, Any]) -> Tuple[List[types.Tool], Dict[str, Callable[..., Awaitable[Any]]]]:
    """Return the tools to declare to Gemini, and the function behind each tool name."""
    declarations = []
    handlers = {}
    for tool_set in TOOL_SETS:
        declarations += tool_set.declarations()
        handlers.update(tool_set(user_context).handlers())
    return [types.Tool(function_declarations=declarations)], handlers
