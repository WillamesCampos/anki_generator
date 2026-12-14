"""
Word value object - an English word

Value objects differ from entities:
- They have no identity (they are defined by their value)
- They are immutable (cannot be changed)
- They are reusable across contexts
- They have specific validations

For Word:
- Must be a non-empty string
- Must contain only letters, spaces and hyphens
- Is normalized (trim, lowercase for comparisons)
"""

from dataclasses import dataclass
import re
from typing import Optional
from ..exceptions import DomainValidationError


@dataclass(frozen=True)  # frozen=True makes the object immutable
class Word:
    """
    Value object representing an English word.

    Characteristics:
    - Immutable (frozen=True)
    - Validated on creation
    - Normalized for comparisons
    """

    value: str

    def __post_init__(self):
        """
        Validate and normalize the word after creation.
        Since the object is frozen, we use object.__setattr__ to modify it.
        """
        if not self.value or not self.value.strip():
            raise DomainValidationError("Word cannot be empty")

        # Trim extra whitespace and normalize
        normalized_value = self.value.strip()

        # Check that it only contains letters, spaces and hyphens
        if not re.match(r"^[a-zA-Z\s\-]+$", normalized_value):
            raise DomainValidationError(
                "Word can only contain letters, spaces and hyphens"
            )

        # Collapse repeated whitespace
        normalized_value = re.sub(r"\s+", " ", normalized_value)

        # Store the normalized value
        object.__setattr__(self, "value", normalized_value)

    @property
    def normalized(self) -> str:
        """
        Return the normalized word (lowercase, no extra whitespace).
        """
        return self.value.lower().strip()

    @property
    def length(self) -> int:
        """
        Return the word length.
        """
        return len(self.value)

    @property
    def word_count(self) -> int:
        """
        Return the number of words (for phrases).
        """
        return len(self.value.split())

    def is_single_word(self) -> bool:
        """
        Check whether it is a single word (not a phrase).
        """
        return self.word_count == 1

    def is_phrase(self) -> bool:
        """
        Check whether it is a phrase (multiple words).
        """
        return self.word_count > 1

    def starts_with_vowel(self) -> bool:
        """
        Check whether the word starts with a vowel.
        Useful for grammar rules (a/an).
        """
        if not self.is_single_word():
            return False

        first_letter = self.value.lower()[0]
        return first_letter in "aeiou"

    def to_dict(self) -> dict:
        """
        Convert to a dictionary for serialization.
        """
        return {
            "value": self.value,
            "normalized": self.normalized,
            "length": self.length,
            "word_count": self.word_count,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Word":
        """
        Build a Word from a dictionary.
        """
        return cls(value=data["value"])

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return f"Word('{self.value}')"

    def __eq__(self, other) -> bool:
        """
        Comparison based on the normalized value.
        """
        if not isinstance(other, Word):
            return False
        return self.normalized == other.normalized

    def __hash__(self) -> int:
        """
        Hash based on the normalized value.
        """
        return hash(self.normalized)
