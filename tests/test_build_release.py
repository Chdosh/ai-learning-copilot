from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import build_release  # noqa: E402
from app.services.update import ReleaseUpdateClient, UpdateInfo  # noqa: E402


def _fake_dist(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / build_release.MAIN_EXECUTABLE_NAME).write_bytes(b"fake-main-exe")
    (dist / build_release.UPDATER_EXECUTABLE_NAME).write_bytes(b"fake-updater-exe")
    # 模拟本机运行产生的 data/，它绝不能进入发布包
    (dist / "data").mkdir()
    (dist / "data" / "app.db").write_bytes(b"user-data")
    return dist


def _build(tmp_path: Path, version: str = "0.8.0") -> tuple[Path, Path]:
    return build_release.build_release(
        version=version,
        dist_dir=_fake_dist(tmp_path),
        output_dir=tmp_path / "release",
    )


def test_package_name_matches_release_layout(tmp_path: Path) -> None:
    package_path, _ = _build(tmp_path)
    assert package_path.name == "AI-Learning-Copilot-0.8.0-win-x64.zip"


def test_package_contains_required_files_without_data(tmp_path: Path) -> None:
    package_path, _ = _build(tmp_path)

    with zipfile.ZipFile(package_path) as archive:
        names = [item.filename for item in archive.infolist()]

    assert build_release.MAIN_EXECUTABLE_NAME in names
    assert build_release.UPDATER_EXECUTABLE_NAME in names
    assert build_release.LICENSE_NAME in names
    assert build_release.GUIDE_NAME in names
    assert not any(name.startswith("data/") for name in names)


def test_checksum_file_matches_package(tmp_path: Path) -> None:
    package_path, checksum_path = _build(tmp_path)

    digest = hashlib.sha256(package_path.read_bytes()).hexdigest()
    lines = checksum_path.read_text(encoding="utf-8").splitlines()

    assert len(lines) == 1
    assert lines[0].split() == [digest, package_path.name]


def test_missing_executable_fails_before_packaging(tmp_path: Path) -> None:
    dist = _fake_dist(tmp_path)
    (dist / build_release.UPDATER_EXECUTABLE_NAME).unlink()

    with pytest.raises(build_release.ReleaseError, match="缺少构建产物"):
        build_release.build_release(
            version="0.8.0", dist_dir=dist, output_dir=tmp_path / "release"
        )


def test_version_mismatch_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(build_release.ReleaseError, match="不一致"):
        build_release.build_release(
            version="9.9.9",
            dist_dir=_fake_dist(tmp_path),
            output_dir=tmp_path / "release",
        )


def test_current_repo_version_is_consistent() -> None:
    build_release.check_version_consistency(build_release.read_app_version())


def test_update_client_accepts_the_package(tmp_path: Path) -> None:
    package_path, _ = _build(tmp_path)
    ReleaseUpdateClient()._validate_package(package_path)


def test_update_client_reads_our_checksum(tmp_path: Path) -> None:
    package_path, checksum_path = _build(tmp_path)
    info = UpdateInfo(
        version="0.8.0",
        download_url=package_path.as_uri(),
        download_name=package_path.name,
        checksum_url=checksum_path.as_uri(),
    )

    expected = hashlib.sha256(package_path.read_bytes()).hexdigest()
    assert ReleaseUpdateClient()._read_expected_hash(info) == expected


