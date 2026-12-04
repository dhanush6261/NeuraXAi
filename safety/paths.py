"""Path validation for tools that access local files."""

from pathlib import Path


class UnsafePath(ValueError):
    """Raised when a tool path is outside its configured roots."""


def allowed_path(value, roots):
    """Resolve *value* only when it is inside one of the approved roots.

    Parent traversal is rejected even if it would resolve back into an approved
    folder.  ``Path.resolve`` also makes symlink escapes visible before a tool
    receives the path.
    """
    if not isinstance(value, (str, Path)):
        raise UnsafePath("path must be a string or Path")
    raw = str(value)
    if raw.startswith(("\\\\", "//")):
        raise UnsafePath("UNC paths are not allowed")
    candidate = Path(raw)
    if ".." in candidate.parts:
        raise UnsafePath("parent traversal is not allowed")
    resolved = candidate.resolve(strict=False)
    approved_roots = [Path(root).resolve(strict=False) for root in roots]
    if not approved_roots:
        raise UnsafePath("no approved folders are configured")
    for root in approved_roots:
        try:
            resolved.relative_to(root)
            return resolved
        except ValueError:
            continue
    raise UnsafePath("path is outside the approved folders")
