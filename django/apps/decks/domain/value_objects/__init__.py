"""
Domain Value Objects

Value objects represent important domain concepts that have no
identity of their own and are defined by their value.

Value object characteristics:
- Immutable (frozen=True)
- No identity (compared by value)
- Reusable
- Validated on creation
"""

from .word import Word
from .translation import Translation
from .audio_path import AudioPath

__all__ = ["Word", "Translation", "AudioPath"]
