"""Local video finishing tools. No network calls or model downloads."""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def run(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], check=True, **kw)


def timestamp(value):
    h, m, sec = value.strip().replace(',', '.').split(':')
    return int(h) * 3600 + int(m) * 60 + float(sec)


def fmt_srt(t):
    n = round(max(0, t) * 1000)
    return f'{n//3600000:02d}:{n//60000%60:02d}:{n//1000%60:02d},{n%1000:03d}'


def fmt_ass(t):
    n = round(max(0, t) * 100)
    return f'{n//360000}:{n//6000%60:02d}:{n//100%60:02d}.{n%100:02d}'


def read_srt(path):
    text = Path(path).read_text(encoding='utf-8-sig').replace('\r\n', '\n')
    result = []
    for block in re.split(r'\n\s*\n', text.strip()):
        lines = block.strip().splitlines()
        timing = next((i for i, line in enumerate(lines) if '-->' in line), None)
        if timing is None:
            continue
        a, b = lines[timing].split('-->', 1)
        start, end = timestamp(a), timestamp(b.split()[0])
        words = re.sub(r'<[^>]*>', '', ''.join(lines[timing+1:])).strip()
        if start < end and words:
            result.append((start, end, words))
    if not result:
        raise ValueError('字幕为空或不是有效的 SRT 文件')
    return result


