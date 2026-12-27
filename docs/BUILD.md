# 从源代码构建 PulseLab

这里介绍如何重新编译 Windows 宿主，并将仓库里的前端与本地引擎一起装配到一个新目录。单纯使用软件时，下载 [Windows x64 便携包](https://github.com/designex/PulseLab/releases/tag/v0.0.9) 即可。

## 目录与依赖

| 相对路径 | 内容 |
| --- | --- |
| [Source/PulseLab.cs](../Source/PulseLab.cs) | .NET Framework 4.8、WinForms、WebView2、便携存储、任务进程、共享内存、视频编码 |
| [Runtime/Editor/app](../Runtime/Editor/app) | 编辑器、Canvas 绘制、音频分析、时间线、歌词校对、内置 Tiny Worker 及模型清单。前端脚本、样式和示例图嵌在 `index.html` 中 |
| [Runtime/Editor/engine](../Runtime/Editor/engine) | Python 依赖准备和权重校验、本地识别、人声分离、歌词时间匹配和可选精校 |
| [tools/assemble.py](../tools/assemble.py) | 从干净的便携 ZIP 提取运行依赖，验证哈希并组装发布目录 |
| [tools/runtime.sha256](../tools/runtime.sha256) | 外部组件版本的文件清单。包含 WebView2、CPython、Tiny 和浏览器推理库 |
| [Runtime/Editor/licenses](../Runtime/Editor/licenses) | 组件来源、许可文本和模型用途说明 |

## 在 Windows x64 上构建

1. 准备 .NET 8 或更新 SDK、.NET Framework 4.8 Targeting Pack、Windows PowerShell 5.1 及 Python 3.11 或更高版本。可用完整便携包内解压出的 `Runtime\Python\python.exe` 代替下方 `py -3.11`。
2. 将干净的 v0.0.9 Windows x64 ZIP 放在源码根目录的上一级。保留原压缩包，工具按白名单取出运行库并校验哈希。压缩包里的旧 EXE、应用代码和用户数据不会进入构建。
3. 在仓库根目录执行下列命令。请保留或移走已有的 `dist\PulseLab`，脚本遇到同名目录会停止。

```powershell
py -3.11 -B -m unittest discover -s tests -v
py -3.11 -B tools\assemble.py ..\PulseLab-v0.0.9-Windows-x64.zip --verify-only
py -3.11 -B tools\assemble.py ..\PulseLab-v0.0.9-Windows-x64.zip
.\dist\PulseLab\PulseLab.exe
```

装配脚本会在临时目录中运行 [Source/build.ps1](../Source/build.ps1)，将两份 WebView2 托管程序集作为资源内嵌，并保留与其版本配套的 x64 原生加载器。需要允许执行本地 PowerShell 脚本。仅检查依赖时，`--verify-only` 可在 Linux 上执行。

如只修改前端，可将仓库中改过的 `Runtime\Editor\app\index.html` 复制到单独解压的测试副本的相同位置，重启桌面程序。浏览器直接打开 HTML 无法完成需要桌面宿主的操作。

## 发布前核对

- 在一份尚未运行过的构建目录上打包，ZIP 内首层目录为 `PulseLab`。检查 `Models`、`Logs`、`Cache`、`Config`、`Projects` 与 `Exports` 仅含空目录。不要从正在使用的便携目录打包。
- 核对宿主、界面、下载器和版本信息。更换第三方组件时更新来源说明、许可文本与校验清单。
- 验证新建、保存、恢复、歌词导入、带图层预览、首次导出与取消，并在目标 Windows 和硬件编码设备上实测。
- 计算 ZIP 的 SHA-256，随版本一起发布。`SHA256.txt` 校验解压后的文件，首次安装可选组件会改变其中的运行库。
