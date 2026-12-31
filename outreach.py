import json
import os
import re
import urllib.error
import urllib.request


def permitted(address):
    approved = os.getenv("OUTREACH_RECIPIENTS", "").lower().split(",")
    return bool(
        os.getenv("RESEND_API_KEY")
        and os.getenv("MAIL_FROM")
        and re.fullmatch(r"[a-z0-9._+%-]+@[a-z0-9.-]+\.[a-z]{2,}", address)
        and address in [item.strip() for item in approved]
    )


def deliver(case, result):
    recipient = case["recipient"]
    if not permitted(recipient):
        return "Email disabled"
    stage = case["stage"]
    subject = f"Common Ground | {case['area']} request #{case['id']}"
    if stage:
        subject = f"Follow-up {stage} | " + subject
    stop = "https://common-ground-agent.onrender.com/stop/" + case["stop_key"]
    body = f"{case['details']}\n\n{result}\n\nPlease confirm progress or reply to the sender.\nStop reminders: {stop}"
    payload = {
        "from": os.environ["MAIL_FROM"],
        "to": [recipient],
        "subject": subject,
        "text": body,
    }
    request = urllib.request.Request(
        "https://api.resend.com/emails",
        json.dumps(payload).encode(),
        {
            "Authorization": "Bearer " + os.environ["RESEND_API_KEY"],
            "Content-Type": "application/json",
            "User-Agent": "CommonGround/1.0",
            "Idempotency-Key": f"community-{case['stop_key']}-{stage}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            if json.load(response).get("id"):
                return f"Accepted by email provider ({stage + 1}/4)"
    except urllib.error.HTTPError as error:
        if error.code not in (408, 429) and error.code < 500:
            return "Email rejected"
    except (OSError, ValueError):
        pass
    return None
