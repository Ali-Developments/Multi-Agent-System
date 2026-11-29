import inspect
from core.contracts import AgentInterface


class AgentRegistry:
    def __init__(self):
        self._agents: dict[str, AgentInterface] = {}

    def register(self, role: str, entrypoint: AgentInterface, *, replace=False):
        if role in self._agents and not replace:
            raise ValueError("Role already registered")
        for name in ("run", "stream"):
            fn = getattr(entrypoint, name, None)
            if not callable(fn) or list(inspect.signature(fn).parameters) != ["request", "services"]:
                raise TypeError(f"Invalid {name}(request, services) contract")
        if not inspect.iscoroutinefunction(entrypoint.run):
            raise TypeError("run must be async")
        self._agents[role] = entrypoint

    def get(self, role):
        if role not in self._agents:
            raise ValueError(f"Unsupported agent role: {role}")
        return self._agents[role]

    @property
    def roles(self):
        return tuple(self._agents)


def default_registry():
    from agents.client import entrypoint as client
    from agents.pm import entrypoint as pm
    from agents.senior import entrypoint as senior
    from agents.qa import entrypoint as qa
    registry = AgentRegistry()
    for role, entrypoint in (("client", client), ("pm", pm), ("senior", senior), ("qa", qa)):
        registry.register(role, entrypoint)
    return registry
