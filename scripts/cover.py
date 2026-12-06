"""Build a cover from a local video's actual frames and local fonts."""

import argparse
import io
import json
import os
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


def media_duration(video, ffprobe):
    cmd = [ffprobe, '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', str(video)]
    return float(json.loads(subprocess.check_output(cmd))['format']['duration'])


def frame_at(video, timestamp, ffmpeg):
    cmd = [ffmpeg, '-hide_banner', '-v', 'error', '-ss', str(timestamp), '-i', str(video),
           '-map', '0:v:0', '-frames:v', '1', '-c:v', 'png', '-f', 'image2pipe', '-']
    with Image.open(io.BytesIO(subprocess.check_output(cmd))) as frame:
        return frame.convert('RGB')


def frame_score(frame):
    gray = np.asarray(ImageOps.grayscale(frame).resize((256, 144)), dtype=float)
    brightness = float(gray.mean())
    if brightness < 13 or brightness > 242:
        return -1000
    edge_score = np.abs(np.diff(gray, axis=1)).mean() + np.abs(np.diff(gray, axis=0)).mean()
    return float(min(35, edge_score) - abs(120 - brightness) * .1)


def wrapped_lines(text, font, width):
    lines = []
    line = ''
    for char in text:
        if line and font.getlength(line + char) > width:
            lines.append(line)
            line = ''
        line += char
    return [*lines, line] if line else lines


def build_cover(video, output, title, subtitle='', at=None, ffmpeg='ffmpeg', ffprobe='ffprobe', font_path=None):
    video = Path(video).resolve(strict=True)
    output = Path(output).resolve()
    if video == output or output.suffix.lower() != '.png':
        raise ValueError('请使用独立的 PNG 路径保存封面。')
    title = ' '.join(title.split())
    subtitle = ' '.join(subtitle.split())
    if not title or len(title) > 38 or len(subtitle) > 56:
        raise ValueError('请输入 1 至 38 字标题，副标题最多 56 字。')
    duration = media_duration(video, ffprobe)
    if not duration > 0 or (at is not None and not 0 <= at < duration):
        raise ValueError('封面时间超出视频范围。')
    if at is None:
        times = [duration * t for t in (.12, .19, .28, .38, .51, .65, .8)]
        frames = ((time, frame_at(video, time, ffmpeg)) for time in times)
        at, base = max(frames, key=lambda item: frame_score(item[1]))
        if frame_score(base) < -900:
            raise ValueError('候选帧过黑或过亮，请指定可用的封面时间。')
    else:
        base = frame_at(video, at, ffmpeg)

    windows = Path(os.environ.get('WINDIR', 'C:/Windows'))
    font_path = str(font_path or windows / 'Fonts/msyhbd.ttc')
    width, height = 1920, 1080
    canvas = ImageOps.fit(base, (width, height), method=Image.Resampling.LANCZOS)
    horizontal = np.linspace(.84, 0, width) ** 1.5
    shade = np.broadcast_to(np.uint8(255 * horizontal), (height, width)).copy()
    veil = Image.new('RGB', (width, height), (13, 17, 23))
    canvas.paste(veil, mask=Image.fromarray(shade))
    draw = ImageDraw.Draw(canvas)
    size = 98
    while True:
        title_font = ImageFont.truetype(font_path, size)
        title_lines = wrapped_lines(title, title_font, 900)
        if len(title_lines) <= 2 or size <= 48:
            break
        size -= 4
    subtitle_font = ImageFont.truetype(font_path, 40)
    x, y = 128, 390 if len(title_lines) == 2 else 460
    draw.rounded_rectangle((x, y - 52, x + 62, y - 44), radius=4, fill='#7ce1d5')
    for line in title_lines:
        draw.text((x, y), line, font=title_font, fill='#f8fafc', anchor='lt', stroke_width=2,
                  stroke_fill='#232933')
        y += size + 26
    for line in wrapped_lines(subtitle, subtitle_font, 840):
        draw.text((x, y + 18), line, font=subtitle_font, fill='#e1e9f4', anchor='lt', stroke_width=1,
                  stroke_fill='#232933')
        y += 56
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('xb') as handle:
        canvas.save(handle, format='PNG')
    return {'output': str(output), 'frame_seconds': round(at, 3), 'width': width, 'height': height}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--title', required=True)
    parser.add_argument('--subtitle', default='')
    parser.add_argument('--at', type=float)
    parser.add_argument('--font')
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--ffprobe', default='ffprobe')
    args = parser.parse_args()
    result = build_cover(args.video, args.output, args.title, args.subtitle, args.at,
                         args.ffmpeg, args.ffprobe, args.font)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
