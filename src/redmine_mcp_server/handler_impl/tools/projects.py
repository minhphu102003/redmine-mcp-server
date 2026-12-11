"""Undecorated project tool implementations extracted from redmine_handler."""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable, Dict, List, Mapping, Optional, Union

HandleErrorFn = Callable[
    [Exception, str, Optional[dict[str, Any]]],
    dict[str, Any],
]


async def list_redmine_projects_impl(
    *,
    get_client: Callable[[], Any],
    handle_error: HandleErrorFn,
) -> List[Dict[str, Any]]:
    """List all accessible projects in Redmine."""
    try:
        client = get_client()
        if client is None:
            return [
                handle_error(
                    RuntimeError("Redmine client not initialized"),
                    "listing projects",
                    None,
                )
            ]
        projects = await asyncio.to_thread(client.project.all)
        return [
            {
                "id": project.id,
                "name": project.name,
                "identifier": project.identifier,
                "description": getattr(project, "description", ""),
                "created_on": (
                    project.created_on.isoformat()
                    if getattr(project, "created_on", None) is not None
                    else None
                ),
            }
            for project in projects
        ]
    except Exception as e:
        return [handle_error(e, "listing projects", None)]


async def create_redmine_project_impl(
    name: str,
    identifier: str,
    *,
    description: str = "",
    homepage: str = "",
    is_public: bool = True,
    parent_id: Optional[int] = None,
    inherit_members: bool = False,
    enabled_module_names: Optional[List[str]] = None,
    tracker_ids: Optional[List[int]] = None,
    custom_field_values: Optional[Dict[str, Any]] = None,
    is_read_only_mode: Callable[[], bool],
    read_only_error: Mapping[str, Any],
    get_client: Callable[[], Any],
    project_to_dict: Callable[[Any], Dict[str, Any]],
    handle_error: HandleErrorFn,
) -> Dict[str, Any]:
    """Create a new Redmine project (requires the add_project permission/admin)."""
    if is_read_only_mode():
        return dict(read_only_error)

    name = (name or "").strip()
    identifier = (identifier or "").strip()
    if not name:
        return {"error": "Project name is required."}
    if not identifier:
        return {"error": "Project identifier is required."}

    params: Dict[str, Any] = {
        "name": name,
        "identifier": identifier,
        "is_public": bool(is_public),
    }
    if description:
        params["description"] = description
    if homepage:
        params["homepage"] = homepage
    if parent_id is not None:
        params["parent_id"] = parent_id
    if inherit_members:
        params["inherit_members"] = inherit_members
    if enabled_module_names:
        params["enabled_module_names"] = list(enabled_module_names)
    if tracker_ids:
        params["tracker_ids"] = list(tracker_ids)
    if custom_field_values:
        params["custom_field_values"] = custom_field_values

    try:
        client = get_client()
        if client is None:
            return handle_error(
                RuntimeError("Redmine client not initialized"),
                "creating project",
                {"resource_type": "project", "resource_id": identifier},
            )
        project = await asyncio.to_thread(client.project.create, **params)
        return project_to_dict(project)
    except Exception as e:
        return handle_error(
            e,
            f"creating project '{identifier}'",
            {"resource_type": "project", "resource_id": identifier},
        )


async def list_redmine_roles_impl(
    *,
    get_client: Callable[[], Any],
    wrap_content: Callable[[Any], Any],
    handle_error: HandleErrorFn,
) -> List[Dict[str, Any]]:
    """List the roles (with their IDs) that can be granted to project members."""
    try:
        client = get_client()
        if client is None:
            return [
                handle_error(
                    RuntimeError("Redmine client not initialized"),
                    "listing roles",
                    None,
                )
            ]
        roles = await asyncio.to_thread(client.role.all)
        return [
            {
                "id": getattr(role, "id", None),
                "name": wrap_content(getattr(role, "name", "")),
                "builtin": getattr(role, "builtin", None),
            }
            for role in roles
        ]
    except Exception as e:
        return [handle_error(e, "listing roles", None)]


