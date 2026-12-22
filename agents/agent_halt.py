"""Dependency-free so offline pipelines can distinguish a stop from an outage."""


class AgentHalt(RuntimeError):
    """A stopped live stage must not be replaced with demo output."""
