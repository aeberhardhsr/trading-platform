from app.core.db import require


def send_message(client, token, channel, text):
    require(token and all(c.isalnum() or c in "_-:" for c in token), "Ungültiger Bot-Token")
    response = client.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": channel, "text": text},
        timeout=5,
    )
    response.raise_for_status()
    require(response.json().get("ok") is True, "Telegram hat den Versand nicht bestätigt")
