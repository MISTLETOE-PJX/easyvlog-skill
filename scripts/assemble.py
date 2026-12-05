"""Concatenate locally available clips with real FFmpeg transitions."""
import argparse, json, shutil, subprocess
from pathlib import Path

def run(cmd, **kw): return subprocess.run([str(c) for c in cmd],check=True,**kw)

def main():
    p=argparse.ArgumentParser(description='本地多片段组合与转场')
    p.add_argument('--inputs',nargs='+',required=True); p.add_argument('--output',required=True)
    p.add_argument('--seconds-per-shot',type=float,default=5); p.add_argument('--transition-duration',type=float,default=.3)
    p.add_argument('--transition',choices=['fade','fadeblack','fadewhite','wipeleft','wiperight','slideleft','slideright','smoothleft','smoothright'],default='fade')
    p.add_argument('--music'); p.add_argument('--music-volume',type=float,default=.14)
    p.add_argument('--beat-sync',action='store_true',help='需要 music 与 Librosa；在素材长度允许时对齐音乐节拍')
    p.add_argument('--ffmpeg',default=shutil.which('ffmpeg') or 'ffmpeg'); p.add_argument('--ffprobe',default=shutil.which('ffprobe') or 'ffprobe')
    a=p.parse_args()
    if len(a.inputs)<2: p.error('至少需要两个素材')
    if a.seconds_per_shot<=0 or not 0<a.transition_duration<min(2,a.seconds_per_shot/2): p.error('转场时长必须大于 0 且小于片段时长的一半')
    sources=[]
    for path in a.inputs:
        if Path(path).suffix.lower() in ('.jpg','.jpeg','.png','.bmp','.webp'):
            if not Path(path).is_file(): raise FileNotFoundError(path)
            sources.append((str(Path(path).resolve()),a.seconds_per_shot,False,True)); continue
        data=json.loads(run([a.ffprobe,'-v','error','-show_streams','-show_format','-of','json',path],capture_output=True,text=True).stdout)
        if not any(s['codec_type']=='video' for s in data['streams']): raise ValueError(f'没有视频流: {path}')
        dur=min(float(data['format']['duration']),a.seconds_per_shot)
        if dur<=2*a.transition_duration: raise ValueError(f'素材过短: {path}')
        sources.append((str(Path(path).resolve()),dur,any(s['codec_type']=='audio' for s in data['streams']),False))
    aligned=[]
    if a.beat_sync:
        if not a.music: p.error('beat-sync 需要提供 --music')
        try:
            import librosa
            y,sr=librosa.load(a.music,sr=22050,mono=True)
            _,frames=librosa.beat.beat_track(y=y,sr=sr,trim=False)
            beats=librosa.frames_to_time(frames,sr=sr)
        except ImportError as exc: raise RuntimeError('节拍对齐需要本地安装 Librosa') from exc
        start=0.0; adjusted=[]
        for i,(path,dur,audio,still) in enumerate(sources):
            if i<len(sources)-1:
                desired=start+dur-a.transition_duration
                choices=[float(b) for b in beats if start+2*a.transition_duration<float(b)<=desired and desired-float(b)<=.8]
                if choices:
                    chosen=max(choices); dur=chosen-start+a.transition_duration; aligned.append(round(chosen,3))
                start+=dur-a.transition_duration
            adjusted.append((path,dur,audio,still))
        sources=adjusted
    inputs=[]
    for path,dur,_,still in sources:
        if still: inputs += ['-loop','1','-framerate','30']
        inputs += ['-t',str(dur),'-i',path]
    if a.music: inputs+=['-stream_loop','-1','-i',str(Path(a.music).resolve())]
    f=[]
    for i,(_,dur,audio,_) in enumerate(sources):
        f.append(f'[{i}:v]fps=30,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p[v{i}]')
        if audio: f.append(f'[{i}:a]aresample=48000,atrim=duration={dur},asetpts=PTS-STARTPTS[a{i}]')
        else: f.append(f'anullsrc=channel_layout=stereo:sample_rate=48000,atrim=duration={dur}[a{i}]')
    elapsed=sources[0][1]; lastv='v0'; lasta='a0'
    for i in range(1,len(sources)):
        elapsed-=a.transition_duration
        f.append(f'[{lastv}][v{i}]xfade=transition={a.transition}:duration={a.transition_duration}:offset={elapsed:.6f}[x{i}]')
        f.append(f'[{lasta}][a{i}]acrossfade=d={a.transition_duration}[ax{i}]')
        elapsed+=sources[i][1]; lastv=f'x{i}'; lasta=f'ax{i}'
    if a.music:
        f.append(f'[{len(sources)}:a]atrim=duration={elapsed},volume={a.music_volume},afade=t=in:st=0:d=1,afade=t=out:st={max(0,elapsed-1)}:d=1[m]')
        f.append(f'[{lasta}][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=.85:level=0[outa]'); lasta='outa'
    output=Path(a.output).resolve(); output.parent.mkdir(parents=True,exist_ok=True)
    if output in [Path(x[0]) for x in sources] or (a.music and output==Path(a.music).resolve()): raise ValueError('输出不能覆盖输入素材')
    cmd=[a.ffmpeg,'-hide_banner','-loglevel','error','-y']+inputs+['-filter_complex',';'.join(f),'-map',f'[{lastv}]','-map',f'[{lasta}]','-t',str(elapsed),'-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac','-movflags','+faststart',str(output)]
    run(cmd)
    print(json.dumps({'output':str(output),'duration':elapsed,'clips':len(sources),'transition':a.transition,'beat_sync_requested':a.beat_sync,'beat_aligned_transition_starts':aligned},ensure_ascii=False))

if __name__=='__main__': main()
