## PulseLab v0.0.9 · Windows x64 便携版

下载附件 **PulseLab-v0.0.9-Windows-x64.zip**，完整解压后双击 `PulseLab.exe` 即可启动。无需旧版本。GitHub 自动附带的 Source code 仅供开发者使用。

### 本次更新

- **复古唱片**　换上自己的封面后，黑色轴孔和金属圈自动隐藏。移除图片可恢复默认红色盘标。
- **柱状波形 V2**　低频驱动整个波形向左右同步拉伸，中心固定。强度调至 0% 可固定宽度，最大拉伸量为初始宽度的 20%。
- **重置参数**　14 个动效都可恢复整层默认值，也可单独恢复某一项。整层重置保留唱片封面和图层可见性，支持 Ctrl+Z。
- **分区滚动**　图层列表、素材、属性和时间线各自滚动。轨道增多时，画布和时间标尺保持原位。

### 使用和升级

- 推荐 Windows 11 x64。请将整个文件夹放在可写的本机磁盘。首次导出按需获取 FFmpeg。
- 内置 Whisper Tiny。Qwen3-ASR、ForcedAligner、Whisper Small / Large-v3、人声分离与可选 SOFA 模型按使用需要下载到程序目录的 `Models`。仅做可视化无需下载这些权重。
- 升级前先按 `Ctrl+Shift+S` 备份工程。关闭旧版，将新版解压到另一文件夹，按需复制原 `Models`，然后在新版按 `Ctrl+O` 打开备份。先保留旧目录。
- 本版未签名。Windows 桌面和各品牌 GPU 硬件编码尚未实机验证。已在 Chromium 测试编辑和多轨布局，通过测试接口调用 FFmpeg 完成 H.264 / H.265 软件编码。

[使用手册与截图](https://github.com/designex/PulseLab/blob/v0.0.9/docs/GUIDE.md) · [构建说明](https://github.com/designex/PulseLab/blob/v0.0.9/docs/BUILD.md)

### 校验下载

在下载目录中运行 PowerShell 命令 `Get-FileHash .\PulseLab-v0.0.9-Windows-x64.zip -Algorithm SHA256`，将结果与附件 `.zip.sha256` 中的值比对。
