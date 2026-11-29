import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ONESIGNAL_API_URL = "https://api.onesignal.com/notifications"
NOTIFICATIONS_FILE = Path("notifications.json")
STATE_FILE = Path(".onesignal_sent.json")


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def send_push(app_id: str, api_key: str, title: str, message: str, data: dict) -> dict:
    payload = {
        "app_id": app_id,
        "target_channel": "push",
        "included_segments": ["Total Subscriptions"],
        "headings": {"en": title, "ar": title},
        "contents": {"en": message, "ar": message},
        "data": data,
    }
    req = urllib.request.Request(
        ONESIGNAL_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Key {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"OneSignal HTTP {exc.code}: {body}") from exc


def main() -> int:
    app_id = os.environ.get("ONESIGNAL_APP_ID", "").strip()
    api_key = os.environ.get("ONESIGNAL_REST_API_KEY", "").strip()

    if not app_id or not api_key:
        print("Missing ONESIGNAL_APP_ID or ONESIGNAL_REST_API_KEY", file=sys.stderr)
        return 1

    notifications = load_json(NOTIFICATIONS_FILE, [])
    if isinstance(notifications, dict):
        notifications = notifications.get("notifications", [])

    sent_state = load_json(STATE_FILE, {"sent_ids": []})
    sent_ids = set(sent_state.get("sent_ids", []))
    newly_sent = False

    for idx, item in enumerate(notifications):
        if not isinstance(item, dict):
            continue
        notif_id = str(item.get("id") or f"item-{idx}")
        if notif_id in sent_ids or item.get("sent") is True:
            continue

        title = str(item.get("title") or "رحلة — محتوى جديد").strip()
        message = str(item.get("body") or item.get("message") or "تمت إضافة محتوى جديد").strip()
        extra_data = {k: v for k, v in item.items() if k not in {"title", "body", "message", "sent"}}

        response = send_push(app_id, api_key, title, message, extra_data)
        print(f"Sent notification '{notif_id}': {response}")
        sent_ids.add(notif_id)
        newly_sent = True

    if newly_sent:
        save_json(STATE_FILE, {"sent_ids": sorted(sent_ids)})
    else:
        print("No new notifications to send.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())