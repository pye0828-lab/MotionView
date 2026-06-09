"""플롯 채널 정의.

기본: AccX/Y/Z. 파생: SVM=sqrt(x²+y²+z²).
모두 가속도(g) 동일 단위 → 단일 Y축. 수식 기반 파생 채널 확장 가능.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np


@dataclass
class Channel:
    key: str
    label: str        # 약칭 — 커서 영역·범례에 사용
    full_label: str   # 전체 이름 — 통계 영역 헤더에 사용
    color: str
    fn: Callable      # (Dataset) -> np.ndarray
    default_on: bool = True
    group: str = "acc"   # Y축 그룹 — 같은 group끼리만 동일 스케일(Y-Link)·공통 피팅


def _svm(ds) -> np.ndarray:
    return np.sqrt(ds.x ** 2 + ds.y ** 2 + ds.z ** 2)


# 표시 순서대로(범례·통계 위→아래). SVM=메인(좌측 Y축), 나머지=우측 개별 Y축.
# group: 같은 단위·비교 대상끼리 묶는다. 가속도 4채널은 모두 "acc"(단위 g).
# 나중에 온도/습도 추가 시 group="temp"/"hum" 등으로 분리 → 단위가 섞이지 않는다.
CHANNELS: list[Channel] = [
    Channel("svm", "SVM",  "Signal Vector Magnitude", "#FFAA00", _svm,            group="acc"),
    Channel("x",   "AccX", "Acceleration X",          "#FF5555", lambda ds: ds.x, group="acc"),
    Channel("y",   "AccY", "Acceleration Y",          "#55FF55", lambda ds: ds.y, group="acc"),
    Channel("z",   "AccZ", "Acceleration Z",          "#5599FF", lambda ds: ds.z, group="acc"),
]

# 메인(좌측 Y축) 채널 키. 나머지는 우측 개별 축.
# Y-Link는 이 채널의 group과 같은 우측축만 좌측 메인축에 스케일 연동한다.
MAIN_CHANNEL_KEY = "svm"


# 라벨(행동 코드)별 영역 색상. 자세한 의미는 references/JapaneseBlackBeefData.md.
LABEL_COLORS: dict[str, str] = {
    "RES": "#4C72B0",  # 서서 휴식
    "RUS": "#55A868",  # 서서 되새김질
    "MOV": "#C44E52",  # 이동
    "GRZ": "#8172B3",  # 방목 풀뜯기
    "SLT": "#CCB974",  # 소금 핥기
    "FES": "#64B5CD",  # 우사 사료
    "DRN": "#E377C2",  # 음수
    "LCK": "#7F7F7F",  # 핥기
    "REL": "#BCBD22",  # 누워서 휴식
    "URI": "#17BECF",  # 배뇨
    "ATT": "#FF7F0E",  # 공격
    "ESC": "#D62728",  # 도망
    "BMN": "#9467BD",  # 올라타임 당함
    "ETC": "#555555",  # 기타
}

DEFAULT_LABEL_COLOR = "#888888"


def label_color(code: str) -> str:
    return LABEL_COLORS.get(code, DEFAULT_LABEL_COLOR)
