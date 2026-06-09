import os
import time
import requests
from dotenv import load_dotenv


def send_whatsapp_message(
    to_number: str,
    message: str,
    from_number: str | None = None,
    retry_on_rate_limit: bool = True,
) -> bool:
    load_dotenv(override=True)
    account_sid = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
    auth_token = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
    configured_from = os.getenv("TWILIO_WHATSAPP_FROM", "").strip()
    sender = (from_number or configured_from).strip()

    if not account_sid or not auth_token or not sender:
        print("WARNING: Twilio credentials are not configured. Message not sent.")
        print(f"TO {to_number}: {message}")
        return False

    to_whatsapp = to_number if to_number.startswith("whatsapp:") else f"whatsapp:{to_number}"
    from_whatsapp = sender if sender.startswith("whatsapp:") else f"whatsapp:{sender}"

    payload = {
        "From": from_whatsapp,
        "To": to_whatsapp,
        "Body": message,
    }

    for attempt in range(2 if retry_on_rate_limit else 1):
        response = requests.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json",
            data=payload,
            auth=(account_sid, auth_token),
            timeout=20,
        )
        if response.status_code == 429 and attempt == 0 and retry_on_rate_limit:
            retry_after = response.headers.get("Retry-After", "3")
            try:
                delay = max(3, int(retry_after))
            except ValueError:
                delay = 3
            print(f"WARNING: Twilio rate limited message send. Retrying in {delay}s.")
            time.sleep(delay)
            continue
        if response.status_code >= 400:
            print(
                "WARNING: Twilio message send failed "
                f"status={response.status_code} body={response.text[:500]}"
            )
            return False
        return True
    return False
