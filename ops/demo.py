"""Record the Lifeboat demo on the emulator and narrate it.

The emulator lives on the LA box; this script builds the narration, writes the exact
sequence of adb actions timed to it, runs it there with screenrecord, pulls the video
and muxes the narration and captions on top.

    python3 ops/demo.py audio|record|build|all
"""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "demo-audio"
SHOTS = ROOT / "docs" / "screenshots"
FFMPEG = "/workspace/.tools/ffstatic/ffmpeg-7.0.2-amd64-static/ffmpeg"
FFPROBE = "/workspace/.tools/ffstatic/ffmpeg-7.0.2-amd64-static/ffprobe"
VOICE = "en-US-AvaNeural"

# (text, action to run at the START of this segment)
WATCH_ADDRESS = "51yZyDSnec4xnUv7XLRVYcDyV4x3wUtzrDcRaYbmQU5j"

SEGMENTS = [
    ("A Solana wallet shows what you hold. It does not show what you could get out of it. "
     "Lifeboat is the small app that answers that: one card per long-tail token, with the exit risk and the "
     "number that matters — how much of the position the pools would absorb.", "home"),
    ("Each card carries an Exit Risk from zero to a hundred, built from six things: whether the mint can still be "
     "inflated or frozen, how concentrated the holders are, how deep the pools are, whether the position could "
     "really be sold, the recent sell pressure, and the day's move.", "home2"),
    ("First the wallet flow, because that is what makes this a phone app: connect through the Solana Mobile Wallet "
     "Adapter. The request carries this app's identity and the exact statement being signed.", "connect"),
    ("I sign in with the wallet. No transaction, no tokens move, no approval is granted. It is a signature that "
     "proves this wallet controls the account.", "sign_in"),
    ("Signed in — and this test wallet holds nothing CoinGecko can price, so the app says exactly that instead of "
     "showing you a demo book as if it were yours.", "connected"),
    ("Any address can be watched read-only, with no wallet at all. Here is a real one, and the cards that come back "
     "are that wallet's own positions.", "watch"),
    ("Twenty-two million dollars of TRUMP, twenty million of WIF, and the app scores each one the same way: this is "
     "a position nobody could exit quietly.", "cards"),
    ("Open one and the score comes with its receipts: each of the six signals, the number behind it, and what it "
     "means in one sentence.", "open_card"),
    ("The heart of it is the exit line: inside a three per cent price floor, how much of this position the pools "
     "would absorb in the model. For a position this size that number is small — and the app tells you before you "
     "need it, not after.", "scroll_detail"),
    ("Every figure comes from CoinGecko through our own proxy, so the API key never ships in the APK. "
     "Lifeboat. The exit risk of the long tail, in your pocket.", "closing"),
]

# adb input events for each cue (device is 1080x2280)
ACTIONS = {
    "home": [],
    "home2": [],
    "connect": ["input tap 914 209"],
    "sign_in": ["input tap 161 1724"],
    "connected": [],
    "watch": ["input tap 310 394", "input text " + WATCH_ADDRESS, "input tap 938 395",
              "input keyevent 4", "sleep 2"],
    "cards": [],
    "open_card": ["input tap 400 650"],
    "scroll_detail": ["input swipe 540 1900 540 700 300", "input swipe 540 1900 540 900 300"],
    "closing": [],
}


def tts() -> list[float]:
    AUDIO.mkdir(parents=True, exist_ok=True)
    for old in AUDIO.glob("*.mp3"):
        old.unlink()
    durations = []
    for index, (text, _) in enumerate(SEGMENTS):
        path = AUDIO / f"{index:02d}.mp3"
        import edge_tts
        asyncio.run(edge_tts.Communicate(text, VOICE, rate="-4%").save(str(path)))
        out = subprocess.run([FFPROBE, "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
                             capture_output=True, text=True, check=True)
        durations.append(float(json.loads(out.stdout)["format"]["duration"]) + 0.8)
    return durations


def write_script(durations: list[float], path: Path) -> None:
    """A shell script for the LA box: screenrecord in the background, actions on cue."""
    lines = ["#!/bin/sh", "set -e", "export PATH=/root/android-sdk/platform-tools:$PATH",
             "sleep 6",
             "adb -s emulator-5554 shell am force-stop com.lifeboat",
             "adb -s emulator-5554 shell am start -n com.lifeboat/.MainActivity >/dev/null",
             "date +%s.%N > /root/frames/app-started.txt",
             "sleep 20"]
    elapsed = 2.0
    for index, ((text, cue), duration) in enumerate(zip(SEGMENTS, durations)):
        for action in ACTIONS.get(cue, []):
            lines.append(f"adb -s emulator-5554 shell {action}")
        wait = duration - 0.0
        if index < len(SEGMENTS) - 1:
            lines.append(f"sleep {wait:.1f}")
            elapsed += wait
    lines += ["echo actions-done"]
    path.write_text("\n".join(lines) + "\n")
    path.chmod(0o755)
    print("script seconds:", round(elapsed, 1))


def stamp(seconds: float) -> str:
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{int(hours):02d}:{int(minutes):02d}:{secs:06.3f}".replace(".", ",")


def build(video: Path, durations: list[float]) -> None:
    listing = AUDIO / "list.txt"
    listing.write_text("\n".join(f"file '{AUDIO / f'{i:02d}.mp3'}'" for i in range(len(durations))))
    narration = AUDIO / "narration.mp3"
    subprocess.run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-c:a", "libmp3lame", "-q:a", "3", str(narration)], check=True, capture_output=True)
    ass = ROOT / "demo-lifeboat.ass"
    header = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 2280\n"
              "WrapStyle: 0\nScaledBorderAndShadow: yes\n\n"
              "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
              "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, "
              "Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
              "Style: Caption,DejaVu Sans,34,&H00FFFFFF,&H00FFFFFF,&H78000000,&H78000000,"
              "0,0,0,0,100,100,0,0,2,70,70,90,1\n\n[Events]\n"
              "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    events, t = [], 2.0            # the recording starts ~2s after the app is up
    for index, (text, _) in enumerate(SEGMENTS):
        end = t + durations[index]
        body = "\\N".join(wrap(text, 46))
        events.append(f"Dialogue: 0,{stamp(t)},{stamp(end - 0.2)},Caption,,0,0,0,,{body}")
        t = end
    ass.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    final = ROOT / "demo.mp4"
    subprocess.run([FFMPEG, "-y", "-i", str(video), "-i", str(narration), "-vf", f"ass={ass}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(final)],
                   check=True, capture_output=True)
    print("final video:", final, final.stat().st_size)


def wrap(text: str, width: int) -> str:
    words, lines, line = text.split(), [], ""
    for word in words:
        if len(line) + len(word) + 1 > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        lines.append(line)
    return "\n".join(lines)


def main() -> None:
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    durations = tts()
    print("narration seconds:", round(sum(durations), 1))
    (ROOT / "demo-timing.json").write_text(json.dumps(durations))
    if stage == "audio":
        return
    if stage == "build":
        build(Path("/root/lifeboat-demo.mp4"), durations)
        return
    script = ROOT / "demo-actions.sh"
    write_script(durations, script)
    print("wrote", script)


if __name__ == "__main__":
    main()
