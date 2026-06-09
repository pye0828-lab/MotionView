"""앱 전역 상수 + 버전 결정 — 다른 모듈에서 from core.config import ... 로 참조."""
import os
import subprocess

APP_NAME = "MotionView"

# git tag(ver_*)로 버전을 얻지 못할 때 사용하는 정적 대안 버전.
# (.git 없음 + 빌드 시 생성되는 core/_version.py 도 없을 때만 이 값으로 폴백)
FALLBACK_VERSION = "0.0.1"

# 로딩 최대 행 수 — Excel 최대 행(2^20)과 동일 기준
MAX_LOAD_ROWS = 1024 * 1024   # 1,048,576


def get_app_version():
    """런타임 버전 결정 (3단 우선순위):
    1) .git 존재 시 현재 브랜치의 가장 최근 ver_* 태그
    2) 빌드 시 생성된 core/_version.py (exe 배포 — 런타임에 .git 없음)
    3) FALLBACK_VERSION 상수
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # 1) runtime git tag
    try:
        tag = subprocess.run(
            ["git", "describe", "--tags", "--match", "ver_*", "--abbrev=0"],
            cwd=root, capture_output=True, text=True, timeout=2,
        ).stdout.strip()
        if tag.startswith("ver_"):
            return tag[len("ver_"):]
    except Exception:
        pass
    # 2) build-baked version
    try:
        from core._version import APP_VERSION_BAKED
        if APP_VERSION_BAKED and APP_VERSION_BAKED != "none":
            return APP_VERSION_BAKED
    except Exception:
        pass
    # 3) source fallback
    return FALLBACK_VERSION


# 앱 전역에서 사용하는 최종 결정된 버전 (import 시 1회 계산)
APP_VERSION = get_app_version()
