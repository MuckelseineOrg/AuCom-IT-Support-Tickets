"""Tests fuer den Kartenaufbau der Teams-Push-Benachrichtigung."""
import json

from scripts.notify_push import build_card

NORMAL = {
    "ref": "refs/heads/new-features-v2",
    "deleted": False,
    "forced": False,
    "compare": "https://github.com/Org/Repo/compare/aaa...bbb",
    "pusher": {"name": "Moritz"},
    "repository": {"full_name": "Org/AuCom-IT-Support-Tickets"},
    "commits": [
        {"id": "abcdef1234567", "message": "Login-Bug behoben\n\nMehr Details",
         "added": ["a.py"], "modified": ["dev.py"], "removed": []},
    ],
}


def test_build_card_contains_push_facts():
    payload = build_card(NORMAL)
    assert payload["type"] == "message"
    content = payload["attachments"][0]["content"]
    text = json.dumps(content, ensure_ascii=False)
    assert "new-features-v2" in text
    assert "Moritz" in text
    assert "Login-Bug behoben" in text
    assert "Mehr Details" not in text          # nur die erste Message-Zeile
    assert "dev.py" in text
    assert content["actions"][0]["url"] == NORMAL["compare"]


def test_build_card_none_without_commits():
    assert build_card({"ref": "refs/heads/x", "commits": []}) is None


def test_build_card_none_on_branch_delete():
    event = {"ref": "refs/heads/x", "deleted": True,
             "commits": [{"id": "1", "message": "m"}]}
    assert build_card(event) is None


def test_build_card_marks_force_push():
    payload = build_card(dict(NORMAL, forced=True))
    title = payload["attachments"][0]["content"]["body"][0]["text"]
    assert "Force-Push" in title


def test_build_card_truncates_commits_and_files():
    commits = [{"id": "{:07d}".format(i), "message": "c{}".format(i),
                "added": [], "modified": ["f{}.py".format(i)], "removed": []}
               for i in range(15)]
    payload = build_card(dict(NORMAL, commits=commits))
    text = json.dumps(payload, ensure_ascii=False)
    assert "und 5 weitere" in text   # 15 Commits - 10
    assert "und 7 weitere" in text   # 15 Dateien - 8


def test_build_card_without_compare_has_no_action():
    event = dict(NORMAL)
    event.pop("compare")
    content = build_card(event)["attachments"][0]["content"]
    assert "actions" not in content
