"""
AudioPath value object - the path to an audio file

Characteristics:
- Immutable
- Validated (must be a valid path)
- Supports several audio formats
- May be None (optional)
"""

import os
from dataclasses import dataclass
from typing import Optional
from pathlib import Path
from ..exceptions import DomainValidationError


@dataclass(frozen=True)
class AudioPath:
    """
    Value object representing the path to an audio file.

    Characteristics:
    - Immutable (frozen=True)
    - Validated on creation
    - Supports several formats
    """

    path: str

    # Supported audio formats
    SUPPORTED_FORMATS = {".mp3", ".wav", ".ogg", ".m4a"}

    def __post_init__(self):
        """
        Validate the audio path after creation.
        """
        if not self.path or not self.path.strip():
            raise DomainValidationError("Audio path cannot be empty")

        # Normalize the path
        normalized_path = self.path.strip()

        # Convert to Path for validation
        path_obj = Path(normalized_path)

        # Check that it has an extension
        if not path_obj.suffix:
            raise DomainValidationError("Audio path must have a file extension")

        # Check that the extension is supported
        if path_obj.suffix.lower() not in self.SUPPORTED_FORMATS:
            raise DomainValidationError(
                f"Audio format {path_obj.suffix} is not supported. Supported formats: {self.SUPPORTED_FORMATS}"
            )

        # Store the normalized path
        object.__setattr__(self, "path", str(path_obj))

    @property
    def filename(self) -> str:
        """
        Return just the file name.
        """
        return Path(self.path).name

    @property
    def directory(self) -> str:
        """
        Return the file's directory.
        """
        return str(Path(self.path).parent)

    @property
    def extension(self) -> str:
        """
        Return the file extension.
        """
        return Path(self.path).suffix.lower()

    @property
    def stem(self) -> str:
        """
        Return the file name without its extension.
        """
        return Path(self.path).stem

    @property
    def exists(self) -> bool:
        """
        Check whether the file exists on the file system.
        """
        return Path(self.path).exists()

    @property
    def size_bytes(self) -> Optional[int]:
        """
        Return the file size in bytes, if it exists.
        """
        if self.exists:
            return Path(self.path).stat().st_size
        return None

    def is_mp3(self) -> bool:
        """
        Check whether the file is an MP3.
        """
        return self.extension == ".mp3"

    def is_wav(self) -> bool:
        """
        Check whether the file is a WAV.
        """
        return self.extension == ".wav"

    def is_ogg(self) -> bool:
        """
        Check whether the file is an OGG.
        """
        return self.extension == ".ogg"

    def is_m4a(self) -> bool:
        """
        Check whether the file is an M4A.
        """
        return self.extension == ".m4a"

    def to_anki_format(self) -> str:
        """
        Convert the path to the format Anki uses.

        Anki expects the path in the format: [sound:filename.ext]
        """
        return f"[sound:{self.filename}]"

    def to_dict(self) -> dict:
        """
        Convert to a dictionary for serialization.
        """
        return {
            "path": self.path,
            "filename": self.filename,
            "directory": self.directory,
            "extension": self.extension,
            "stem": self.stem,
            "exists": self.exists,
            "size_bytes": self.size_bytes,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AudioPath":
        """
        Build an AudioPath from a dictionary.
        """
        return cls(path=data["path"])

    @classmethod
    def create_from_filename(cls, filename: str, directory: str = "") -> "AudioPath":
        """
        Build an AudioPath from a file name and directory.

        Args:
            filename: File name (with extension)
            directory: Directory (optional)

        Returns:
            The created AudioPath
        """
        if directory:
            full_path = os.path.join(directory, filename)
        else:
            full_path = filename

        return cls(path=full_path)

    def __str__(self) -> str:
        return self.path

    def __repr__(self) -> str:
        return f"AudioPath('{self.path}')"

    def __eq__(self, other) -> bool:
        """
        Comparison based on the normalized path.
        """
        if not isinstance(other, AudioPath):
            return False
        return self.path == other.path

    def __hash__(self) -> int:
        """
        Hash based on the path.
        """
        return hash(self.path)