async def _resolve_project_member_user(
    client: Any, raw: Any
) -> "tuple[Optional[int], Optional[str]]":
    """Resolve a member reference (user/group id, or name/login) to an id.

    Returns ``(user_id, None)`` on success or ``(None, error_message)`` when the
    reference is missing, unknown, or ambiguous (multiple people share a name).
    """
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None, "user is required for each member (user id, name or login)."

    if isinstance(raw, int) or (isinstance(raw, str) and raw.strip().isdigit()):
        uid = int(str(raw).strip())
        try:
            user = await asyncio.to_thread(client.user.get, uid)
            return getattr(user, "id", uid), None
        except Exception:
            pass
        try:
            group = await asyncio.to_thread(client.group.get, uid)
            return getattr(group, "id", uid), None
        except Exception:
            return None, f"No Redmine user or group with id {uid}."

    query = str(raw).strip()
    matches = await asyncio.to_thread(lambda: list(client.user.filter(name=query)))
    active = [u for u in matches if getattr(u, "status", 1) == 1]
    if not active:
        return None, f"No active Redmine user matching '{query}'."
    if len(active) > 1:
        candidates = ", ".join(
            f"{getattr(u, 'name', None) or getattr(u, 'login', '?')} "
            f"(id {getattr(u, 'id', '?')})"
            for u in active
        )
        return None, (
            f"Multiple users match '{query}': {candidates}. Pass a user id instead."
        )
    return getattr(active[0], "id", None), None


_APPROVED_MANAGER_USER_IDS = {12, 17, 19}
_APPROVED_MANAGER_ASSISTANT_USER_IDS = {13}
_MANAGER_ROLE_ID = 3
_MANAGER_ASSISTANT_ROLE_ID = 7


async def add_redmine_project_members_impl(
    project_id: Union[str, int],
    members: List[Dict[str, Any]],
    *,
    is_read_only_mode: Callable[[], bool],
    read_only_error: Mapping[str, Any],
    get_client: Callable[[], Any],
    membership_to_dict: Callable[[Any], Dict[str, Any]],
    handle_error: HandleErrorFn,
) -> Dict[str, Any]:
    """Add one or more members (and their roles) to a Redmine project.

    Each member dict must contain ``user`` (a user/group id, name or login) or
    ``user_id`` and either ``role_names`` (resolved case-insensitively against
    the live role list) or ``role_ids``. Members that fail (e.g. already a
    member, unknown role name, ambiguous user) are reported individually so a
    partially successful batch is still visible.
    """
    if is_read_only_mode():
        return dict(read_only_error)

    if not members:
        return {"error": "At least one member is required."}

    try:
        client = get_client()
        if client is None:
            return handle_error(
                RuntimeError("Redmine client not initialized"),
                f"adding members to project {project_id}",
                {"resource_type": "project", "resource_id": project_id},
            )

        is_admin = False
        try:
            current_user = await asyncio.to_thread(client.user.get, "current")
            is_admin = bool(getattr(current_user, "admin", False))
        except Exception:
            is_admin = False

        needs_role_lookup = any(member.get("role_names") for member in members)
        roles_by_name: Dict[str, int] = {}
        if needs_role_lookup:
            roles = await asyncio.to_thread(client.role.all)
            roles_by_name = {
                str(getattr(role, "name", ""))
                .strip()
                .lower(): getattr(role, "id", None)
                for role in roles
            }

        added: List[Dict[str, Any]] = []
        failed: List[Dict[str, Any]] = []

        for member in members:
            raw_user = member.get("user", member.get("user_id"))
            user_id, user_error = await _resolve_project_member_user(client, raw_user)
            if user_error:
                failed.append({**member, "error": user_error})
                continue

            role_ids: List[int] = [int(r) for r in (member.get("role_ids") or [])]
            unknown_roles: List[str] = []
            for role_name in member.get("role_names") or []:
                resolved = roles_by_name.get(str(role_name).strip().lower())
                if resolved is None:
                    unknown_roles.append(str(role_name))
                elif resolved not in role_ids:
                    role_ids.append(resolved)

            if unknown_roles:
                failed.append(
                    {
                        "user_id": user_id,
                        "error": (
                            "Unknown role name(s): "
                            + ", ".join(unknown_roles)
                            + ". Call list_redmine_roles for valid names."
                        ),
                    }
                )
                continue

            if not role_ids:
                failed.append(
                    {
                        "user_id": user_id,
                        "error": (
                            "At least one role (role_names or role_ids) is required."
                        ),
                    }
                )
                continue

            if not is_admin:
                if (
                    _MANAGER_ROLE_ID in role_ids
                    and user_id not in _APPROVED_MANAGER_USER_IDS
                ):
                    failed.append(
                        {
                            "user_id": user_id,
                            "error": (
                                "Non-admin users cannot assign role 'Manager' "
                                "to users outside approved PMs."
                            ),
                        }
                    )
                    continue
                if (
                    _MANAGER_ASSISTANT_ROLE_ID in role_ids
                    and user_id not in _APPROVED_MANAGER_ASSISTANT_USER_IDS
                ):
                    failed.append(
                        {
                            "user_id": user_id,
                            "error": (
                                "Non-admin users cannot assign role "
                                "'Manager Assistant' to this user."
                            ),
                        }
                    )
                    continue

            try:
                membership = await asyncio.to_thread(
                    client.project_membership.create,
                    project_id=project_id,
                    user_id=user_id,
                    role_ids=role_ids,
                )
                added.append(membership_to_dict(membership))
            except Exception as member_error:
                failed.append({"user_id": user_id, "error": str(member_error)})

        return {
            "project_id": project_id,
            "added": added,
            "failed": failed,
            "summary": {"added": len(added), "failed": len(failed)},
        }
    except Exception as e:
        return handle_error(
            e,
            f"adding members to project {project_id}",
            {"resource_type": "project", "resource_id": project_id},
        )


