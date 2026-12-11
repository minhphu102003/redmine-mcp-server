"""Serializer helpers split from serialization module."""

from typing import Any, Callable, Dict


def _project_to_dict(
    project: Any, wrap_content: Callable[[Any], Any]
) -> Dict[str, Any]:
    """Convert a Redmine project to a serializable dict.

    Defensive against the partial payload Redmine returns right after a
    project is created (e.g. no trackers/enabled_modules included).
    """
    parent = getattr(project, "parent", None)
    created_on = getattr(project, "created_on", None)

    return {
        "id": getattr(project, "id", None),
        "name": wrap_content(getattr(project, "name", "")),
        "identifier": wrap_content(getattr(project, "identifier", "")),
        "description": wrap_content(getattr(project, "description", "")),
        "homepage": getattr(project, "homepage", ""),
        "is_public": getattr(project, "is_public", None),
        "status": getattr(project, "status", None),
        "parent": (
            {
                "id": getattr(parent, "id", None),
                "name": wrap_content(getattr(parent, "name", "")),
            }
            if parent is not None
            else None
        ),
        "created_on": created_on.isoformat() if created_on is not None else None,
    }


def _membership_to_dict(membership: Any) -> Dict[str, Any]:
    """Convert a project membership to a serializable dict."""
    user = getattr(membership, "user", None)
    group = getattr(membership, "group", None)
    project = getattr(membership, "project", None)
    roles = getattr(membership, "roles", None) or []

    result: Dict[str, Any] = {
        "id": getattr(membership, "id", None),
    }

    # User or group (memberships can be for either)
    if user is not None:
        result["user"] = {
            "id": getattr(user, "id", None),
            "name": getattr(user, "name", ""),
        }
        result["group"] = None
    elif group is not None:
        result["user"] = None
        result["group"] = {
            "id": getattr(group, "id", None),
            "name": getattr(group, "name", ""),
        }
    else:
        result["user"] = None
        result["group"] = None

    # Project info
    if project is not None:
        result["project"] = {
            "id": getattr(project, "id", None),
            "name": getattr(project, "name", ""),
        }
    else:
        result["project"] = None

    # Roles
    result["roles"] = []
    try:
        for role in roles:
            if isinstance(role, dict):
                result["roles"].append(
                    {
                        "id": role.get("id"),
                        "name": role.get("name", ""),
                    }
                )
            else:
                result["roles"].append(
                    {
                        "id": getattr(role, "id", None),
                        "name": getattr(role, "name", ""),
                    }
                )
    except TypeError:
        pass  # roles not iterable

    return result