def reflow(cues, max_chars=18):
    # Combine only close captions; distribute split times by character count.
    joined = []
    for a, b, text in cues:
        if joined and a - joined[-1][1] <= .22 and not re.search(r'[。！？.!?]$', joined[-1][2]):
            joined[-1] = (joined[-1][0], b, joined[-1][2] + text)
        else:
            joined.append((a, b, text))
    result = []
    for a, b, text in joined:
        pieces = []
        while len(text) > max_chars:
            limit = max_chars
            choices = [m.end() for m in re.finditer(r'[，、；：,;: ]', text[:limit]) if m.end() >= max_chars//2]
            if choices:
                limit = choices[-1]
            elif text[limit-1:limit+1].isascii() and text[limit-1:limit+1].isalpha():
                while limit > max_chars//2 and text[limit-1:limit+1].isascii() and text[limit-1:limit+1].isalpha():
                    limit -= 1
            pieces.append(text[:limit]); text = text[limit:]
        if text: pieces.append(text)
        total = sum(map(len, pieces)); elapsed = 0
        for p in pieces:
            start = a + (b-a)*elapsed/total; elapsed += len(p)
            result.append((start, a+(b-a)*elapsed/total, p))
    return result


def probe(ffprobe, source):
    p = run([ffprobe, '-v','error','-show_streams','-show_format','-of','json',source], capture_output=True, text=True)
    return json.loads(p.stdout)


def escape_ass(text):
    return text.replace('\\','／').replace('{','（').replace('}','）')


def highlight(text, words, base='FFFFFF'):
    text = escape_ass(text)
    if not words: return text
    pat = re.compile('|'.join(map(re.escape, sorted(words, key=len, reverse=True))))
    return pat.sub(lambda m: r'{\c&H55D7FF&\b1}'+m.group()+r'{\c&H'+base+r'&\b1}', text)


def ass_file(path, cues, keywords, title, dark_text=False, karaoke=False, end_title='', duration=0):
    header = '''[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Caption,Microsoft YaHei,54,&H00FFFFFF,&H000000FF,&H00101010,&H88000000,-1,0,0,0,100,100,0,0,1,3,2,2,100,100,100,1
Style: Title,Microsoft YaHei,60,&H00FFFFFF,&H000000FF,&H00101010,&H88000000,-1,0,0,0,100,100,0,0,1,3,2,8,100,100,90,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
'''
    if dark_text:
        header=header.replace('Style: Caption,Microsoft YaHei,54,&H00FFFFFF,&H000000FF,&H00101010', 'Style: Caption,Microsoft YaHei,54,&H00171717,&H000000FF,&H00FFFFFF')
    events=[]
    if title:
        events.append(r'Dialogue: 0,0:00:00.20,0:00:04.20,Title,,0,0,0,,{\fad(450,500)}'+escape_ass(title))
    if end_title and duration>1:
        events.append(f'Dialogue: 0,{fmt_ass(max(0,duration-3))},{fmt_ass(duration)},Title,,0,0,0,,{{\\fad(400,500)}}'+escape_ass(end_title))
    for a,b,text in cues:
        # A short scale-in makes captions dynamic without moving them over a face.
        effect=r'{\fad(100,120)\fscx96\fscy96\t(0,180,\fscx100\fscy100)}'
        if karaoke and not keywords:
            # Approximate character timings proportionally; this is not word alignment.
            step=max(1,round((b-a)*100/max(1,len(text))))
            rendered=''.join('{\\kf'+str(step)+'}'+escape_ass(ch) for ch in text)
        else:
            rendered=highlight(text,keywords,'171717' if dark_text else 'FFFFFF')
        events.append(f'Dialogue: 0,{fmt_ass(a)},{fmt_ass(b)},Caption,,0,0,0,,{effect}{rendered}')
    Path(path).write_text(header+'\n'.join(events)+'\n',encoding='utf-8')


def write_srt(path, cues):
    with Path(path).open('w',encoding='utf-8',newline='\n') as f:
        for i,(a,b,text) in enumerate(cues,1):
            f.write(f'{i}\n{fmt_srt(a)} --> {fmt_srt(b)}\n{text}\n\n')


def render(args):
    info = probe(args.ffprobe, args.input)
    if not any(s['codec_type']=='video' for s in info['streams']): raise ValueError('素材没有视频流')
    has_audio = any(s['codec_type']=='audio' for s in info['streams'])
    if args.music and not has_audio and args.duck: raise ValueError('素材没有声音，无法根据人声触发音乐避让')
    duration = min(args.duration or float(info['format']['duration']),float(info['format']['duration']))
    out=Path(args.output).resolve(); out.parent.mkdir(parents=True,exist_ok=True)
    if out==Path(args.input).resolve() or (args.music and out==Path(args.music).resolve()) or (args.sfx and out==Path(args.sfx).resolve()): raise ValueError('输出不能覆盖输入素材')
    if args.subtitles and out.with_suffix('.srt')==Path(args.subtitles).resolve(): raise ValueError('输出字幕不能覆盖输入字幕')
    cues=[]
    if args.subtitles:
        cues=[(a,min(b,duration),t) for a,b,t in reflow(read_srt(args.subtitles),args.caption_length) if a<duration]
        write_srt(out.with_suffix('.srt'),cues)
    dark_text=False; contrast_checked=False
    with tempfile.TemporaryDirectory(prefix='easyvlog-') as tmp:
        if args.auto_contrast:
            try:
                import cv2
                cap=cv2.VideoCapture(str(Path(args.input).resolve())); values=[]
                for pos in (duration*.2,duration*.5,duration*.8):
                    cap.set(cv2.CAP_PROP_POS_MSEC,pos*1000); ok,frame=cap.read()
                    if ok:
                        h,w=frame.shape[:2]; region=frame[int(h*.77):int(h*.93),int(w*.2):int(w*.8)]
                        values.append(float(cv2.cvtColor(region,cv2.COLOR_BGR2GRAY).mean()))
                cap.release(); contrast_checked=bool(values); dark_text=bool(values and sum(values)/len(values)>170)
            except ImportError: pass
        ass_file(Path(tmp)/'captions.ass',cues,args.keyword,args.title,dark_text,args.karaoke,args.end_title,duration)
        inputs=['-i',str(Path(args.input).resolve())]
        if args.music: inputs += ['-stream_loop','-1','-i',str(Path(args.music).resolve())]
        if args.sfx: inputs += ['-i',str(Path(args.sfx).resolve())]
        filters=[]
        # Zoom changes smoothly around the centre. It is not subject tracking.
        motion = "zoompan=z='1.015+0.015*sin(on/180)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1920x1080:fps=30," if args.motion else ''
        grades={'neutral':'eq=contrast=1.02:saturation=1.02', 'warm':'eq=contrast=1.035:saturation=1.04,colorbalance=rs=.02:bs=-.015', 'cool':'eq=contrast=1.03:saturation=1.03,colorbalance=bs=.02:rs=-.01'}
        mood=('vignette=PI/6,' if args.vignette else '')+(f'noise=alls={args.grain}:allf=t+u,' if args.grain else '')
        filters.append(f'[0:v]trim=duration={duration},setpts=PTS-STARTPTS,fps=30,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,{motion}{grades[args.grade]},{mood}ass=captions.ass,format=yuv420p[v]')
        if has_audio:
            voice_fx=('afftdn=nf=-25,' if args.denoise else '')+('dynaudnorm,' if args.voice_normalize else '')
            filters.append(f'[0:a]atrim=duration={duration},asetpts=PTS-STARTPTS,highpass=f=70,{voice_fx}asplit=2[voice][detector]')
        if args.music:
            filters.append(f'[1:a]atrim=duration={duration},asetpts=PTS-STARTPTS,volume={args.music_volume},afade=t=in:st=0:d=1,afade=t=out:st={max(0,duration-2)}:d=2[music]')
        if args.music and has_audio and args.duck:
            filters += ['[detector]volume=4[side]','[music][side]sidechaincompress=threshold=0.03:ratio=8:attack=25:release=500[ducked]','[voice][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=.85:level=0[a]']
        elif has_audio and args.music:
            filters += ['[detector]anullsink','[voice][music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=.85:level=0[a]']
        elif has_audio:
            filters += ['[detector]anullsink','[voice]alimiter=limit=.85:level=0[a]']
        elif args.music:
            filters.append('[music]alimiter=limit=.85:level=0[a]')
        if args.sfx:
            if not (has_audio or args.music):
                filters.append(f'[{1 if not args.music else 2}:a]adelay={int(args.sfx_at*1000)}:all=1,apad,atrim=duration={duration}[a]')
            else:
                filters[-1]=filters[-1].replace('[a]','[premix]')
                idx=2 if args.music else 1
                filters.append(f'[{idx}:a]volume=0.35,adelay={int(args.sfx_at*1000)}:all=1[effect]')
                filters.append('[premix][effect]amix=inputs=2:duration=first:normalize=0,alimiter=limit=.85:level=0[a]')
        cmd=[args.ffmpeg,'-hide_banner','-loglevel','error','-y']+inputs+['-filter_complex',';'.join(filters),'-map','[v]']
        if has_audio or args.music or args.sfx: cmd+=['-map','[a]','-c:a','aac','-b:a','192k']
        cmd += ['-t',str(duration),'-c:v','libx264','-preset',args.preset,'-crf','20','-movflags','+faststart',str(out)]
        run(cmd,cwd=tmp)
    print(json.dumps({'output':str(out),'duration':duration,'subtitle_cues':len(cues),'music_ducking':bool(args.duck and args.music and has_audio),'motion':bool(args.motion),'contrast_sampled':contrast_checked,'dark_text':dark_text,'karaoke_is_estimated':bool(args.karaoke and not args.keyword)},ensure_ascii=False))


def main():
    p=argparse.ArgumentParser(description='本地口播/Vlog 视频包装；不上传素材。')
    p.add_argument('--input',required=True); p.add_argument('--output',required=True)
    p.add_argument('--subtitles'); p.add_argument('--music'); p.add_argument('--keyword',action='append',default=[])
    p.add_argument('--title',default=''); p.add_argument('--end-title',default=''); p.add_argument('--duration',type=float)
    p.add_argument('--caption-length',type=int,default=18); p.add_argument('--grade',choices=['neutral','warm','cool'],default='neutral')
    p.add_argument('--motion',action='store_true'); p.add_argument('--duck',action='store_true')
    p.add_argument('--auto-contrast',action='store_true'); p.add_argument('--karaoke',action='store_true')
    p.add_argument('--vignette',action='store_true'); p.add_argument('--grain',type=int,default=0)
    p.add_argument('--denoise',action='store_true'); p.add_argument('--voice-normalize',action='store_true')
    p.add_argument('--sfx'); p.add_argument('--sfx-at',type=float,default=0)
    p.add_argument('--music-volume',type=float,default=.12); p.add_argument('--preset',default='veryfast')
    p.add_argument('--ffmpeg',default=shutil.which('ffmpeg') or 'ffmpeg'); p.add_argument('--ffprobe',default=shutil.which('ffprobe') or 'ffprobe')
    args=p.parse_args()
    if args.duration is not None and args.duration<=0: p.error('duration 必须为正')
    if not 6<=args.caption_length<=40: p.error('caption-length 必须为 6 至 40')
    if not 0<=args.music_volume<=1: p.error('music-volume 必须为 0 至 1')
    if args.sfx_at<0: p.error('sfx-at 不能为负')
    if not 0<=args.grain<=15: p.error('grain 必须为 0 至 15')
    render(args)


if __name__=='__main__': main()
