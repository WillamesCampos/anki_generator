"""
Domain validation exceptions. Every invariant violation in
entities/value objects (`Card`, `Deck`, `Category`, `CardReview`,
`Word`, `Translation`, `AudioPath`, `GenerationSession`) raises
`DomainValidationError` instead of a plain `ValueError` — callers know it
is "one of our validation errors" via `except DomainValidationError`
(which in turn is an `except AppError`, see core/exceptions.py).
"""

from core.exceptions import AppError


class DomainValidationError(AppError):
    code = "domain_validation_error"
