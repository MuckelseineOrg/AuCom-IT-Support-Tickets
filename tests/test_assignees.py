"""Assignees derived from the role UPN lists (TEAM_USERS + ADMIN_USERS)
instead of a hardcoded name list."""
import dev
import auth


def test_upn_titlecase_full_name_from_local_part():
    assert auth._upn_titlecase("moritz.fleuter@aucom.com") == "Moritz Fleuter"


def test_upn_titlecase_single_segment_local_part():
    assert auth._upn_titlecase("backup@aucom.com") == "Backup"


def test_upn_titlecase_passes_through_non_upn():
    assert auth._upn_titlecase("lokal") == "lokal"
    assert auth._upn_titlecase("") == ""


def test_derive_assignees_full_names_sorted_and_upn_map():
    names, upn_by_name = auth._derive_assignees(
        {"moritz.fleuter@aucom.com", "jonathan.huerkamp@aucom.com"},
        auth._ASSIGNEE_FALLBACK)
    assert names == ["Jonathan Huerkamp", "Moritz Fleuter"]
    assert upn_by_name["moritz fleuter"] == "moritz.fleuter@aucom.com"
    assert upn_by_name["jonathan huerkamp"] == "jonathan.huerkamp@aucom.com"


def test_derive_assignees_falls_back_when_roles_empty():
    names, upn_by_name = auth._derive_assignees(set(), auth._ASSIGNEE_FALLBACK)
    assert names == auth._ASSIGNEE_FALLBACK
    assert upn_by_name == {}
