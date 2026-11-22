"""Minimal LINE Messaging API client: signature check, reply, push, image download."""

import base64
import hashlib
import hmac
import logging

import httpx2 as httpx

log = logging.getLogger(__name__)

API = "https://api.line.me/v2/bot"
DATA_API = "https://api-data.line.me/v2/bot"
MAX_TEXT = 5000  # LINE limit per text message


def verify_signature(channel_secret: str, body: bytes, signature: str) -> bool:
    if not channel_secret or not signature:
        return False
    digest = hmac.new(channel_secret.encode(), body, hashlib.sha256).digest()
    return hmac.compare_digest(base64.b64encode(digest).decode(), signature)


def split_text(text: str, limit: int = MAX_TEXT) -> list[dict]:
    """Split long text into up to 5 LINE text messages."""
    chunks = [text[i:i + limit] for i in range(0, len(text), limit)] or [""]
    return [{"type": "text", "text": c} for c in chunks[:5]]


class LineClient:
    def __init__(self, access_token: str, http: httpx.AsyncClient | None = None):
        self._http = http or httpx.AsyncClient(timeout=30.0)
        self._headers = {"Authorization": f"Bearer {access_token}"}

    async def reply(self, reply_token: str, text: str) -> bool:
        r = await self._http.post(
            f"{API}/message/reply",
            headers=self._headers,
            json={"replyToken": reply_token, "messages": split_text(text)},
        )
        if r.status_code != 200:
            log.warning("LINE reply failed %s: %s", r.status_code, r.text)
        return r.status_code == 200

    async def push(self, user_id: str, text: str) -> bool:
        r = await self._http.post(
            f"{API}/message/push",
            headers=self._headers,
            json={"to": user_id, "messages": split_text(text)},
        )
        if r.status_code != 200:
            log.warning("LINE push failed %s: %s", r.status_code, r.text)
        return r.status_code == 200

    async def send(self, user_id: str, reply_token: str | None, text: str) -> None:
        """Reply if the token is still valid, otherwise fall back to push."""
        if reply_token and await self.reply(reply_token, text):
            return
        await self.push(user_id, text)

    async def show_loading(self, user_id: str, seconds: int = 60) -> None:
        """Show the typing animation while Claude works (best effort)."""
        try:
            await self._http.post(
                f"{API}/chat/loading/start",
                headers=self._headers,
                json={"chatId": user_id, "loadingSeconds": seconds},
            )
        except httpx.HTTPError:
            pass

    async def get_content(self, message_id: str) -> tuple[bytes, str]:
        r = await self._http.get(f"{DATA_API}/message/{message_id}/content", headers=self._headers)
        r.raise_for_status()
        return r.content, r.headers.get("content-type", "image/jpeg").split(";")[0]
