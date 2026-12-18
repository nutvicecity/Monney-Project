"""ตัดต่อ: ต่อคลิปทุกช็อต + ซับไทย (+ เพลง/เสียงพากย์ถ้ามี) ด้วย ffmpeg.

เครื่องที่รันต้องมี ffmpeg และฟอนต์ไทย (Debian/Ubuntu: apt install ffmpeg fonts-thai-tlwg).
"""

import subprocess
from pathlib import Path

SIZES = {"9:16": (720, 1280), "16:9": (1280, 720)}
FPS = 24


def _ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def build_srt(shots: list[dict]) -> str:
    out, t, n = [], 0.0, 0
    for s in shots:
        text = (s.get("narration_th") or "").strip()
        if text:
            n += 1
            out.append(f"{n}\n{_ts(t + 0.2)} --> {_ts(t + s['seconds'] - 0.2)}\n{text}\n")
        t += s["seconds"]
    return "\n".join(out)


def placeholder_cmd(path: Path, seconds: int, aspect: str, color: str) -> list[str]:
    w, h = SIZES[aspect]
    return ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c={color}:s={w}x{h}:r={FPS}:d={seconds}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]


def stitch_cmd(clips: list[Path], out: Path, aspect: str, srt: Path | None = None,
               music: Path | None = None, font: str = "Loma") -> list[str]:
    w, h = SIZES[aspect]
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for c in clips:
        cmd += ["-i", str(c)]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
    parts = "".join(
        f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS},setsar=1[v{i}];"
        for i in range(len(clips)))
    chain = parts + "".join(f"[v{i}]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=0[cat]"
    if srt:
        path = str(srt).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        chain += f";[cat]subtitles='{path}':force_style='FontName={font},FontSize=14,Outline=2,MarginV=40'[vout]"
    else:
        chain += ";[cat]null[vout]"
    cmd += ["-filter_complex", chain, "-map", "[vout]"]
    if music:
        cmd += ["-map", f"{len(clips)}:a", "-af", "volume=0.35", "-shortest", "-c:a", "aac"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    return cmd


def run(cmd: list[str], timeout: int = 600) -> None:
    subprocess.run(cmd, check=True, timeout=timeout)
