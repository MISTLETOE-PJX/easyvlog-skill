"""Apply a constant speed change with pitch-preserving audio where present."""
import argparse,json,shutil,subprocess
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description='本地视频变速，保留音频音高')
    p.add_argument('--input',required=True);p.add_argument('--output',required=True);p.add_argument('--speed',required=True,type=float)
    p.add_argument('--ffmpeg',default=shutil.which('ffmpeg') or 'ffmpeg');p.add_argument('--ffprobe',default=shutil.which('ffprobe') or 'ffprobe')
    a=p.parse_args()
    if not .5<=a.speed<=2: p.error('speed 需要在 0.5–2.0 之间')
    src=Path(a.input).resolve(); out=Path(a.output).resolve()
    if src==out: p.error('输出不能覆盖原素材')
    info=json.loads(subprocess.run([a.ffprobe,'-v','error','-show_streams','-show_format','-of','json',str(src)],check=True,capture_output=True,text=True).stdout)
    audio=any(s['codec_type']=='audio' for s in info['streams']); out.parent.mkdir(parents=True,exist_ok=True)
    cmd=[a.ffmpeg,'-hide_banner','-loglevel','error','-y','-i',str(src),'-vf',f'setpts=PTS/{a.speed},fps=30','-c:v','libx264','-preset','veryfast','-crf','20']
    if audio: cmd+=['-af',f'atempo={a.speed}','-c:a','aac']
    cmd+=['-movflags','+faststart',str(out)]; subprocess.run(cmd,check=True)
    print(json.dumps({'output':str(out),'speed':a.speed,'expected_duration':float(info['format']['duration'])/a.speed},ensure_ascii=False))

if __name__=='__main__':main()
