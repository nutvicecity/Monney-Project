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

    async def push_messages(self, user_id: str, messages: list[dict]) -> bool:
        r = await self._http.post(f"{API}/message/push", headers=self._headers,
                                  json={"to": user_id, "messages": messages[:5]})
        if r.status_code != 200:
            log.warning("LINE push failed %s: %s", r.status_code, r.text)
        return r.status_code == 200

    async def push_video(self, user_id: str, video_url: str, preview_url: str, text: str) -> bool:
        return await self.push_messages(user_id, [
            {"type": "video", "originalContentUrl": video_url, "previewImageUrl": preview_url},
            *split_text(text)[:4],
        ])

    # ---- rich menu ---------------------------------------------------------
    async def setup_rich_menu(self, png: bytes, size: tuple[int, int], buttons: list[str],
                              name: str = "main", chat_bar_text: str = "เมนู") -> str:
        """Create a rich menu with equal-width buttons that send the given texts,
        upload its image, make it the default for all users and delete older menus."""
        w, h = size
        col = w // len(buttons)
        areas = [{"bounds": {"x": i * col, "y": 0, "width": col if i < len(buttons) - 1 else w - i * col,
                             "height": h},
                  "action": {"type": "message", "text": t}} for i, t in enumerate(buttons)]
        r = await self._http.post(f"{API}/richmenu", headers=self._headers, json={
            "size": {"width": w, "height": h}, "selected": True, "name": name,
            "chatBarText": chat_bar_text, "areas": areas})
        r.raise_for_status()
        menu_id = r.json()["richMenuId"]
        r = await self._http.post(f"{DATA_API}/richmenu/{menu_id}/content",
                                  headers={**self._headers, "Content-Type": "image/png"}, content=png)
        r.raise_for_status()
        r = await self._http.post(f"{API}/user/all/richmenu/{menu_id}", headers=self._headers)
        r.raise_for_status()
        old = await self._http.get(f"{API}/richmenu/list", headers=self._headers)
        if old.status_code == 200:
            for m in old.json().get("richmenus", []):
                if m.get("richMenuId") != menu_id:
                    await self._http.delete(f"{API}/richmenu/{m['richMenuId']}", headers=self._headers)
        return menu_id
