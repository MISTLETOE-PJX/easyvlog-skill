# 本地工具

- `scripts/vendor/video-teardown/teardown.py 参考视频.mp4 -o 新目录 --frame-width 640 --frames-per-shot 1` 生成镜头和节奏候选、`manifest.json`、时间线以及关键帧拼图。需要 Python 内的 NumPy 和 Pillow，FFmpeg 及 ffprobe 放在当前进程 PATH。上游 [RomanSlack/video-teardown](https://github.com/RomanSlack/video-teardown/tree/b044873ac0e9e0024898a5e865f78cacda8c9c80) 按 MIT 许可证原样收录脚本，版权及许可在其目录内。报告会包含本机路径、画面和可能的音频，请留在本机。边界可能包括运镜和叠化，需要对照时间线复核；脚本默认会把长镜头再分节拍段。
- `scripts/cover.py --video 成片.mp4 --output 新封面.png --title 标题 --subtitle 副标题` 用成片的实际画面生成 1920×1080 PNG，支持 `--at` 指定秒数。需要 NumPy、Pillow、FFmpeg 和 ffprobe，默认使用 Windows 微软雅黑。可以通过 `--font` 指定另一款本地中文字体。用脸和主体位置复核封面选帧，必要时换帧。
- `scripts/review_speech.py --words 本地词时间.words.json --output 口播审核.json` 标注词时间空档、低置信度和邻近重复词候选。检查原声和画面后再取舍，工具不会替用户删除片段。

这些脚本是可组合的工具，不是自动理解全部素材的剪辑师。先运行 `python scripts/<脚本名> --help`。需要 Python 和 FFmpeg/ffprobe；方案分析、节拍和跟踪需要本地 OpenCV、NumPy 或 Librosa。缺失时检查现有环境，再按用户要求确定安装方案。可用 `--ffmpeg`、`--ffprobe` 传入程序绝对路径；输入输出使用独立文件。

- `plan.py --inputs 视频.mp4 --transcript 字幕.srt --music 配乐.mp3 --output 方案.json`：只读素材属性，抽样亮度/清晰度与差异，检测音乐节拍，将字幕分句及较长间隔列为候选。`--mode talking|vlog|product|beat` 指定类型；自动判断只有有限线索，不确定时返回 `unknown` 或提示需确认。
- `transcribe.py --input 视频.mp4 --model 已下载模型.pt --output 候选字幕.srt`：通过本地已安装的 OpenAI Whisper 和指定的本地权重生成短句 SRT、带词时间的 JSON 和动态 ASS；不自动下载权重，不覆盖已有字幕。识别内容及词级时间均为模型估计，方言和专有名词必须检查。
- `remove_pauses.py --input 原声口播.mp4 --output 粗剪.mp4`：按音频静音指标缩短长停顿，输出保留和删除区间的 JSON。应在添加背景音乐前处理；静音不等于无动作或无意义，必须检查，不适合盲剪操作演示。剪后重新生成或对齐字幕。
- `easyvlog.py --input 视频.mp4 --output 成片.mp4 --subtitles 字幕.srt --music 配乐.mp3 --title 标题 --end-title 片尾 --keyword 关键词 --motion --duck --auto-contrast`：字幕重排、重点词颜色、字幕缩放淡入、片头片尾、轻微中心推拉、基础调色和人声触发的音乐避让；`--denoise`、`--voice-normalize` 按需启用，`--sfx 音频 --sfx-at 秒数` 添加音效，`--vignette --grain 3` 添加暗角和轻微颗粒。字幕重分段的时间是按文字长度估算，`--karaoke` 的逐字时间也只是估算；均需听审。`--keyword` 可重复使用；同时指定 `--karaoke` 时优先关键词效果。
- `assemble.py --inputs 镜头1.mp4 镜头2.mp4 --output 成片.mp4 --music 配乐.mp3 --beat-sync --transition fade`：多个片段使用交叉淡化并混合原声、音乐。其他转场：`smoothleft`、`smoothright`、`wipeleft`、`wiperight`、`slideleft`、`slideright`、`fadeblack`、`fadewhite`。`--beat-sync` 需要 Librosa，实际成功对齐的转场起点由 JSON 输出列出。按片段顺序截取开头，需先依据内容准备镜头，不负责语义筛选。
- `track_label.py --input 视频.mp4 --output 标注.mp4 --rect x,y,宽,高 --label 名称 --duration 8`：用本地光流跟踪人工指定区域，默认显示轻量半透明标签和细引导线，不绘制跟踪框。跟踪不保证识别的是目标，可能漂移、遮挡失效；数值成功率不等于视觉准确率，必须复看。只有确实需要解释画面时才加标注，并根据主体与背景调整位置与色彩。
- `retime.py --input 视频.mp4 --output 成片.mp4 --speed 1.2`：恒定变速并尝试保持音高。支持 0.5–2 倍；语音和动作是否适合加速须按内容判断。

`assemble.py` 还支持 JPEG、PNG、BMP、WebP 图片作为静态镜头；图片默认按 `--seconds-per-shot` 显示。

用户允许参考影视飓风素材库时，可从 https://www.ysjf.com/materialLibrary 查看；只使用具体条目实际授予的权限，不把整站素材都默认为可商用或可再分发，不把账户授权文件、下载素材上传到公共仓库。需要登录或指定授权时请用户自行处理；不进行绕过。

字幕文字颜色可根据字幕区域抽样的总体亮度选深或浅色并加描边，无法保证每一帧可读。当前字幕和视觉效果均烘焙到 MP4，SRT 另存；不能声称它们是 CapCut 中可单独编辑的轨道。转场不包含自动遮挡分割；局部放大跟随、精确逐字对齐、可靠语义级自动剪辑尚未验证。短句重排、动作连续、人声混音、目标跟踪和转场观感须人工复核。

本地桌面版可额外生成剪辑方案和技术质检报告，并可通过已安装的离线视觉模型对抽样画面做辅助分析；其模型评分未经校准，不能独立决定删片。桌面版运行环境和模型不包含在该 Skill 仓库中，使用前须检查本机是否完整安装。

单条演示如需要压到指定时长，先确认第一条口令到最后动作结束的连续源区间。在桌面版“完整保留区间”填入起止秒数，最多用 1.2 倍速保留整段。用脚本时先按确认区间截取，再用 `retime.py` 同步变速视频和声音，字幕按变速后的原声重新生成。压缩空间不够时允许超过时长。对于需要继续在 CapCut 调字幕的用户，交付一份没有烧录台词的 MP4 和同时间线的 SRT。CapCut 桌面版可单独导入 SRT，原始剪辑轨需另行重建。参见 [CapCut 官方导入字幕说明](https://www.capcut.com/help/how-to-import-subtitles)。
