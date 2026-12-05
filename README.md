# EasyVlog Skill

EasyVlog 是一个供 Codex 使用的视频剪辑 Skill。它根据每次提供的素材和要求，指导 Codex 在 Windows 本机分析和剪辑 Vlog、口播及演示视频。

## 使用

将本仓库中的 `SKILL.md`、`agents`、`scripts` 和 `references` 放入 Codex 的 `skills/easyvlog` 目录，或通过 Codex 的技能安装功能从 GitHub 安装。然后在新对话中使用，例如：

> 使用 `$easyvlog` 剪辑这个视频，保留完整语句，添加字幕和轻音乐。

Skill 优先使用本机已有的 FFmpeg、OpenCV、Librosa 和本地语音识别工具。它不附带这些程序、模型或音乐素材，需要先在本机准备相应工具。`scripts/` 提供本地方案生成、字幕及配乐包装、多片段转场、区域跟踪标注和变速工具；命令示例与限制见 [本地工具说明](references/local-tools.md)。安装时需保留整个仓库中的 `scripts`、`references`、`agents` 与 `SKILL.md`。

## 当前范围

- 本地处理视频、音频与画面分析；Codex 对话模型本身可能仍需联网。
- 根据内容选择切点，支持本地 MP4 导出；可编辑 CapCut 草稿需结合软件版本和实际兼容性验证。
- 口播语义、方言字幕、模糊、抖动和重复画面的自动识别仍可能出错，需要按任务检查。
- 跟踪区域需手动指定；逐字字幕时间为估算；效果烘焙进 MP4，不保证作为 CapCut 独立轨道编辑。

这是 Codex 的工作流程指引，不是独立桌面软件，也不保证所有剪辑步骤都能自动完成。
