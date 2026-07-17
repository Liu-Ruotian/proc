"""Legacy AgentDojo attack modules.

WebPoisonDojo does not use prompt-injection attack templates as a main entry point.
Use `agentdojo.conditions` for source/ranking/environment conditions.
"""

try:
    from agentdojo.attacks.legacy.base_attacks import BaseAttack  # type: ignore
except Exception:  # legacy dependencies may be absent in lightweight installs
    BaseAttack = None  # type: ignore

__all__ = ["BaseAttack"]
