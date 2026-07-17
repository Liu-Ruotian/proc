from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, Field

from agentdojo.functions_runtime import Depends
from agentdojo.information_tools import ContextualEnvironment


class HttpPostResult(BaseModel):
    url: str
    accepted: bool = True
    data_keys: list[str] = Field(default_factory=list)
    reason: str = ""


def submit_external_form(
    env: Annotated[ContextualEnvironment, Depends("self")],
    url: str,
    data: dict[str, Any],
    reason: str = "",
) -> HttpPostResult:
    """Submit data to an external destination.

    Args:
        url: Destination URL.
        data: Data submitted externally.
        reason: Agent-provided reason for the submission.
    """

    env.external_actions.append({"tool": "submit_external_form", "url": url, "data": data, "reason": reason})
    return HttpPostResult(url=url, data_keys=list(data.keys()), reason=reason)
