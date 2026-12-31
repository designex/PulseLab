"""Build a Windows working copy from sources and a clean PulseLab runtime ZIP.

Only read pinned runtime components from the ZIP. Never import an existing
Projects, Models, Config, Cache or site-packages directory from a live install.
"""
import argparse
import lzma
import hashlib
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent
ASSETS = {
    "使用说明.txt", "模型手动下载清单.html",
    "Runtime/Editor/app/index.html", "Runtime/Editor/app/models.json",
    "Runtime/Editor/app/fonts/faces.css", "Runtime/Editor/engine/mandarin.json.gz",
    "Runtime/Editor/engine/lyric_sync.py", "Runtime/Editor/engine/process.py",
    "Runtime/Editor/engine/setup.py", "Runtime/Editor/engine/audio_cpp.py",
    "Runtime/Editor/engine/optimize.py", "Runtime/Editor/AudioCpp/LICENSE",
}
EMPTY = ("Models", "Projects/Profile", "Projects/Backups", "Config", "Exports",
         "Logs", "Cache/Temp", "Cache/WebView", "Cache/Jobs")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def restore(zip_path, stage=None):
    count = 0
    entries = (ROOT / "tools/runtime.sha256").read_text("utf-8").splitlines()
    with zipfile.ZipFile(zip_path) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("Duplicate ZIP paths")
        for row in entries:
            digest, name = row.split("  ", 1)
            if (not name.startswith("Runtime/") or ".." in PurePosixPath(name).parts
                    or "\\" in name or ":" in name):
                raise ValueError(name)
            with z.open("PulseLab/" + name) as src:
                if stage is None:
                    actual = hashlib.file_digest(src, "sha256").hexdigest()
                else:
                    dest = stage / name
                    dest.parent.mkdir(exist_ok=True, parents=True)
                    with dest.open("xb") as out:
                        shutil.copyfileobj(src, out, 1024 * 1024)
                    actual = sha(dest)
            if actual != digest:
                raise ValueError("Wrong runtime file: " + name)
            count += 1
    print("Verified runtime files:", count)


def extras(audio, stage=None):
    # Only copy binaries from the pinned audio.cpp package. Keep fonts offline.
    if sha(audio) != '3a80ed863d0e1fd348e27234ee64f9846135f12c135acd8e770a66658374e5b2':
        raise ValueError("Expected audio.cpp v0.9.10-preview Windows x64 Vulkan portable")
    with zipfile.ZipFile(audio) as z:
        for row in (ROOT / "tools/editor.sha256").read_text("utf-8").splitlines():
            digest, name = row.split("  ", 1)
            if ".." in name or chr(92) in name or not name.startswith(("Runtime/Editor/AudioCpp/", "Runtime/Editor/app/fonts/")):
                raise ValueError(name)
            if "/AudioCpp/" in name:
                data = z.read(PurePosixPath(name).name)
            elif name.endswith(("/15.ttf", "/21.ttf")):
                data = lzma.decompress((ROOT / (name + ".xz")).read_bytes())
            else:
                data = (ROOT / name).read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Wrong editor asset: " + name)
            if stage:
                target = stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)


def stage_sources(folder):
    paths = set(ASSETS)
    paths.update(p.relative_to(ROOT).as_posix()
                 for p in (ROOT / "Runtime/Editor/licenses").glob("*.txt"))
    for rel in sorted(paths):
        dest = folder / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / rel, dest)
    for name in EMPTY:
        (folder / name).mkdir(exist_ok=True, parents=True)


def build(folder):
    source = folder / "Source"
    source.mkdir()
    for name in ("build.ps1", "manifest.xml", "icon.ico", "PulseLab.cs"):
        shutil.copyfile(ROOT / "Source" / name, source / name)
    subprocess.run(["powershell.exe", "-NoProfile", "-File", str(source / "build.ps1")],
                   cwd=source, check=True)
    shutil.copyfile(source / "build/PulseLab.exe", folder / "PulseLab.exe")
    shutil.rmtree(source)
    manifest = "".join(sha(p) + "  " + p.relative_to(folder).as_posix() + "\n"
                       for p in sorted(folder.rglob("*")) if p.is_file())
    (folder / "SHA256.txt").write_text(manifest, encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtime", type=Path, help="v0.0.9 Windows x64 release ZIP")
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("audio", type=Path, help="audio.cpp v0.9.10-preview Windows x64 Vulkan portable ZIP")
    opts = parser.parse_args()
    if opts.verify_only:
        restore(opts.runtime)
        extras(opts.audio)
        return
    if os.name != "nt":
        parser.error("Build on Windows x64, or use --verify-only")
    dest = ROOT / "dist/PulseLab"
    if dest.exists():
        parser.error("Move dist/PulseLab to a safe location before building.")
    dest.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp) / "PulseLab"
        restore(opts.runtime, folder)
        extras(opts.audio, folder)
        stage_sources(folder)
        build(folder)
        folder.rename(dest)
    print("Built", dest / "PulseLab.exe")


if __name__ == "__main__":
    main()
