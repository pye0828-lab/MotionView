"""가속도 CSV 로더.

JapaneseBlackBeefData 형식(cow*.csv) 전용 1차 구현.
컬럼: TimeStamp_UNIX(ms), TimeStamp_JST, AccX, AccY, AccZ, Label
"""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

import numpy as np

JST = timezone(timedelta(hours=9))  # 데이터는 일본(JST) 수집


@dataclass
class LabelSegment:
    """연속된 동일 라벨 구간 (Predefined 라벨 영역 커서용)."""
    label: str
    i0: int      # 시작 샘플 인덱스
    i1: int      # 끝 샘플 인덱스(포함)
    t0: float    # 시작 경과초
    t1: float    # 끝 경과초


@dataclass
class Dataset:
    name: str                      # 파일 stem (예: cow1)
    ts_unix: np.ndarray            # int64, ms
    t: np.ndarray                  # float64, start 기준 경과초
    x: np.ndarray                  # AccX [g]
    y: np.ndarray                  # AccY [g]
    z: np.ndarray                  # AccZ [g]
    labels: np.ndarray            # str, 빈 문자열=무라벨
    start_dt: datetime             # 첫 샘플의 JST 시각
    file_rows: int = 0             # 파일 내 실제 총 행 수 (잘림 여부 판단용)
    segments: list[LabelSegment] = field(default_factory=list)

    @property
    def n(self) -> int:
        return self.t.size

    @property
    def nominal_rate(self) -> float:
        """전체 구간 평균 샘플레이트 [Hz]."""
        if self.n < 2:
            return 0.0
        span = self.t[-1] - self.t[0]
        return (self.n - 1) / span if span > 0 else 0.0


_CHUNK = 50_000  # 진행률 갱신 주기 (행 수)


def load_cow_csv(path: str,
                 progress_cb: Callable[[int, int], None] | None = None,
                 max_rows: int | None = None) -> Dataset:
    """cow*.csv 파일을 읽어 Dataset 반환.

    progress_cb(current_row, load_n) — 로딩 진행률 콜백 (선택).
    max_rows — 최대 로딩 행 수. None 이면 전체 로딩.
    """
    # 1) 전체 행 수 파악 (빠른 바이너리 스캔)
    with open(path, "rb") as f:
        file_rows = sum(1 for _ in f) - 1   # 헤더 제외

    load_n = file_rows if max_rows is None else min(file_rows, max_rows)
    if progress_cb:
        progress_cb(0, load_n)

    # 2) numpy 배열 사전 할당 후 직접 채움 — Python 객체 리스트 없음 → 종료 속도 개선
    ts_unix = np.empty(load_n, dtype=np.int64)
    x       = np.empty(load_n, dtype=np.float64)
    y       = np.empty(load_n, dtype=np.float64)
    z       = np.empty(load_n, dtype=np.float64)
    lbl_list: list[str] = []   # 라벨은 고유값 적고 짧아 리스트 유지

    actual = 0
    with open(path, "r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        next(reader)   # 헤더 스킵
        for i, row in enumerate(reader):
            if actual >= load_n:
                break
            try:
                ts_unix[actual] = int(row[0])
                x[actual]       = float(row[2])
                y[actual]       = float(row[3])
                z[actual]       = float(row[4])
                lbl_list.append(row[5].strip() if len(row) > 5 else "")
                actual += 1
            except (ValueError, IndexError):
                continue
            if progress_cb and i % _CHUNK == 0:
                progress_cb(i, load_n)

    # 파싱 실패 행이 있으면 실제 크기로 자름
    if actual < load_n:
        ts_unix = ts_unix[:actual]
        x = x[:actual]
        y = y[:actual]
        z = z[:actual]

    labels = np.array(lbl_list, dtype=str)
    labels = np.where(np.isin(labels, ("", "nan", "None")), "", labels)

    t = (ts_unix - ts_unix[0]) / 1000.0
    start_dt = datetime.fromtimestamp(ts_unix[0] / 1000.0, tz=JST)

    ds = Dataset(
        name=os.path.splitext(os.path.basename(path))[0],
        ts_unix=ts_unix, t=t, x=x, y=y, z=z, labels=labels,
        start_dt=start_dt, file_rows=file_rows,
    )
    ds.segments = _build_segments(labels, t)
    return ds


def _build_segments(labels: np.ndarray, t: np.ndarray) -> list[LabelSegment]:
    """연속된 동일 라벨(비어있지 않은)을 구간으로 묶는다."""
    segments: list[LabelSegment] = []
    n = labels.size
    i = 0
    while i < n:
        lab = labels[i]
        if lab == "":
            i += 1
            continue
        j = i
        while j + 1 < n and labels[j + 1] == lab:
            j += 1
        segments.append(LabelSegment(lab, i, j, float(t[i]), float(t[j])))
        i = j + 1
    return segments
