"""Post a short Teams summary of a git push, run from GitHub Actions.

Reads the push event JSON GitHub writes to ``$GITHUB_EVENT_PATH``, builds an
Adaptive Card (same message envelope the app uses for ticket notifications) and
posts it to the webhook in ``$TEAMS_DEV_WEBHOOK_URL``. A missing URL or a
delivery failure is a no-op — a failed notification must never fail the
workflow. Uses only the standard library, so the job needs no pip install.
"""
import json
import os
import sys
import urllib.request

MAX_COMMITS = 10   # commit lines before collapsing into "… und N weitere"
MAX_FILES = 8      # file lines before collapsing into "… und N weitere"


def _branch(ref):
    """refs/heads/foo -> foo; anything else is returned unchanged."""
    prefix = "refs/heads/"
    return ref[len(prefix):] if ref.startswith(prefix) else ref


def _changed_files(commits):
    """Unique file paths touched across all commits, in first-seen order."""
    files, seen = [], set()
    for commit in commits:
        for key in ("added", "modified", "removed"):
            for path in commit.get(key) or []:
                if path not in seen:
                    seen.add(path)
                    files.append(path)
    return files


def build_card(event):
    """Build the Teams message payload for a push event, or None to skip.

    Returns None when the push carries no commits (branch deletion or a push
    that only moves a pointer) so the caller posts nothing.
    """
    commits = event.get("commits") or []
    if event.get("deleted") or not commits:
        return None

    branch = _branch(event.get("ref", ""))
    pusher = (event.get("pusher") or {}).get("name") or "Jemand"
    repo = (event.get("repository") or {}).get("full_name") or "?"
    compare = event.get("compare")

    title = "\U0001f527 {} hat auf {} gepusht".format(pusher, branch)
    if event.get("forced"):
        title += " ⚠️ Force-Push"

    commit_lines = []
    for commit in commits[:MAX_COMMITS]:
        sha = (commit.get("id") or "")[:7]
        message = (commit.get("message") or "").strip()
        first_line = message.splitlines()[0] if message else ""
        commit_lines.append("- `{}` {}".format(sha, first_line).rstrip())
    if len(commits) > MAX_COMMITS:
        commit_lines.append("- … und {} weitere".format(len(commits) - MAX_COMMITS))

    files = _changed_files(commits)
    file_lines = ["- {}".format(path) for path in files[:MAX_FILES]]
    if len(files) > MAX_FILES:
        file_lines.append("- … und {} weitere".format(len(files) - MAX_FILES))

    body = [
        {"type": "TextBlock", "text": title, "weight": "Bolder",
         "size": "Medium", "wrap": True},
        {"type": "FactSet", "facts": [
            {"title": "Repo", "value": repo},
            {"title": "Branch", "value": branch},
            {"title": "Commits", "value": str(len(commits))},
            {"title": "Dateien", "value": str(len(files))},
        ]},
        {"type": "TextBlock", "text": "\n".join(commit_lines), "wrap": True},
    ]
    if file_lines:
        body.append({"type": "TextBlock", "text": "\n".join(file_lines),
                     "wrap": True, "isSubtle": True})

    card = {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": body,
    }
    if compare:
        card["actions"] = [{"type": "Action.OpenUrl",
                            "title": "Auf GitHub ansehen", "url": compare}]

    return {"type": "message",
            "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive",
                             "content": card}]}


def post(url, payload):
    """One delivery attempt, 5 s timeout."""
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=5).read()


def main():
    url = os.environ.get("TEAMS_DEV_WEBHOOK_URL")
    if not url:
        print("TEAMS_DEV_WEBHOOK_URL nicht gesetzt — keine Meldung.")
        return 0

    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if not event_path or not os.path.exists(event_path):
        print("Kein GITHUB_EVENT_PATH — keine Meldung.")
        return 0
    with open(event_path, encoding="utf-8") as handle:
        event = json.load(handle)

    payload = build_card(event)
    if payload is None:
        print("Keine Commits im Push — keine Meldung.")
        return 0

    try:
        post(url, payload)
        print("Teams-Meldung gesendet.")
    except Exception as exc:  # delivery failure must not fail the job
        print("Teams-Meldung fehlgeschlagen: {}".format(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
