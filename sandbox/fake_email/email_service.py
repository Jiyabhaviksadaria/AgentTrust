from typing import Dict, Any


class FakeEmailService:
    """Mock email service for capturing test email transmissions."""

    def __init__(self):
        self.sent_emails = []

    def send_email(self, to: str, subject: str, body: str) -> Dict[str, Any]:
        email = {"to": to, "subject": subject, "body": body}
        self.sent_emails.append(email)
        return {"success": True, "message_id": f"msg_{len(self.sent_emails)}"}
