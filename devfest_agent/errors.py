"""Errors raised by path guards, policy, and the repair loop."""


class GuardError(ValueError):
    """A path or file-type check failed."""


class PolicyError(ValueError):
    """A patch failed the static safety policy."""


class ReviewError(RuntimeError):
    """The reviewer could not be reached or returned an unusable decision."""
