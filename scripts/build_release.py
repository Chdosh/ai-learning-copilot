"""Portable 发布包组装与校验。

与 .github/workflows/release.yml 配套：PyInstaller 产出两个 EXE 之后，由本脚本
组装 ZIP、生成 SHA256SUMS.txt，并在打包前后做版本与内容校验。

约束来自 docs/UPDATE_RELEASE.md 与 app/services/update.py：

- ZIP 根目录必须同时包含主程序与独立更新器；
- ZIP 不得包含 data/；
- 资源名必须是 AI-Learning-Copilot-{version}-win-x64.zip；
- SHA256SUMS.txt 必须能按文件名找到对应哈希。

脚本本身是跨平台纯 Python，可以在非 Windows 环境用假 EXE 做契约测试
（见 tests/test_build_release.py）。
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
import zipfile
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent

MAIN_EXECUTABLE_NAME = "AI-Learning-Copilot.exe"
UPDATER_EXECUTABLE_NAME = "AI-Learning-Copilot-Updater.exe"
PACKAGE_SUFFIX = "win-x64.zip"
CHECKSUM_NAME = "SHA256SUMS.txt"
LICENSE_NAME = "LICENSE.txt"
GUIDE_NAME = "使用说明.txt"

# 随包分发的静态文件：仓库内路径 -> ZIP 内文件名
STATIC_FILES = {
    "LICENSE": LICENSE_NAME,
    "docs/PORTABLE_GUIDE.txt": GUIDE_NAME,
}


class ReleaseError(RuntimeError):
    """发布流程中可预期的失败，消息直接面向维护者。"""


def package_name(version: str) -> str:
    return f"AI-Learning-Copilot-{version}-{PACKAGE_SUFFIX}"


def _numeric_parts(version: str) -> tuple[str, str, str]:
    numeric = version.split("-", 1)[0]
    parts = numeric.split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        raise ReleaseError(f"版本号 {version} 不是 x.y.z 形式。")
    return parts[0], parts[1], parts[2]


def read_app_version(project_dir: Path = PROJECT_DIR) -> str:
    text = (project_dir / "app" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if match is None:
        raise ReleaseError("无法从 app/__init__.py 读取 __version__。")
    return match.group(1)


def check_version_consistency(version: str, project_dir: Path = PROJECT_DIR) -> None:
    """版本号在三处必须一致：发布 tag、app.__version__、assets/version_info.txt。

    预发布版本（如 0.9.0-beta.1）的 Windows 版本资源只能写数字部分，
    因此 version_info 只校验 x.y.z 前缀。
    """
    app_version = read_app_version(project_dir)
    if app_version != version:
        raise ReleaseError(
            f"app.__version__ ({app_version}) 与发布版本 ({version}) 不一致。"
        )

    major, minor, patch = _numeric_parts(version)
    info_path = project_dir / "assets" / "version_info.txt"
    if not info_path.is_file():
        raise ReleaseError(f"缺少版本资源文件：{info_path}")
    info = info_path.read_text(encoding="utf-8")

    filevers = re.search(r"filevers=\(([^)]*)\)", info)
    if filevers is None:
        raise ReleaseError("version_info.txt 缺少 filevers。")
    declared = tuple(
        part.strip() for part in filevers.group(1).split(",") if part.strip()
    )
    if declared != (major, minor, patch, "0"):
        raise ReleaseError(
            f"version_info.txt 的 filevers={declared} 与发布版本 {version} 不一致。"
        )

    expected_string = f"{major}.{minor}.{patch}.0"
    for field in ("FileVersion", "ProductVersion"):
        if f"StringStruct('{field}', '{expected_string}')" not in info:
            raise ReleaseError(
                f"version_info.txt 的 {field} 不是 {expected_string}。"
            )


def stage_payload(
    dist_dir: Path,
    staging_dir: Path,
    project_dir: Path = PROJECT_DIR,
) -> list[Path]:
    """把构建产物和静态文件收集到干净的 staging 目录。

    只从 dist_dir 取两个 EXE、从仓库取静态文件，因此本机运行生成的
    data/ 不可能进入发布包。
    """
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True)

    staged: list[Path] = []
    for name in (MAIN_EXECUTABLE_NAME, UPDATER_EXECUTABLE_NAME):
        source = dist_dir / name
        if not source.is_file():
            raise ReleaseError(f"缺少构建产物：{source}")
        target = staging_dir / name
        shutil.copy2(source, target)
        staged.append(target)

    for relative, packaged_name in STATIC_FILES.items():
        source = project_dir / relative
        if not source.is_file():
            raise ReleaseError(f"缺少随包文件：{source}")
        target = staging_dir / packaged_name
        shutil.copy2(source, target)
        staged.append(target)

    return staged


def build_package(staging_dir: Path, output_dir: Path, version: str) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / package_name(version)
    if target.exists():
        target.unlink()

    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(staging_dir.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(staging_dir).as_posix())
    return target


def verify_package(package_path: Path) -> list[str]:
    """校验发布包内容，返回 ZIP 内文件名列表。"""
    try:
        with zipfile.ZipFile(package_path) as archive:
            if archive.testzip() is not None:
                raise ReleaseError("发布 ZIP 损坏。")
            names = [
                item.filename.replace("\\", "/")
                for item in archive.infolist()
                if not item.is_dir()
            ]
    except zipfile.BadZipFile as exc:
        raise ReleaseError("发布包不是有效的 ZIP 文件。") from exc

    basenames = {Path(name).name.lower() for name in names}
    required = (
        MAIN_EXECUTABLE_NAME,
        UPDATER_EXECUTABLE_NAME,
        LICENSE_NAME,
        GUIDE_NAME,
    )
    missing = [name for name in required if name.lower() not in basenames]
    if missing:
        raise ReleaseError(f"发布包缺少文件：{', '.join(missing)}")

    for name in names:
        parts = [part.lower() for part in Path(name).parts]
        if "data" in parts or "__macosx" in parts:
            raise ReleaseError(f"发布包包含不允许的路径：{name}")

    return names


def write_checksums(paths: list[Path], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    lines = []
    for path in paths:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"{digest}  {path.name}")
    target = output_dir / CHECKSUM_NAME
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def build_release(
    version: str,
    dist_dir: Path,
    output_dir: Path,
    project_dir: Path = PROJECT_DIR,
) -> tuple[Path, Path]:
    check_version_consistency(version, project_dir)

    staging_dir = output_dir / "staging"
    try:
        stage_payload(dist_dir, staging_dir, project_dir)
        package_path = build_package(staging_dir, output_dir, version)
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)

    verify_package(package_path)
    checksum_path = write_checksums([package_path], output_dir)
    return package_path, checksum_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="组装并校验 Portable 发布包")
    parser.add_argument("--version", required=True, help="发布版本号，不带 v 前缀")
    parser.add_argument("--dist", default="dist", help="PyInstaller 输出目录")
    parser.add_argument("--out", default="release", help="发布包输出目录")
    args = parser.parse_args(argv)

    try:
        package_path, checksum_path = build_release(
            version=args.version,
            dist_dir=Path(args.dist),
            output_dir=Path(args.out),
        )
    except ReleaseError as exc:
        print(f"发布失败：{exc}", file=sys.stderr)
        return 1

    print(f"发布包：{package_path}")
    print(f"校验文件：{checksum_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
