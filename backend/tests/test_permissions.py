from types import SimpleNamespace

from common.permissions.roles import HasAllowedRole


def test_role_permission_requires_authenticated_active_allowed_user():
    permission = HasAllowedRole()
    view = SimpleNamespace(allowed_roles=("admin",))
    user = SimpleNamespace(is_authenticated=True, is_active=True, role="admin")
    request = SimpleNamespace(user=user)
    assert permission.has_permission(request, view)
    user.role = "learner"
    assert not permission.has_permission(request, view)
    user.role = "admin"
    user.is_active = False
    assert not permission.has_permission(request, view)
    user.is_active = True
    user.is_authenticated = False
    assert not permission.has_permission(request, view)


def test_role_permission_denies_when_view_has_no_role_policy():
    user = SimpleNamespace(is_authenticated=True, is_active=True, role="admin")
    assert not HasAllowedRole().has_permission(SimpleNamespace(user=user), SimpleNamespace())
