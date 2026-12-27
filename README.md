<p align="center"><img src="Source/logo.svg" width="68" alt=""></p>

<h1 align="center">PulseLab</h1>

<p align="center">在 Windows 上把一首歌做成频谱、歌词与画面同步的 MP4。</p>
<p align="center"><a href="https://github.com/designex/PulseLab/releases/download/v0.0.9/PulseLab-v0.0.9-Windows-x64.zip"><strong>下载 Windows x64 便携版 · v0.0.9</strong></a>　·　<a href="docs/GUIDE.md">使用手册</a>　·　<a href="docs/BUILD.md">源码构建</a>　·　<a href="https://github.com/designex/PulseLab/releases">全部版本</a></p>

![PulseLab 编辑器，暮色湖畔背景上叠加环形频谱、文字和歌词](docs/screenshots/editor.png)

## 第一次使用

1. 打开 [Releases](https://github.com/designex/PulseLab/releases/tag/v0.0.9)，选择带 **Windows-x64** 的 ZIP 包。GitHub 自动生成的 Source code 压缩包仅供开发者使用。
2. 将整个 `PulseLab` 文件夹解压到本机可写目录，例如 `D:\PulseLab`。保留 `Runtime`，双击 `PulseLab.exe`。推荐 Windows 11 x64，使用 .NET Framework 4.8。无需另装 Python。
3. 先打开无声示例熟悉界面，或新建项目，导入一首自己的歌和一张背景图。点「添加图层」，添加频谱或唱片。
4. 有歌词原稿时，选中主音轨，在「音乐属性 → 识别歌词 → 原文对齐」粘贴歌词。试听校对后点「应用到时间轴」。也可以直接导入带时间码的歌词。
5. 按 `Ctrl+Shift+S` 备份含素材的 `.pulse` 工程，再点「导出视频」。第一次可选 1080p、30 fps、H.264、自动编码器。默认保存到 `Exports`。

> 首次导出 MP4 会提示联网准备 FFmpeg。只制作频谱视频无需下载大型识别模型。完整便携包约 470 MiB，含固定版 WebView2、Python 和 Whisper Tiny。

## 画面与声音

| 想做什么 | 在哪里操作 |
| --- | --- |
| 用音乐驱动画面 | 「添加图层」提供 14 个动效，包括环形频谱、柱状波形 V2、复古唱片、极光丝带与示波轨迹。 |
| 做唱片封面 | 从素材库选图或上传封面。自定义图片居中裁圆，中心无遮挡。可调盘标大小、转速、方向。 |
| 让波形跟随鼓点 | 柱状波形 V2 的中心保持固定，低频带动两侧同步拉伸。可开镜像，调间隔和辉光，选纯色或 23 组渐变。 |
| 调整图层与音乐 | 拖动、吸附、旋转、缩放或锁定对象。视频背景可循环。主音轨可调音量、淡入淡出和 EQ。 |
| 对齐或导出歌词 | 支持原文对齐、自动识别和逐句校对。支持 LRC、SRT、VTT 导入，以及逐句 LRC、逐字 LRC 和 SRT 导出。 |
| 输出视频 | 可选横屏、竖屏、方形或自定义尺寸，24–60 fps 多档帧率，H.264 或 H.265。支持 NVENC、QSV、AMF 和 CPU。 |

### 动效与图层

[![复古唱片与柱状波形 V2，右侧为参数和频谱配色](docs/screenshots/vinyl.png)](docs/screenshots/vinyl.png)

| [14 个动效](docs/screenshots/effects.png) | [歌词校对](docs/screenshots/lyrics.png) | [导出设置](docs/screenshots/export.png) |
| --- | --- | --- |
| ![动效菜单](docs/screenshots/effects.png) | ![原文对齐](docs/screenshots/lyrics.png) | ![MP4 输出](docs/screenshots/export.png) |

截图来自 v0.0.9 编辑器。歌词校对图使用示例时间码，展示编辑流程。

## 模型按需下载

音频在本机处理。打开编辑器不会下载大型权重。选择模型后，可点「下载模型」提前准备，或在第一次识别、对齐时确认下载。复用通过校验的本地文件。

| 选项 | 适用场景 | 模型大小约值 |
| --- | --- | ---: |
| Whisper Tiny | 不联网试用 CPU 自动识别 | 随包内置 |
| Qwen3-ASR 1.7B + ForcedAligner 0.6B | 中文转写和歌词原文对齐 | 6.54 GB |
| Whisper Small / Large-v3 | 多语言自动识别 | 484 MB / 3.09 GB |
| BS-RoFormer | 从混音分离人声，可改用已有干声 | 645 MB |
| SOFA 白烁普通话模型 | 可选歌声精校，仅限非商业使用 | 406 MB |

- 权重保存在程序目录的 `Models`，推理依赖安装到 `Runtime\Python`。高精度组合建议预留至少 25 GB 空间，实际占用取决于模型和 CPU / GPU 选项。
- 可选 ModelScope、HF-Mirror、Hugging Face 或仅用本地模型。Whisper 权重由 OpenAI 提供，SOFA 由 GitHub 提供。仅用本地模型限制权重下载，首次安装依赖仍可能需要联网。
- [下载与校验说明](docs/GUIDE.md#models) · [精确文件清单](Runtime/Editor/app/models.json) · [第三方组件](Runtime/Editor/licenses/components.txt) · [对齐组件与模型说明](Source/Alignment-NOTICES.txt)

## v0.0.9 更新

本版修复了唱片中心遮挡和 V2 横向摆动。14 个插件均支持整层与单项重置，图层、素材、属性和时间线可在各自区域滚动。[查看更新和升级方法](docs/RELEASE.md)

## 源码

桌面宿主位于 [Source](Source)，编辑器和本地处理引擎位于 [Runtime/Editor](Runtime/Editor)。仓库不收录完整运行库、用户工程与大型模型。构建步骤和离线检查见 [开发指南](docs/BUILD.md)。
