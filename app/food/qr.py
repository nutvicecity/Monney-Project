"""Omise's PromptPay QR is an SVG in practice; browsers show it, but convert to PNG so it can be saved to the camera roll."""

import io


def to_png(content: bytes, media_type: str) -> bytes:
    if media_type == "image/svg+xml" or content.lstrip().startswith((b"<svg", b"<?xml")):
        import cairosvg  # needs the system cairo library (libcairo2 in Dockerfile.food)
        return cairosvg.svg2png(bytestring=content, output_width=1024, background_color="white")
    from PIL import Image
    img = Image.open(io.BytesIO(content))
    img.load()
    out = io.BytesIO()
    img.convert("RGB").save(out, "PNG")
    return out.getvalue()
