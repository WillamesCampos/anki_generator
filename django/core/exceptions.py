"""
Project base exception. Every custom exception (in any app) MUST inherit from
`AppError`, directly or indirectly, instead of raising plain
`ValueError`/`RuntimeError`/`Exception`.

This is not just style: any layer that needs to react to "one of our errors"
(a DRF exception handler, a structured log, a test) can `except AppError`
once, instead of keeping a scattered list of loose types.

`AppError` is abstract — instantiating it directly raises `TypeError`,
because every concrete subclass must implement `code`: a short, stable
identifier (e.g. `"card_not_found"`) that callers can consume without an
`isinstance` chain.

This module deliberately imports nothing from Django. It is pure Python
(`abc` + `Exception`), so both the domain layer (which must not depend on
anything external) and the infrastructure layer can inherit from it.
"""

from abc import ABC, abstractmethod


class AppError(Exception, ABC):
    def __init__(self, *args, **kwargs):
        # `ABC` alone does not block instantiation here: `BaseException.__new__`
        # is implemented in C and skips the `__abstractmethods__` check that
        # `object.__new__` normally performs — a known gotcha when combining
        # `Exception` with `ABC`. Without this guard, `AppError("x")` would be
        # instantiable even with an abstract `code`.
        if type(self) is AppError:
            raise TypeError("AppError is abstract — raise a concrete subclass.")
        super().__init__(*args, **kwargs)

    @property
    @abstractmethod
    def code(self) -> str:
        raise NotImplementedError
