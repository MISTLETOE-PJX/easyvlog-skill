"""Trim only detected long silences; manual review remains essential."""
import argparse,json,re,shutil,subprocess
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description='检测并缩短长静音，适合口播候选粗剪')
    p.add_argument('--input',required=True);p.add_argument('--output',required=True)
    p.add_argument('--min-silence',type=float,default=1.2);p.add_argument('--keep-edge',type=float,default=.25);p.add_argument('--noise-db',type=float,default=-35)
    p.add_argument('--ffmpeg',default=shutil.which('ffmpeg') or 'ffmpeg');p.add_argument('--ffprobe',default=shutil.which('ffprobe') or 'ffprobe');a=p.parse_args()
    if a.min_silence<=0 or a.keep_edge<0 or 2*a.keep_edge>=a.min_silence: p.error('静音阈值和保留边缘参数不合理')
    src=Path(a.input).resolve();out=Path(a.output).resolve()
    if src==out: p.error('输出不能覆盖原素材')
    info=json.loads(subprocess.run([a.ffprobe,'-v','error','-show_streams','-show_format','-of','json',src],capture_output=True,text=True,check=True).stdout)
    if not any(s['codec_type']=='audio' for s in info['streams']):p.error('素材缺少声音')
    duration=float(info['format']['duration'])
    r=subprocess.run([a.ffmpeg,'-hide_banner','-i',src,'-af',f'silencedetect=noise={a.noise_db}dB:d={a.min_silence}','-f','null','-'],capture_output=True,text=True,check=True)
    starts=[float(x) for x in re.findall(r'silence_start: ([\d.]+)',r.stderr)]
    ends=[float(x) for x in re.findall(r'silence_end: ([\d.]+)',r.stderr)]
    if len(ends)<len(starts): ends.append(duration)
    removals=[(s+a.keep_edge,min(duration,e-a.keep_edge)) for s,e in zip(starts,ends) if e-s>=a.min_silence and e-s>2*a.keep_edge]
    spans=[];pos=0.0
    for s,e in removals:
        if s>pos+.04: spans.append((pos,s))
        pos=max(pos,e)
    if duration>pos+.04:spans.append((pos,duration))
    if not spans: raise ValueError('检测结果没有可保留的内容，未导出')
    filters=[]
    for i,(s,e) in enumerate(spans):
        filters.append(f'[0:v]trim=start={s}:end={e},setpts=PTS-STARTPTS[v{i}]')
        filters.append(f'[0:a]atrim=start={s}:end={e},asetpts=PTS-STARTPTS[a{i}]')
    pairs=''.join(f'[v{i}][a{i}]' for i in range(len(spans)))
    filters.append(f'{pairs}concat=n={len(spans)}:v=1:a=1[v][a]')
    out.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run([a.ffmpeg,'-hide_banner','-loglevel','error','-y','-i',src,'-filter_complex',';'.join(filters),'-map','[v]','-map','[a]','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac','-movflags','+faststart',out],check=True)
    report={'source_duration':duration,'removed_ranges':removals,'retained_ranges':spans,'warning':'静音不等于可删除的动作或内容，必须人工复查；字幕需要重生成或重新对齐。'}
    out.with_suffix('.cuts.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({'output':str(out),'removed_ranges':len(removals),'estimated_duration':round(sum(e-s for s,e in spans),3)},ensure_ascii=False))

if __name__=='__main__':main()
