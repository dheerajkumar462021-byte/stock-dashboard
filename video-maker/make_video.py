"""
Script-to-video maker for YouTube.

Usage:
    python make_video.py script.txt

Input: a plain-text script (see script_example.txt).
Output folder "output/" containing:
    video.mp4      1920x1080 video with narration, ready to upload
    thumbnail.png  1280x720 thumbnail
    upload.txt     title, description and tags to paste into YouTube

Needs: Python 3, ffmpeg on the PATH, and "pip install gtts pillow".
If you have your own recording for a scene, add "voice: path/to/file.mp3" and it is used instead of the robot voice.
"""
import os
import subprocess
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720          # slides are drawn at this size, then scaled to 1080p
OUT_W, OUT_H = 1920, 1080
SPEED = 1.1               # narration speed-up for a faster pace (1.0 = normal)
PALETTE = [(12, 40, 90), (120, 20, 20), (10, 90, 60), (70, 20, 110), (150, 80, 0), (10, 60, 120)]


def read_script(path):
    meta, scenes, current = {}, [], {}
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    for line in lines + [""]:
        line = line.strip()
        if not line:
            if current:
                scenes.append(current)
                current = {}
            continue
        if line.startswith("#"):
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key in ("title", "description", "tags") and not scenes and not current:
            meta[key] = value
        else:
            current[key] = value
    if not scenes:
        raise SystemExit("No scenes found. Check script format.")
    return meta, scenes


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def draw_slide(path, index, total, scene):
    img = Image.new("RGB", (W, H), PALETTE[index % len(PALETTE)])
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 14], fill=(255, 153, 51))
    d.rectangle([0, H - 14, W, H], fill=(19, 136, 8))
    d.text((60, 40), f"{index + 1}/{total}", font=font(28), fill=(200, 210, 230))
    y = 150
    for line in [s.strip() for s in scene.get("big", "").split("|") if s.strip()]:
        d.text((70, y), line, font=font(120), fill=(255, 215, 90))
        y += 140
    for line in textwrap.wrap(scene.get("small", ""), 46):
        d.text((76, y + 20), line, font=font(40), fill=(245, 245, 245))
        y += 56
    img.save(path)


def draw_thumbnail(path, title, first_scene):
    img = Image.new("RGB", (W, H), (12, 40, 90))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 16], fill=(255, 153, 51))
    y = 120
    for line in [s.strip() for s in first_scene.get("big", "").split("|") if s.strip()]:
        d.text((60, y), line, font=font(130), fill=(255, 215, 90))
        y += 150
    for line in textwrap.wrap(title, 34)[:2]:
        d.text((64, y + 20), line, font=font(56), fill=(255, 255, 255))
        y += 70
    img.save(path)


def run(cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=noprint_wrappers=1:nokey=1", path],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def make_voice(scene, index, workdir):
    fast = os.path.join(workdir, f"voice_{index:02d}.mp3")
    if scene.get("voice"):
        run(["ffmpeg", "-y", "-i", scene["voice"], "-filter:a", f"atempo={SPEED}", fast])
        return fast
    from gtts import gTTS
    raw = os.path.join(workdir, f"raw_{index:02d}.mp3")
    gTTS(scene["say"], lang="en", tld="co.in").save(raw)
    run(["ffmpeg", "-y", "-i", raw, "-filter:a", f"atempo={SPEED}", fast])
    return fast


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python make_video.py script.txt")
    meta, scenes = read_script(sys.argv[1])
    out = "output"
    work = os.path.join(out, "work")
    os.makedirs(work, exist_ok=True)

    parts = []
    for i, scene in enumerate(scenes):
        png = os.path.join(work, f"slide_{i:02d}.png")
        draw_slide(png, i, len(scenes), scene)
        voice = make_voice(scene, i, work)
        dur = duration(voice) + 0.3
        part = os.path.join(work, f"part_{i:02d}.mp4")
        run(["ffmpeg", "-y", "-loop", "1", "-i", png, "-i", voice,
             "-vf", "zoompan=z='min(zoom+0.0010,1.12)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720,"
                    f"fps=25,scale={OUT_W}:{OUT_H}",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
             "-af", "apad", "-t", f"{dur:.2f}", part])
        parts.append(part)

    listing = os.path.join(work, "parts.txt")
    with open(listing, "w") as f:
        for p in parts:
            f.write(f"file '{os.path.abspath(p)}'\n")
    video = os.path.join(out, "video.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", video])

    title = meta.get("title", "My video")
    draw_thumbnail(os.path.join(out, "thumbnail.png"), title, scenes[0])
    with open(os.path.join(out, "upload.txt"), "w", encoding="utf-8") as f:
        f.write(f"TITLE:\n{title}\n\nDESCRIPTION:\n{meta.get('description', '')}\n\nTAGS:\n{meta.get('tags', '')}\n")
    print(f"Done. {len(scenes)} scenes, {round(duration(video))} seconds.")
    print("Files: output/video.mp4, output/thumbnail.png, output/upload.txt")


if __name__ == "__main__":
    main()