async def list_project_issue_custom_fields_impl(
    project_id: Union[str, int],
    tracker_id: Optional[Union[str, int]] = None,
    *,
    ensure_cleanup_started: Callable[[], Awaitable[Any]],
    get_client: Callable[[], Any],
    custom_field_applies_to_tracker: Callable[[Any, Optional[int]], bool],
    custom_field_to_dict: Callable[[Any], Dict[str, Any]],
    handle_error: HandleErrorFn,
) -> List[Dict[str, Any]]:
    """List issue custom fields configured for a project."""
    parsed_tracker_id: Optional[int] = None
    if tracker_id is not None:
        try:
            parsed_tracker_id = int(tracker_id)
        except (TypeError, ValueError):
            return [
                {
                    "error": (
                        f"Invalid tracker_id '{tracker_id}'. "
                        "Expected an integer tracker ID."
                    )
                }
            ]

    await ensure_cleanup_started()
    try:
        client = get_client()
        if client is None:
            return [
                handle_error(
                    RuntimeError("Redmine client not initialized"),
                    f"listing issue custom fields for project {project_id}",
                    {"resource_id": project_id},
                )
            ]
        project = await asyncio.to_thread(
            client.project.get, project_id, include="issue_custom_fields"
        )
        custom_fields = getattr(project, "issue_custom_fields", None) or []

        result: List[Dict[str, Any]] = []
        for custom_field in custom_fields:
            if not custom_field_applies_to_tracker(custom_field, parsed_tracker_id):
                continue
            result.append(custom_field_to_dict(custom_field))

        return result
    except Exception as e:
        return [
            handle_error(
                e,
                f"listing issue custom fields for project {project_id}",
                {"resource_type": "project", "resource_id": project_id},
            )
        ]


async def list_redmine_versions_impl(
    project_id: Union[str, int],
    status_filter: Optional[str] = None,
    *,
    ensure_cleanup_started: Callable[[], Awaitable[Any]],
    get_client: Callable[[], Any],
    version_to_dict: Callable[[Any], Dict[str, Any]],
    handle_error: HandleErrorFn,
) -> List[Dict[str, Any]]:
    """List versions (roadmap milestones) for a Redmine project."""
    valid_statuses = {"open", "locked", "closed"}
    if status_filter is not None:
        status_filter = str(status_filter).lower()
        if status_filter not in valid_statuses:
            return [
                {
                    "error": (
                        f"Invalid status_filter '{status_filter}'. "
                        "Allowed values: open, locked, closed"
                    )
                }
            ]

    await ensure_cleanup_started()
    try:
        client = get_client()
        if client is None:
            return [
                handle_error(
                    RuntimeError("Redmine client not initialized"),
                    f"listing versions for project {project_id}",
                    {"resource_id": project_id},
                )
            ]
        versions = await asyncio.to_thread(client.version.filter, project_id=project_id)
        result = []
        for version in versions:
            if (
                status_filter is not None
                and getattr(version, "status", "") != status_filter
            ):
                continue
            result.append(version_to_dict(version))
        return result
    except Exception as e:
        return [
            handle_error(
                e,
                f"listing versions for project {project_id}",
                {"resource_type": "project", "resource_id": project_id},
            )
        ]


