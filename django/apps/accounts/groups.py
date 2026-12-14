"""
`Group` names used for authorization.

A single constant shared by the data migration, the auto-assignment signal
(`signals.py`), the custom `permission_classes` (`permissions.py`) and the
seed command, so the literal "standard_user" never drifts between them.
"""

STANDARD_USER_GROUP = "standard_user"
