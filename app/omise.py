"""Minimal Omise client for PromptPay QR charges.

Flow:
  1. create_promptpay_charge() -> Omise returns a pending charge with a QR image URL
  2. the customer scans and pays in their banking app
  3. Omise POSTs a webhook event; we never trust its body and re-fetch the charge
     with retrieve_charge() before giving access.
"""

import httpx2 as httpx

API = "https://api.omise.co"


class OmiseError(Exception):
    """Omise refused or failed a request. `code` is Omise's error code (e.g. authentication_failure,
    forbidden, used_token, source_type_not_supported) so the logs say why a charge was refused."""

    def __init__(self, message: str, *, status: int | None = None, code: str | None = None):
        super().__init__(message)
        self.status = status
        self.code = code


def qr_uri(charge: dict) -> str | None:
    source = charge.get("source") or {}
    image = (source.get("scannable_code") or {}).get("image") or {}
    return image.get("download_uri")


class OmiseClient:
    def __init__(self, secret_key: str, http: httpx.AsyncClient | None = None):
        self._http = http or httpx.AsyncClient(timeout=30.0)
        self.key_mode = "test" if secret_key.startswith("skey_test_") else "LIVE"
        self._auth = (secret_key, "")  # Omise: secret key as basic-auth username, empty password

    async def create_promptpay_charge(self, amount_thb: int, metadata: dict[str, str]) -> dict:
        data = {
            "amount": str(amount_thb * 100),  # Omise amounts are in satang
            "currency": "thb",
            "source[type]": "promptpay",
            **{f"metadata[{k}]": v for k, v in metadata.items()},
        }
        r = await self._http.post(f"{API}/charges", data=data, auth=self._auth)
        return self._json(r)

    async def retrieve_charge(self, charge_id: str) -> dict:
        r = await self._http.get(f"{API}/charges/{charge_id}", auth=self._auth)
        return self._json(r)

    async def download(self, uri: str) -> tuple[bytes, str]:
        """Fetch the QR image (sent with our key in case the URL requires auth)."""
        r = await self._http.get(uri, auth=self._auth, follow_redirects=True)
        if r.status_code != 200:
            raise OmiseError(f"QR download failed: HTTP {r.status_code}")
        return r.content, r.headers.get("content-type", "image/png").split(";")[0]

    @staticmethod
    def _json(r: httpx.Response) -> dict:
        try:
            body = r.json()
        except ValueError as e:
            raise OmiseError(f"Omise HTTP {r.status_code}: non-JSON response", status=r.status_code) from e
        if r.status_code >= 400 or body.get("object") == "error":
            raise OmiseError(f"Omise HTTP {r.status_code}: {body.get('code')} {body.get('message')}",
                             status=r.status_code, code=body.get("code"))
        return body
