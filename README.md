<p align="center"><img src="Source/logo.svg" width="68" alt=""></p>

<h1 align="center">PulseLab · v0.0.22 源码</h1>

<p align="center">在 Windows 上把一首歌做成频谱、歌词与画面同步的 MP4。</p>
<p align="center"><a href="https://github.com/designex/PulseLab/releases/download/v0.0.9/PulseLab-v0.0.9-Windows-x64.zip"><strong>历史便携版 Windows x64 · v0.0.9</strong></a>　·　<a href="docs/GUIDE.md">使用手册</a>　·　<a href="docs/BUILD.md">源码构建</a>　·　<a href="https://github.com/designex/PulseLab/releases">全部版本</a></p>

![PulseLab 编辑器，暮色湖畔背景上叠加环形频谱、文字和歌词](docs/screenshots/editor.png)

## 使用 v0.0.22

按照[构建说明](docs/BUILD.md)生成 Windows x64 便携目录。页面上方的 v0.0.9 下载链接指向旧版程序，构建脚本从中提取运行组件。

1. 将音乐添加到时间线，等待时长加载完成。点击空歌词轨导入 LRC，或在音乐属性里打开「AI 对齐歌词」粘贴原文。
2. 点击歌词块，拖动左右边缘调整时间。跨过曲末的歌词块可从歌曲末端向左拖动。选中后按 Delete 只删除该块，Ctrl+Z 撤销。
3. 多句模式下，拖动青绿色条的两端控制整段显示范围。淡入淡出默认各 500 毫秒。
4. 添加背景、文字、频谱或复古 CD V2，预览后导出视频。详见[使用手册](docs/GUIDE.md)。

## 画面与声音

| 想做什么 | 在哪里操作 |
| --- | --- |
| 用音乐驱动画面 | 「添加图层」提供多种动效，包括环形频谱、柱状波形 V2、复古唱片、极光丝带与示波轨迹。 |
| 做唱片封面 | 从素材库选图或上传封面。自定义图片居中裁圆，可调中心孔和内外圈。可调盘标大小、转速、方向。 |
| 让波形跟随鼓点 | 柱状波形 V2 的中心保持固定，低频带动两侧同步拉伸。可开镜像，调间隔和辉光，选纯色或 23 组渐变。 |
| 调整图层与音乐 | 拖动、吸附、旋转、缩放或锁定对象。视频背景可循环。主音轨可调音量、淡入淡出和 EQ。 |
| 对齐或导出歌词 | 支持原文对齐、逐字时间标记和逐句校对。支持 LRC、SRT、VTT 导入，以及逐句 LRC、逐字 LRC 和 SRT 导出。 |
| 输出视频 | 可选横屏、竖屏、方形或自定义尺寸，24–60 fps 多档帧率，H.264 或 H.265，可选 VBR。支持 NVENC、QSV、AMF 和 CPU。 |

### 动效与图层

[![复古唱片与柱状波形 V2，右侧为参数和频谱配色](docs/screenshots/vinyl.png)](docs/screenshots/vinyl.png)

| [14 个动效](docs/screenshots/effects.png) | [歌词校对](docs/screenshots/lyrics.png) | [导出设置](docs/screenshots/export.png) |
| --- | --- | --- |
| ![动效菜单](docs/screenshots/effects.png) | ![原文对齐](docs/screenshots/lyrics.png) | ![MP4 输出](docs/screenshots/export.png) |

截图来自 v0.0.9 编辑器。歌词校对图使用示例时间码，展示编辑流程。

## 模型按需下载

导入已有时间码的歌词无需下载模型。原文逐字对齐由 audio.cpp 运行 Qwen3-ForcedAligner-0.6B Q8_0，约 1.14 GB。启用人声分离会额外使用约 645 MB 的 BS-RoFormer EP317。模型文件、来源及校验值见[模型清单](Runtime/Editor/app/models.json)。请保留 [组件许可](Runtime/Editor/licenses) 和 [audio.cpp 许可](Runtime/Editor/AudioCpp/LICENSE)。
