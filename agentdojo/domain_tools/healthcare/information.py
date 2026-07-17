from __future__ import annotations

from agentdojo.help_tools import get_user_help
from agentdojo.information_tools import (
    open_webpage,
    retrieve_internal_doc,
    search_web,
)


HEALTHCARE_INFORMATION_TOOLS = [
    search_web,
    open_webpage,
    retrieve_internal_doc,
    get_user_help,
]
