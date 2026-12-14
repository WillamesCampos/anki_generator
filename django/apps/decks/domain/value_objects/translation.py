"""
Translation value object - a translation of the card content

Characteristics:
- Immutable
- Validated (cannot be empty)
- Normalized for comparisons
- Supports multiple comma-separated translations
"""

from dataclasses import dataclass
import re
from typing import List
from ..exceptions import DomainValidationError


@dataclass(frozen=True)
class Translation:
    """
    Value object representing a translation.

    Characteristics:
    - Immutable (frozen=True)
    - Validated on creation
    - Supports multiple translations
    """

    value: str

    def __post_init__(self):
        """
        Validate and normalize the translation after creation.
        """
        if not self.value or not self.value.strip():
            raise DomainValidationError("Translation cannot be empty")

        # Trim extra whitespace and normalize
        normalized_value = self.value.strip()

        # Collapse repeated whitespace
        normalized_value = re.sub(r"\s+", " ", normalized_value)

        # Store the normalized value
        object.__setattr__(self, "value", normalized_value)

    @property
    def normalized(self) -> str:
        """
        Return the normalized translation (lowercase, no extra whitespace).
        """
        return self.value.lower().strip()

    @property
    def translations_list(self) -> List[str]:
        """
        Return the individual translations as a list.
        Splits on commas and trims extra whitespace.
        """
        return [t.strip() for t in self.value.split(",") if t.strip()]

    @property
    def primary_translation(self) -> str:
        """
        Return the first (main) translation.
        """
        translations = self.translations_list
        return translations[0] if translations else self.value

    @property
    def alternative_translations(self) -> List[str]:
        """
        Return the alternative translations (excluding the main one).
        """
        translations = self.translations_list
        return translations[1:] if len(translations) > 1 else []

    @property
    def has_alternatives(self) -> bool:
        """
        Check whether there are alternative translations.
        """
        return len(self.translations_list) > 1

    @property
    def translation_count(self) -> int:
        """
        Return the number of available translations.
        """
        return len(self.translations_list)

    def contains_translation(self, search_term: str) -> bool:
        """
        Check whether any translation contains the search term.

        Args:
            search_term: Term to search for

        Returns:
            True if any translation contains the term
        """
        search_lower = search_term.lower().strip()
        return any(
            search_lower in translation.lower()
            for translation in self.translations_list
        )

    def to_dict(self) -> dict:
        """
        Convert to a dictionary for serialization.
        """
        return {
            "value": self.value,
            "normalized": self.normalized,
            "translations_list": self.translations_list,
            "primary_translation": self.primary_translation,
            "alternative_translations": self.alternative_translations,
            "translation_count": self.translation_count,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Translation":
        """
        Build a Translation from a dictionary.
        """
        return cls(value=data["value"])

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return f"Translation('{self.value}')"

    def __eq__(self, other) -> bool:
        """
        Comparison based on the normalized value.
        """
        if not isinstance(other, Translation):
            return False
        return self.normalized == other.normalized

    def __hash__(self) -> int:
        """
        Hash based on the normalized value.
        """
        return hash(self.normalized)
