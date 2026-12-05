"""Run an already-installed local Whisper model; never download model or upload media."""
import argparse,json,shutil,subprocess,tempfile
from pathlib import Path

def stamp(t):
    n=round(max(0,t)*1000); return f'{n//3600000:02d}:{n//60000%60:02d}:{n//1000%60:02d},{n%1000:03d}'

def main():
    p=argparse.ArgumentParser(description='使用已有本地 Whisper 权重生成候选字幕')
    p.add_argument('--input',required=True);p.add_argument('--model',required=True,help='现有模型权重文件路径，禁止使用模型名称自动下载')
    p.add_argument('--output',required=True);p.add_argument('--language',default='zh');p.add_argument('--duration',type=float)
    p.add_argument('--ffmpeg',default=shutil.which('ffmpeg') or 'ffmpeg');a=p.parse_args()
    model=Path(a.model).resolve(); src=Path(a.input).resolve(); out=Path(a.output).resolve()
    if not model.is_file(): p.error('本地模型文件不存在')
    if src==out or model==out: p.error('字幕不能覆盖输入素材或模型')
    if a.duration is not None and a.duration<=0: p.error('duration 必须为正')
    import whisper
    with tempfile.TemporaryDirectory(prefix='easyvlog-asr-') as tmp:
        wav=Path(tmp)/'audio.wav'; cmd=[a.ffmpeg,'-hide_banner','-loglevel','error','-y','-i',str(src)]
        if a.duration: cmd+=['-t',str(a.duration)]
        cmd+=['-vn','-ac','1','-ar','16000',str(wav)];subprocess.run(cmd,check=True)
        model_obj=whisper.load_model(str(model),device='cpu')
        # Supply samples directly so Whisper does not spawn a different ffmpeg binary.
        import numpy as np, wave
        with wave.open(str(wav),'rb') as w: samples=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
        result=model_obj.transcribe(samples,language=a.language,fp16=False,word_timestamps=True,verbose=False)
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('w',encoding='utf8',newline='\n') as f:
        for i,s in enumerate(result['segments'],1): f.write(f"{i}\n{stamp(s['start'])} --> {stamp(s['end'])}\n{s['text'].strip()}\n\n")
    print(json.dumps({'output':str(out),'segments':len(result['segments']),'warning':'本地自动识别可能有错，须人工校对'},ensure_ascii=False))

if __name__=='__main__':main()
