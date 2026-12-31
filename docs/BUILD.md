# 构建 PulseLab v0.0.22

在 Windows x64 上安装 Python 3.11 或更新版本、.NET 8 或更新版本 SDK 和 .NET Framework 4.8 Targeting Pack。将以下两个 ZIP 放在仓库外，保留原文件名，无需解压。

- [PulseLab v0.0.9 Windows x64](https://github.com/designex/PulseLab/releases/download/v0.0.9/PulseLab-v0.0.9-Windows-x64.zip) 提供固定版本的 WebView2、Python 和加载器。脚本只取清单中的运行组件，不使用旧版编辑器或启动程序。
- [audio.cpp v0.9.10-preview Windows x64 Vulkan portable](https://github.com/0xShug0/audio.cpp/releases/download/v0.9.10-preview/audio-v0.9.10-preview-bin-windows-x64-vulkan-portable.zip) 提供对齐引擎。脚本会校验压缩包及其中选用的二进制文件。

在仓库根目录执行以下 PowerShell 命令。示例假定两个文件均在下载文件夹。

```powershell
$base = "$HOME\Downloads\PulseLab-v0.0.9-Windows-x64.zip"
$audio = "$HOME\Downloads\audio-v0.9.10-preview-bin-windows-x64-vulkan-portable.zip"
py -3.11 tools/assemble.py $base $audio --verify-only
py -3.11 tools/assemble.py $base $audio
```

生成目录为 `dist/PulseLab`，运行其中的 `PulseLab.exe`。重新构建前请移走已有输出目录。校验清单见 `tools/runtime.sha256` 和 `tools/editor.sha256`。两份较大的字体文件采用 XZ 无损压缩，由构建脚本解压并校验。模型由软件按需下载，详见 [模型清单](../Runtime/Editor/app/models.json)。

## 回归测试

仓库根目录运行 `python tests/test_models.py` 验证模型清单、续传与校验。安装 numpy 后运行 `python engine_test.py` 检查时间戳处理。
安装 Python Playwright 并执行 `python -m playwright install chromium` 后，运行 `python test22.py` 检查歌词块操作。也可用环境变量 CHROME 指定 Chromium 可执行文件。完整字体测试请将测试脚本复制到构建后的便携目录再运行。
