"""Local media inspection and conservative draft planning, not semantic understanding."""
import argparse, json, re, shutil, subprocess
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description='本地生成候选剪辑方案')
    p.add_argument('--inputs',nargs='+',required=True); p.add_argument('--output',required=True)
    p.add_argument('--mode',choices=['auto','talking','vlog','product','beat'],default='auto')
    p.add_argument('--transcript'); p.add_argument('--music'); p.add_argument('--target',type=float,default=60)
    p.add_argument('--ffprobe',default=shutil.which('ffprobe') or 'ffprobe')
    args=p.parse_args()
    if args.target<=0: p.error('目标时长必须为正')
    sources=[]
    for raw in args.inputs:
        path=Path(raw).resolve()
        q=subprocess.run([args.ffprobe,'-v','error','-show_streams','-show_format','-of','json',str(path)],capture_output=True,text=True,check=True)
        data=json.loads(q.stdout); video=next((s for s in data['streams'] if s['codec_type']=='video'),None)
        if not video: raise ValueError(f'缺少视频流: {path}')
        sources.append({'path':str(path),'duration':float(data['format']['duration']),'width':video.get('width'),'height':video.get('height'),'audio':any(s['codec_type']=='audio' for s in data['streams'])})
    text=Path(args.transcript).read_text(encoding='utf-8-sig') if args.transcript else ''
    content=re.sub(r'\d|[\s:,\-\>]', '',text)
    if args.mode!='auto': mode=args.mode; confidence='用户指定'
    elif len(content)>60 and any(s['audio'] for s in sources): mode='talking'; confidence='字幕及音轨推测，需确认'
    elif len(sources)>1: mode='vlog'; confidence='多素材推测，需确认'
    else: mode='unknown'; confidence='信息不足，不自动认定视频类型'
    suggestions={'talking':['保留完整语句，检查长停顿','优先字幕和人声清晰','转场克制，重点词适度强调'], 'vlog':['按事件和素材时间先后组织镜头','音乐节奏可辅助切点，保留需要的环境声'], 'product':['保留展示、指令和动作结果','适当添加标签和局部放大，人工确认位置'], 'beat':['优先使用音乐节拍与镜头动作匹配','素材不足时缩短成片而不是机械重复'], 'unknown':['确认主题与剪辑模式，再决定切点']}
    beats=[]; analysis_note=[]
    if args.music:
        try:
            import librosa
            y,sr=librosa.load(args.music,sr=22050,mono=True,duration=args.target)
            tempo,frames=librosa.beat.beat_track(y=y,sr=sr,trim=False)
            beats=[round(float(t),3) for t in librosa.frames_to_time(frames,sr=sr)]
            analysis_note.append('节拍来自本机 Librosa，需结合内容确认。')
        except Exception as exc: analysis_note.append('节拍分析未运行：'+str(exc))
    try:
        import cv2
        for source in sources:
            cap=cv2.VideoCapture(source['path']); samples=[]; prev=None
            n=min(30,max(1,int(source['duration']//2)))
            for i in range(n):
                sec=(i+.5)*source['duration']/n; cap.set(cv2.CAP_PROP_POS_MSEC,sec*1000); ok,frame=cap.read()
                if not ok: continue
                g=cv2.cvtColor(cv2.resize(frame,(320,180)),cv2.COLOR_BGR2GRAY)
                row={'time':round(sec,2),'brightness':round(float(g.mean()),1),'sharpness':round(float(cv2.Laplacian(g,cv2.CV_64F).var()),1)}
                if prev is not None: row['difference']=round(float(cv2.absdiff(g,prev).mean()),1)
                samples.append(row); prev=g
            cap.release(); source['samples']=samples
        analysis_note.append('亮度、清晰度、相邻采样差异是启发式指标；不能证明抖动、重复或语义。')
    except ImportError: analysis_note.append('OpenCV 不可用，未做画面抽样。')
    transcript_candidates=[]; pause_candidates=[]
    if args.transcript and Path(args.transcript).suffix.lower()=='.srt':
        from easyvlog import read_srt
        cues=read_srt(args.transcript); group=None
        for a,b,t in cues:
            if group is None: group={'start':a,'end':b,'text':t}
            else: group['end']=b; group['text']+=t
            if re.search(r'[。？！.!?]$',t): transcript_candidates.append(group); group=None
        if group: transcript_candidates.append(group)
        for one,two in zip(cues,cues[1:]):
            if two[0]-one[1]>=1.2:
                pause_candidates.append({'start':one[1],'end':two[0],'reason':'字幕间隔较长，仅供核对，不代表音频静音'})
    result={'mode':mode,'confidence':confidence,'target_seconds':args.target,'sources':sources,'beat_seconds':beats,'editing_suggestions':suggestions[mode], 'transcript_sentence_candidates':transcript_candidates,'pause_review_candidates':pause_candidates,'limitations':analysis_note+['未自动确认语义、片段入出点和特效位置；应在查看或听审后确定。']}
    out=Path(args.output); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'plan':str(out.resolve()),'mode':mode,'confidence':confidence,'sources':len(sources),'beats':len(beats)},ensure_ascii=False))

if __name__=='__main__': main()
