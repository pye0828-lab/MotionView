"""계측 플롯용 커스텀 아이템."""
from __future__ import annotations

from datetime import timedelta

import pyqtgraph as pg
from PySide6.QtCore import Qt


class TimeAxisItem(pg.AxisItem):
    """경과초(float) → 시각 문자열 X축."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.start_time = None

    def set_start_time(self, start_time):
        self.start_time = start_time

    def tickStrings(self, values, scale, spacing):
        if self.start_time is None:
            return super().tickStrings(values, scale, spacing)
        out = []
        for v in values:
            ts = self.start_time + timedelta(seconds=v)
            out.append(ts.strftime("%H:%M:%S"))
        return out


class CustomViewBox(pg.ViewBox):
    """플롯영역에서 X·Y 팬 + X 스크롤줌 + 최대 X범위 제한.

    드래그: X·Y 동시 팬. Y 델타는 y_drag_cb(dy_frac)로 보조축에 비례 전파.
    max_x_range=None 이면 제한 없음(데이터 로드 시 전체 span으로 설정 가능).
    """

    DEFAULT_MAX_X_RANGE = None  # 초. None=무제한

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.max_x_range = self.DEFAULT_MAX_X_RANGE
        self.y_drag_cb = None   # (dy_frac: float) -> None — Y팬 델타 보조축 전파용

    def mouseDragEvent(self, ev, axis=None):
        if ev.button() == Qt.MouseButton.LeftButton:
            if axis == 1:
                # Y축 레이블 영역 드래그 → Y 이동
                super().mouseDragEvent(ev, axis=1)
                return
            pos = ev.buttonDownPos()
            if self.sceneBoundingRect().contains(pos):
                # 플롯 영역 드래그 → X·Y 동시 이동
                ev.accept()
                old_y = self.viewRange()[1]
                super().mouseDragEvent(ev, axis)
                if ev.isFinish():
                    self._enforce_max_x_range()
                # Y 변화분을 보조축에 비례 전파
                new_y = self.viewRange()[1]
                old_span = old_y[1] - old_y[0]
                if self.y_drag_cb and old_span > 0:
                    dy_frac = (new_y[0] - old_y[0]) / old_span
                    if dy_frac != 0:
                        self.y_drag_cb(dy_frac)
            else:
                super().mouseDragEvent(ev, axis)
        else:
            super().mouseDragEvent(ev, axis)

    def wheelEvent(self, ev, axis=None):
        factor = 0.9 if ev.delta() > 0 else 1.1
        if axis == 1:
            # 좌측 Y축 영역 스크롤 → Y만 줌
            self.scaleBy(x=1.0, y=factor)
            ev.accept()
        elif self.sceneBoundingRect().contains(ev.pos()) or axis == 0:
            # 플롯 영역 / X축 영역: X만 줌 (Y는 각 축 영역에서 조절)
            center = self.mapSceneToView(ev.pos())
            self.scaleBy(x=factor, y=1.0, center=center)
            self._enforce_max_x_range()
            ev.accept()
        else:
            super().wheelEvent(ev, axis)

    def _enforce_max_x_range(self):
        if self.max_x_range is None:
            return
        x_min, x_max = self.viewRange()[0]
        if (x_max - x_min) > self.max_x_range:
            center = (x_min + x_max) / 2
            half = self.max_x_range / 2
            self.setXRange(center - half, center + half, padding=0)


class SideViewBox(pg.ViewBox):
    """우측 보조 Y축 전용 ViewBox.

    X는 main ViewBox에 링크, 자기 축 영역에서만 Y를 줌/팬한다.
    플롯영역 마우스 이벤트는 무시 → main(커서 등)이 처리하도록 양보.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setMouseEnabled(x=False, y=True)
        self.setZValue(-1)  # main 뒤에 두어 플롯영역 이벤트를 main이 먼저 받게
        self.y_link_cb = None  # 설정되면(그룹 연동 ON) 휠을 그룹 전체에 적용

    def wheelEvent(self, ev, axis=None):
        if axis == 1:
            factor = 0.9 if ev.delta() > 0 else 1.1
            if self.y_link_cb is not None:
                self.y_link_cb(factor)   # 그룹(메인 축) 줌 → 링크된 축 전파
            else:
                self.scaleBy(x=1.0, y=factor)
            ev.accept()
        else:
            ev.ignore()

    def mouseDragEvent(self, ev, axis=None):
        # 연동 OFF일 때만 축별 독립 Y팬. 연동 ON이면 메인 축으로만 팬.
        if axis == 1 and self.y_link_cb is None:
            super().mouseDragEvent(ev, axis=1)
        else:
            ev.ignore()


class OverviewViewBox(pg.ViewBox):
    """미니맵 전용 ViewBox — 클릭/드래그 위치를 nav_cb(x)로 전달해 메인 뷰 이동.

    LinearRegionItem은 시각 전용(non-movable). 탐색은 이 ViewBox가 전담.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.nav_cb = None   # (x: float) -> None
        self.zoom_cb = None  # (x: float, factor: float) -> None

    def mouseDragEvent(self, ev, axis=None):
        if ev.button() == Qt.MouseButton.LeftButton and self.nav_cb is not None:
            ev.accept()
            x = self.mapSceneToView(ev.pos()).x()
            self.nav_cb(x)
        else:
            ev.ignore()

    def mouseClickEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton and self.nav_cb is not None:
            ev.accept()
            x = self.mapSceneToView(ev.pos()).x()
            self.nav_cb(x)
        else:
            super().mouseClickEvent(ev)

    def wheelEvent(self, ev, axis=None):
        if self.zoom_cb is not None:
            factor = 0.9 if ev.delta() > 0 else 1.1
            x = self.mapSceneToView(ev.pos()).x()
            self.zoom_cb(x, factor)
            ev.accept()
        else:
            ev.ignore()