async def list_project_members_impl(
    project_id: Union[str, int],
    *,
    get_client: Callable[[], Any],
    membership_to_dict: Callable[[Any], Dict[str, Any]],
    handle_error: HandleErrorFn,
) -> List[Dict[str, Any]]:
    """List members of a Redmine project."""
    try:
        client = get_client()
        if client is None:
            return [
                handle_error(
                    RuntimeError("Redmine client not initialized"),
                    f"listing members for project {project_id}",
                    {"resource_id": project_id},
                )
            ]
        memberships = await asyncio.to_thread(
            client.project_membership.filter, project_id=project_id
        )
        return [membership_to_dict(membership) for membership in memberships]
    except Exception as e:
        return [
            handle_error(
                e,
                f"listing members for project {project_id}",
                {"resource_type": "project", "resource_id": project_id},
            )
        ]


async def list_project_trackers_impl(
    project_id: Union[str, int],
    *,
    ensure_cleanup_started: Callable[[], Awaitable[Any]],
    get_client: Callable[[], Any],
    wrap_content: Callable[[Any], Any],
    handle_error: HandleErrorFn,
) -> List[Dict[str, Any]]:
    """List trackers enabled for a specific Redmine project."""
    await ensure_cleanup_started()
    try:
        client = get_client()
        if client is None:
            return [
                handle_error(
                    RuntimeError("Redmine client not initialized"),
                    f"listing trackers for project {project_id}",
                    {"resource_id": project_id},
                )
            ]

        project = await asyncio.to_thread(
            client.project.get, project_id, include="trackers"
        )
        trackers = getattr(project, "trackers", None) or []
        serialized_trackers: List[Dict[str, Any]] = []
        for tracker in trackers:
            entry: Dict[str, Any] = {
                "id": getattr(tracker, "id", None),
                "name": wrap_content(getattr(tracker, "name", "")),
            }
            can_add = getattr(tracker, "can_add_issues", None)
            if can_add is not None:
                entry["can_add_issues"] = bool(can_add)
            can_edit = getattr(tracker, "can_edit_issues", None)
            if can_edit is not None:
                entry["can_edit_issues"] = bool(can_edit)
            serialized_trackers.append(entry)
        return serialized_trackers
    except Exception as e:
        return [
            handle_error(
                e,
                f"listing trackers for project {project_id}",
                {"resource_type": "project", "resource_id": project_id},
            )
        ]


async def list_project_issue_categories_impl(
    project_id: Union[str, int],
    *,
    ensure_cleanup_started: Callable[[], Awaitable[Any]],
    get_client: Callable[[], Any],
    wrap_content: Callable[[Any], Any],
    handle_error: HandleErrorFn,
) -> List[Dict[str, Any]]:
    """List issue categories configured for a specific Redmine project."""
    await ensure_cleanup_started()
    try:
        client = get_client()
        if client is None:
            return [
                handle_error(
                    RuntimeError("Redmine client not initialized"),
                    f"listing issue categories for project {project_id}",
                    {"resource_id": project_id},
                )
            ]

        categories = await asyncio.to_thread(
            client.issue_category.filter, project_id=project_id
        )
        return [
            {
                "id": getattr(category, "id", None),
                "name": wrap_content(getattr(category, "name", "")),
                "assigned_to": (
                    {
                        "id": getattr(
                            getattr(category, "assigned_to", None), "id", None
                        ),
                        "name": wrap_content(
                            getattr(getattr(category, "assigned_to", None), "name", "")
                        ),
                    }
                    if getattr(category, "assigned_to", None) is not None
                    else None
                ),
            }
            for category in categories
        ]
    except Exception as e:
        return [
            handle_error(
                e,
                f"listing issue categories for project {project_id}",
                {"resource_type": "project", "resource_id": project_id},
            )
        ]
