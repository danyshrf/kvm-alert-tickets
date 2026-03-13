import json
import logging
import requests
from datetime import datetime, timezone
from flask import Flask, request, jsonify
from config import GITHUB_TOKEN, GITHUB_REPO, FLASK_PORT, FLASK_HOST

logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.StreamHandler()
        ]
)
log = logging.getLogger(__name__)

app = Flask(__name__)

SEVERITY_MAP = {
        "critical": {"label": "severity: critical", "emoji": "🔴"},
        "high":     {"label": "severity: high",     "emoji": "🟠"},
        "warning":  {"label": "severity: warning",  "emoji": "🟡"},
        "info":     {"label": "severity: info",     "emoji": "🔵"},
}

def get_severity(alert_name, state):
    name = alert_name.lower()
    if "critical" in name:
        return SEVERITY_MAP["critical"]
    if "high" in name or state == "alerting":
        return SEVERITY_MAP["high"]
    if "warning" in name or state == "pending":
        return SEVERITY_MAP["warning"]
    return SEVERITY_MAP["info"]

def parse_grafana_payload(payload):
    alerts = []

    if "alerts" in payload:
        for alert in payload["alerts"]:
            labels   = alert.get("labels", {})
            ann      = alert.get("annotations", {})
            state    = alert.get("status", "alerting")
            name     = labels.get("alertname", ann.get("summary", "Unknown Alert"))
            instance = labels.get("instance", "unknown")
            alerts.append({
                "name":     name,
                "state":    state,
                "instance": instance,
                "message":  ann.get("description", ann.get("summary", "")),
                "labels":   labels,
            })
    else:
        name     = payload.get("ruleName", "Unknown Alert")
        state    = payload.get("state", "alerting")
        instance = payload.get("tags", {}).get("instance", "unknown")
        alerts.append({
            "name":     name,
            "state":    state,
            "instance": instance,
            "message":  payload.get("message", ""),
            "labels":   payload.get("tags", {}),
        })

    return alerts

def build_issue_body(alert, severity, timestamp):
    labels_md = "\n".join(
        f"- `{k}`: `{v}`" for k, v in alert["labels"].items()
    ) or "- *(none)*"

    return f"""## {severity['emoji']} Automated Alert Ticket

| Field    | Value |
|----------|-------|
| **Alert** | {alert['name']} |
| **Status** | `{alert['state']}` |
| **VM / Instance** | `{alert['instance']}` |
| **Severity** | {severity['emoji']} {severity['label']} |
| **Timestamp** | {timestamp} |

---

### Description
{alert['message'] or '_No description provided._'}

---

### Labels
{labels_md}

---

### Next Steps
- [ ] Investigate VM: `{alert['instance']}`
- [ ] Check Grafana dashboard for timeline
- [ ] Resolve root cause and close this ticket

---
*Auto-created by alert-to-ticket · KVM Lab*
"""

def create_github_issue(alert):
    severity  = get_severity(alert["name"], alert["state"])
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    title = f"{severity['emoji']} [{alert['state'].upper()}] {alert['name']} — {alert['instance']}"
    body  = build_issue_body(alert, severity, timestamp)

    labels = [
        "alert",
        severity["label"],
        f"vm: {alert['instance']}",
    ]

    url     = f"https://api.github.com/repos/{GITHUB_REPO}/issues"
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept":        "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    data = {"title": title, "body": body, "labels": labels}

    resp = requests.post(url, headers=headers, json=data, timeout=10)
    resp.raise_for_status()

    issue = resp.json()
    log.info("GitHub issue #%s created: %s", issue["number"], issue["html_url"])
    return issue

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "alert-to-ticket"}), 200


@app.route("/webhook", methods=["POST"])
def webhook():
    payload = request.get_json(silent=True)
    if not payload:
        log.warning("Received empty or non-JSON payload")
        return jsonify({"error": "invalid payload"}), 400

    log.info("Incoming webhook: %s", json.dumps(payload, indent=2))

    try:
        alerts = parse_grafana_payload(payload)
    except Exception as exc:
        log.exception("Failed to parse payload: %s", exc)
        return jsonify({"error": "parse error", "detail": str(exc)}), 422

    created = []
    for alert in alerts:
        if alert["state"] in ("ok", "resolved", "normal"):
            log.info("Skipping resolved alert: %s", alert["name"])
            continue
        try:
            issue = create_github_issue(alert)
            created.append({"issue": issue["number"], "url": issue["html_url"]})
        except requests.HTTPError as exc:
            log.error("GitHub API error: %s", exc)
            return jsonify({"error": "github api error", "detail": str(exc)}), 502

    return jsonify({"created": created, "count": len(created)}), 200


if __name__ == "__main__":
    log.info("Starting alert-to-ticket on %s:%s", FLASK_HOST, FLASK_PORT)
    app.run(host=FLASK_HOST, port=FLASK_PORT)
