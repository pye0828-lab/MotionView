"""
MotionView - Acceleration Sensor Visualization Tool

가속도(3축) 데이터 시각화 + 라벨 영역 표시 + 사용자 커서.
"""
import csv
import math
import os
import sys
import webbrowser
from datetime import timedelta

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QFrame, QGroupBox, QHBoxLayout, QLabel,
    QMainWindow, QMessageBox, QProgressBar, QScrollArea, QTabWidget,
    QVBoxLayout, QWidget,
)

from core.channels import CHANNELS, MAIN_CHANNEL_KEY, label_color
from core.config import APP_NAME, APP_VERSION, MAX_LOAD_ROWS
from core.data_loader import Dataset, load_cow_csv
from ui.plot_items import CustomViewBox, OverviewViewBox, SideViewBox, TimeAxisItem
from ui.theme_manager import ThemeManager


class FileSplitterThread(QThread):
    """CSV 파일을 MAX_LOAD_ROWS 단위로 분할. 백그라운드 실행."""
    progress       = Signal(int, int)   # (current_row, total_rows)
    finished_ok    = Signal(list)       # 생성된 파일 경로 목록
    error_occurred = Signal(str)

    def __init__(self, path: str, max_rows: int, parent=None):
        super().__init__(parent)
        self.path = path
        self.max_rows = max_rows

    def run(self):
        try:
            self.finished_ok.emit(self._split())
        except Exception as e:
            self.error_occurred.emit(str(e))

    def _split(self) -> list[str]:
        stem, ext = os.path.splitext(self.path)
        with open(self.path, "rb") as f:
            total = sum(1 for _ in f) - 1
        self.progress.emit(0, total)

        created: list[str] = []
        part = 1
        rows_written = 0

        with open(self.path, "r", encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            header = next(reader)
            out_path = f"{stem}_step{part}{ext}"
            out_f = open(out_path, "w", encoding="utf-8", newline="")
            writer = csv.writer(out_f)
            writer.writerow(header)

            for i, row in enumerate(reader):
                if rows_written >= self.max_rows:
                    out_f.close()
                    created.append(out_path)
                    part += 1
                    out_path = f"{stem}_step{part}{ext}"
                    out_f = open(out_path, "w", encoding="utf-8", newline="")
                    writer = csv.writer(out_f)
                    writer.writerow(header)
                    rows_written = 0
                writer.writerow(row)
                rows_written += 1
                if i % 50_000 == 0:
                    self.progress.emit(i, total)

            out_f.close()
            created.append(out_path)

        return created


class CsvLoaderThread(QThread):
    """CSV 로드를 백그라운드에서 실행. UI 블로킹 방지."""
    finished_ok    = Signal(object)     # Dataset
    error_occurred = Signal(str)
    progress       = Signal(int, int)   # (current_row, total_rows)

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.path = path

    def run(self):
        try:
            self.finished_ok.emit(
                load_cow_csv(self.path,
                             progress_cb=self.progress.emit,
                             max_rows=MAX_LOAD_ROWS))
        except Exception as e:
            self.error_occurred.emit(str(e))

pg.setConfigOptions(antialias=False, foreground="#dddddd")


class MainWindow(QMainWindow):
    _OVERVIEW_MIN_PX = 8   # 미니맵 영역 최소 시각 폭(px) — 더 좁아지면 강제 확장

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1280, 720)

        self.ds: Dataset | None = None
        self.curves: dict[str, pg.PlotDataItem] = {}
        self._ch_visible: dict[str, bool] = {ch.key: ch.default_on for ch in CHANNELS}
        self.side_vbs: dict[str, SideViewBox] = {}   # 우측 채널 키 -> ViewBox
        self.side_axes: dict[str, pg.AxisItem] = {}  # 우측 채널 키 -> AxisItem
        self.label_regions: list[pg.LinearRegionItem] = []
        self.label_texts: list[pg.TextItem] = []
        self.cursor_a: pg.InfiniteLine | None = None
        self.cursor_b: pg.InfiniteLine | None = None
        self._loader: CsvLoaderThread | None = None

        self._x_locked = True   # X All ON 상태
        self._y_locked = True   # Y All ON 상태
        self._y_link = False    # 그룹 Y축 동일 스케일 연동
        self._in_reset = False  # 프로그래밍 range 변경 중 — signal 무시 플래그
        self._in_sync = False   # 메인뷰 ↔ 미니맵 동기화 중 — 피드백 루프 방지

        self._overview_region: pg.LinearRegionItem | None = None
        self._overview_curves: dict[str, pg.PlotDataItem] = {}

        # Status bar + progress bar
        self._progress_bar = QProgressBar()
        self._progress_bar.setMaximumWidth(200)
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setVisible(False)
        self.statusBar().addPermanentWidget(self._progress_bar)
        self.statusBar().showMessage("Ready")

        self._build_menu()
        self._build_toolbar()
        self._build_ui()

    # ---------- 메뉴 ----------
    def _build_menu(self):
        m = self.menuBar().addMenu("File")
        act_open = QAction("Open CSV...", self)
        act_open.setShortcut("Ctrl+O")
        act_open.triggered.connect(self.open_file)
        m.addAction(act_open)
        m.addSeparator()
        act_quit = QAction("Quit", self)
        act_quit.setShortcut("Ctrl+Q")
        act_quit.triggered.connect(self.close)
        m.addAction(act_quit)

        h = self.menuBar().addMenu("Help")
        act_help = QAction("MotionView Help", self)
        act_help.setShortcut("F1")
        act_help.triggered.connect(self._open_help)
        h.addAction(act_help)
        h.addSeparator()
        act_folder = QAction("Open App Folder", self)
        act_folder.triggered.connect(self._open_app_folder)
        h.addAction(act_folder)

    def _open_help(self):
        # frozen(PyInstaller): exe 옆 / dev: 소스 파일 옆
        base = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) \
               else os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(base, "help", "index.html")
        webbrowser.open(f"file:///{path.replace(os.sep, '/')}")

    def _open_app_folder(self):
        if getattr(sys, "frozen", False):
            folder = os.path.dirname(sys.executable)   # exe 위치
        else:
            folder = os.path.dirname(os.path.abspath(__file__))
        os.startfile(folder)

    # ---------- 툴바 ----------
    def _build_toolbar(self):
        toolbar = self.addToolBar("View Controls")
        toolbar.setMovable(False)
        toolbar.setStyleSheet("""
            QToolButton:checked {
                background-color: #0078d4;
                color: #ffffff;
                border-radius: 3px;
            }
            QToolButton:checked:hover {
                background-color: #106ebe;
                border-radius: 3px;
            }
        """)

        # 커서 enable (checkable)
        self.act_cursor = QAction("⊕ Cursor", self)
        self.act_cursor.setCheckable(True)
        self.act_cursor.setChecked(False)
        self.act_cursor.setToolTip("Enable user cursor")
        self.act_cursor.toggled.connect(self._toggle_cursor)
        toolbar.addAction(self.act_cursor)

        # 라벨 영역 표시 (checkable)
        self.act_labels = QAction("⊞ Labels", self)
        self.act_labels.setCheckable(True)
        self.act_labels.setChecked(True)
        self.act_labels.setToolTip("Show/hide label regions")
        self.act_labels.setEnabled(False)
        self.act_labels.toggled.connect(self._toggle_labels)
        toolbar.addAction(self.act_labels)

        # 미니맵 (checkable) — 전체 데이터 축소 + 현재 뷰 위치 표시
        self.act_overview = QAction("▭ MiniMap", self)
        self.act_overview.setCheckable(True)
        self.act_overview.setChecked(False)
        self.act_overview.setToolTip("현재 뷰 위치를 미니맵으로 표시 (끄면 플롯 영역 확장)")
        self.act_overview.setEnabled(False)
        self.act_overview.toggled.connect(self._toggle_overview)
        toolbar.addAction(self.act_overview)

        # 그룹 Y축 동일 스케일 연동 (checkable) — 같은 단위(g) 채널 비교용
        self.act_ylink = QAction("⇕ Y-Link", self)
        self.act_ylink.setCheckable(True)
        self.act_ylink.setChecked(False)
        self.act_ylink.setToolTip("그룹 Y축을 동일 스케일로 연동 (값 비교용)")
        self.act_ylink.toggled.connect(self._toggle_ylink)
        toolbar.addAction(self.act_ylink)

        toolbar.addSeparator()

        # X축 전체 — ON: 현재 X가 초기 상태와 일치 / OFF: 사용자가 X를 이동
        self.act_x_all = QAction("⮂ X All", self)
        self.act_x_all.setCheckable(True)
        self.act_x_all.setChecked(True)
        self.act_x_all.setToolTip("X축 초기 스케일로 복귀 (ON=현재 X 피팅 상태)")
        self.act_x_all.triggered.connect(lambda _: self._fit_x_all())
        toolbar.addAction(self.act_x_all)

        self.act_y_all = QAction("⮃ Y All", self)
        self.act_y_all.setCheckable(True)
        self.act_y_all.setChecked(True)
        self.act_y_all.setToolTip("현재 X 구간 기준 Y 피팅 (ON=Y 피팅 상태)")
        self.act_y_all.triggered.connect(lambda _: self._fit_y_view())
        toolbar.addAction(self.act_y_all)

        self.act_xy = QAction("⤢ XY", self)
        self.act_xy.setCheckable(True)
        self.act_xy.setChecked(True)
        self.act_xy.setToolTip("X·Y 전체 기준 동시 복귀 (ON=X·Y 모두 피팅 상태)")
        self.act_xy.triggered.connect(lambda _: self._fit_xy())
        toolbar.addAction(self.act_xy)

    # ---------- UI 구성 ----------
    def _build_ui(self):
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(4, 4, 4, 4)

        root.addWidget(self._build_info_panel())

        self.tab_widget = QTabWidget()
        self.tab_widget.addTab(self._build_raw_tab(), "Raw")
        root.addWidget(self.tab_widget, stretch=1)

        self.setCentralWidget(central)

    def _build_raw_tab(self) -> QWidget:
        """Raw 탭: 메인 플롯 + 미니맵 컨테이너."""
        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(2)
        vbox.addWidget(self._build_plot(), stretch=1)
        self.overview_widget = self._build_overview()
        self.overview_widget.setVisible(False)
        vbox.addWidget(self.overview_widget)
        return container

    def _build_overview(self) -> pg.PlotWidget:
        """전체 데이터 미니맵 — LinearRegionItem(시각 전용) + OverviewViewBox(탐색)."""
        ovb = OverviewViewBox()
        ovb.nav_cb = self._overview_nav_to_x
        ovb.zoom_cb = self._overview_zoom_at_x
        w = pg.PlotWidget(viewBox=ovb)
        w.setBackground('#111111')
        w.setFixedHeight(65)
        w.hideAxis('left')
        w.getAxis('bottom').setHeight(14)

        ovb.setMouseEnabled(x=False, y=False)
        ovb.disableAutoRange()
        ovb.setXRange(0, 100, padding=0)
        ovb.setYRange(0, 4, padding=0)
        ovb.setLimits(xMin=0)

        # movable=False — 탐색은 OverviewViewBox 드래그/클릭으로만
        self._overview_region = pg.LinearRegionItem(
            values=(0, 100),
            brush=pg.mkBrush(100, 160, 220, 40),
            pen=pg.mkPen('#6699cc', width=1),
            movable=False,
        )
        w.addItem(self._overview_region)
        return w

    def _build_info_panel(self) -> QWidget:
        outer = QFrame()
        outer.setFrameShape(QFrame.StyledPanel)
        outer.setFixedWidth(230)
        outer_lay = QVBoxLayout(outer)
        outer_lay.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)

        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setAlignment(Qt.AlignTop)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)

        # Statistics 그룹 (항상 상단 표시)
        self.grp_stats = self._build_stats_group()
        lay.addWidget(self.grp_stats)

        # Cursor A/B 그룹 (커서 enable 시에만 표시)
        self.cursor_labels: dict[str, dict[str, QLabel]] = {}
        self.grp_cursor_a = self._build_cursor_group("A", "#ffdd44")
        self.grp_cursor_b = self._build_cursor_group("B", "#55aaff")
        lay.addWidget(self.grp_cursor_a)
        lay.addWidget(self.grp_cursor_b)
        self.grp_cursor_a.setVisible(False)
        self.grp_cursor_b.setVisible(False)

        lay.addStretch()
        scroll.setWidget(inner)
        outer_lay.addWidget(scroll)
        return outer

    def _build_stats_group(self) -> QGroupBox:
        """Statistics (A to B) 그룹박스 생성."""
        box = QGroupBox("Statistics (A to B)")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(6, 14, 6, 6)
        lay.setSpacing(2)

        SS_SMALL    = "font-size:11px;"
        SS_TINY     = "font-size:10px;"
        SS_DIM      = "font-size:11px; color:#999;"
        SS_TINY_DIM = "font-size:10px; color:#888;"

        self.stats_labels: dict[str, QLabel] = {}

        for key, text in [("time_a", "Time A"), ("time_b", "Time B")]:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            n = QLabel(text); n.setFixedWidth(48); n.setStyleSheet(SS_DIM)
            v = QLabel("-"); v.setStyleSheet(SS_SMALL)
            row.addWidget(n); row.addWidget(v, stretch=1)
            lay.addLayout(row)
            self.stats_labels[key] = v

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        n = QLabel("Rate"); n.setFixedWidth(48); n.setStyleSheet(SS_DIM)
        self.lbl_rate = QLabel("- Hz  (- smpl)"); self.lbl_rate.setStyleSheet(SS_SMALL)
        row.addWidget(n); row.addWidget(self.lbl_rate, stretch=1)
        lay.addLayout(row)

        for ch in CHANNELS:
            hdr = QLabel(f"{ch.label}  ({ch.full_label})")
            hdr.setStyleSheet(f"color:{ch.color}; font-size:11px; margin-top:3px;")
            lay.addWidget(hdr)
            for sub, text in [("avgstd", "Avg/Std"), ("minmax", "Min/Max")]:
                row = QHBoxLayout()
                row.setContentsMargins(12, 0, 0, 0)
                n = QLabel(text); n.setFixedWidth(44); n.setStyleSheet(SS_TINY_DIM)
                v = QLabel("-/-"); v.setStyleSheet(SS_TINY)
                row.addWidget(n); row.addWidget(v, stretch=1)
                lay.addLayout(row)
                self.stats_labels[f"{ch.key}_{sub}"] = v

        return box

    def _build_cursor_group(self, ab: str, color: str) -> QGroupBox:
        """커서 A 또는 B 정보 그룹박스 생성."""
        box = QGroupBox(f"Cursor {ab}")
        # 타이틀 색만 커서 색으로, 나머지는 테마 상속
        box.setStyleSheet(f"QGroupBox::title {{ color: {color}; font-weight: bold; }}")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(6, 14, 6, 6)
        lay.setSpacing(2)

        SS_SMALL = "font-size:11px;"
        SS_DIM   = "font-size:11px; color:#999;"

        self.cursor_labels[ab] = {}
        for key, text in [
            ("time", "Time"), ("x", "AccX"), ("y", "AccY"),
            ("z", "AccZ"), ("svm", "SVM"),
        ]:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            name = QLabel(text); name.setFixedWidth(44); name.setStyleSheet(SS_DIM)
            val  = QLabel("-");  val.setStyleSheet(SS_SMALL)
            row.addWidget(name); row.addWidget(val, stretch=1)
            lay.addLayout(row)
            self.cursor_labels[ab][key] = val

        return box

    def _build_plot(self) -> pg.PlotWidget:
        self.time_axis = TimeAxisItem(orientation="bottom")
        self.time_axis.setHeight(56)   # 시각값 + 행동 라벨 + "Time" 3단 공간
        self.plot = pg.PlotWidget(
            viewBox=CustomViewBox(),
            axisItems={"bottom": self.time_axis})
        self.plot.setBackground('k')
        self.plot.setLabel("bottom", "Time")
        self.plot.showGrid(x=True, y=True, alpha=0.2)
        self.plot.setClipToView(True)
        self.plot.setDownsampling(auto=True, mode="peak")
        self.legend = self.plot.addLegend(offset=(10, 10))   # 상단 좌측
        self.legend.scene().sigMouseClicked.connect(self._on_legend_clicked)

        self.plot_item = self.plot.getPlotItem()

        # 메인(좌측) ViewBox = SVM
        self.vb = self.plot.getViewBox()
        self.vb.setMouseMode(pg.ViewBox.PanMode)
        self.vb.setLimits(xMin=0)
        self.vb.disableAutoRange()
        self.vb.setXRange(0, 100, padding=0)
        self.vb.setYRange(0, 4, padding=0)
        main_ch = next(c for c in CHANNELS if c.key == MAIN_CHANNEL_KEY)
        self.plot.setLabel("left", main_ch.label, units="g", color=main_ch.color)
        self.vb.y_drag_cb = self._on_main_y_dragged
        self.vb.sigXRangeChanged.connect(self._on_xrange_changed)
        self.vb.sigXRangeChanged.connect(self._update_label_text_x)
        self.vb.sigYRangeChanged.connect(self._on_yrange_changed)
        self.vb.sigResized.connect(self._sync_side_vbs)

        # 우측 개별 Y축 (AccX/Y/Z) — 각자 ViewBox + AxisItem
        col = 3
        for ch in CHANNELS:
            if ch.key == MAIN_CHANNEL_KEY:
                continue
            vb = SideViewBox()
            axis = pg.AxisItem("right")
            axis.setLabel(ch.label, units="g", color=ch.color)
            self.plot_item.layout.addItem(axis, 2, col)
            self.plot_item.scene().addItem(vb)
            axis.linkToView(vb)
            vb.setXLink(self.vb)
            vb.setLimits(xMin=0)
            vb.setYRange(-2, 2, padding=0)
            vb.sigYRangeChanged.connect(self._on_yrange_changed)
            axis.hide()   # 데이터 로드 전엔 숨김
            self.side_vbs[ch.key] = vb
            self.side_axes[ch.key] = axis
            col += 1

        return self.plot

    def _sync_side_vbs(self):
        """우측 ViewBox 지오메트리를 메인 ViewBox에 동기화."""
        rect = self.vb.sceneBoundingRect()
        for vb in self.side_vbs.values():
            vb.setGeometry(rect)

    # ---------- 데이터 로드 ----------
    def open_file(self):
        start_dir = os.path.join(os.path.dirname(__file__), "datas",
                                 "JapaneseBlackBeefData")
        if not os.path.isdir(start_dir):
            start_dir = os.path.dirname(__file__)
        path, _ = QFileDialog.getOpenFileName(
            self, "Open acceleration CSV", start_dir, "CSV files (*.csv)")
        if path:
            self.load_dataset(path)

    def load_dataset(self, path: str):
        """파일 크기 확인 후 분할 여부 팝업 → 로딩 시작."""
        with open(path, "rb") as f:
            file_rows = sum(1 for _ in f) - 1

        if file_rows > MAX_LOAD_ROWS:
            n_parts = math.ceil(file_rows / MAX_LOAD_ROWS)
            reply = QMessageBox.question(
                self, "파일 크기 초과",
                f"파일 행 수:  {file_rows:,}\n"
                f"최대 로딩:   {MAX_LOAD_ROWS:,}  (1024 × 1024)\n\n"
                f"파일을 {n_parts}개로 분할하겠습니까?\n"
                f"  → 같은 폴더에  _step1, _step2 …  파일 생성\n\n"
                f"'아니오' 선택 시 첫 {MAX_LOAD_ROWS:,}행만 로딩됩니다.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes:
                self._start_split(path, file_rows)
                return

        self._start_loader(path)

    def _start_loader(self, path: str):
        self.statusBar().showMessage(f"Loading  {os.path.basename(path)} ...")
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setVisible(True)
        self._loader = CsvLoaderThread(path, self)
        self._loader.finished_ok.connect(self._on_load_done)
        self._loader.error_occurred.connect(self._on_load_error)
        self._loader.progress.connect(self._on_load_progress)
        self._loader.start()

    def _start_split(self, path: str, file_rows: int):
        n_parts = math.ceil(file_rows / MAX_LOAD_ROWS)
        self.statusBar().showMessage(f"Splitting into {n_parts} files ...")
        self._progress_bar.setRange(0, file_rows)
        self._progress_bar.setValue(0)
        self._progress_bar.setVisible(True)
        self._splitter = FileSplitterThread(path, MAX_LOAD_ROWS, self)
        self._splitter.progress.connect(self._on_split_progress)
        self._splitter.finished_ok.connect(self._on_split_done)
        self._splitter.error_occurred.connect(self._on_load_error)
        self._splitter.start()

    def _on_split_progress(self, current: int, total: int):
        self._progress_bar.setRange(0, total)
        self._progress_bar.setValue(current)
        if total > 0:
            pct = int(current * 100 / total)
            self.statusBar().showMessage(
                f"Splitting ...  {pct}%  ({current:,} / {total:,} rows)")

    def _on_split_done(self, created: list):
        self._progress_bar.setVisible(False)
        names = "\n".join(f"  {os.path.basename(p)}" for p in created)
        QMessageBox.information(
            self, "분할 완료",
            f"{len(created)}개 파일이 생성됐습니다:\n\n{names}")
        self.statusBar().showMessage(f"Split done — {len(created)} files created", 5000)

    def _on_load_progress(self, current: int, total: int):
        if total > 0:
            self._progress_bar.setRange(0, total)
            self._progress_bar.setValue(current)
            pct = int(current * 100 / total)
            if pct >= 99:
                self.statusBar().showMessage(
                    f"Processing ...  ({total:,} rows read, building arrays ...)")
            else:
                self.statusBar().showMessage(
                    f"Loading ...  {pct}%  ({current:,} / {total:,} rows)")

    def _on_load_done(self, ds: Dataset):
        self._progress_bar.setVisible(False)
        self.ds = ds
        self.time_axis.set_start_time(ds.start_dt)
        self._draw_curves()
        self._draw_label_regions()
        self._reset_cursor()
        self.vb.setLimits(xMin=float(ds.t[0]), xMax=float(ds.t[-1]))
        self.vb.max_x_range = float(ds.t[-1] - ds.t[0])
        for vb in self.side_vbs.values():
            vb.setLimits(xMin=float(ds.t[0]), xMax=float(ds.t[-1]))
        self._sync_side_vbs()
        self._fit_xy()
        # CSV 로딩 후 Y-Link 자동 ON
        if not self.act_ylink.isChecked():
            self.act_ylink.setChecked(True)
        # 미니맵 갱신 + 자동 ON
        self._populate_overview()
        if not self.act_overview.isChecked():
            self.act_overview.setChecked(True)
        # 레이아웃(우측 축 폭) 정착 후 한 번 더 동기화
        QTimer.singleShot(0, self._sync_side_vbs)
        self._update_actions()
        self._update_stats()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION} — {ds.name}")
        truncated = ds.file_rows > ds.n
        msg = (f"{ds.name}: {ds.n:,} samples, {ds.nominal_rate:.2f} Hz, "
               f"{len(ds.segments)} label segments")
        if truncated:
            msg += f"  ⚠ {ds.file_rows:,} rows in file — truncated to {MAX_LOAD_ROWS:,}"
        self.statusBar().showMessage(msg, 8000 if truncated else 5000)

    def _on_load_error(self, msg: str):
        self._progress_bar.setVisible(False)
        self.statusBar().showMessage(f"Load failed: {msg}", 8000)

    def _draw_curves(self):
        # 기존 곡선·범례 제거
        for key, c in self.curves.items():
            if key == MAIN_CHANNEL_KEY:
                self.plot_item.removeItem(c)
            else:
                self.side_vbs[key].removeItem(c)
            if self.legend:
                self.legend.removeItem(c)
        self.curves.clear()

        for ch in CHANNELS:
            y = ch.fn(self.ds)
            pen = pg.mkPen(ch.color, width=1)
            # name 미지정 — plot_item.addItem 자동 범례 등록 방지(중복 차단), 수동 등록
            item = pg.PlotDataItem(self.ds.t, y, pen=pen)
            if ch.key == MAIN_CHANNEL_KEY:
                self.plot_item.addItem(item)
            else:
                self.side_vbs[ch.key].addItem(item)
            # view 부착 후 설정 (부착 전 호출 시 view 프록시 충돌)
            item.setClipToView(True)
            item.setDownsampling(auto=True, method="peak")
            if self.legend:
                self.legend.addItem(item, ch.label)
            item.setVisible(ch.default_on)
            self.curves[ch.key] = item
            self._ch_visible[ch.key] = ch.default_on
            # 우측 축: 보이는 채널만 축 표시
            if ch.key in self.side_axes:
                self.side_axes[ch.key].setVisible(ch.default_on)

    def _on_legend_clicked(self, ev):
        """범례 클릭 → 해당 채널 곡선·우측 축 표시/숨김 토글."""
        if not self.legend or self.ds is None:
            return
        pos = ev.scenePos()
        for sample, label in list(self.legend.items):
            if (sample.sceneBoundingRect().contains(pos)
                    or label.sceneBoundingRect().contains(pos)):
                # sample.item ↔ curve 매칭으로 채널 키 찾기
                for key, curve in self.curves.items():
                    if sample.item is curve:
                        self._toggle_channel(key, label)
                        return

    def _toggle_channel(self, key: str, label=None):
        vis = not self._ch_visible.get(key, True)
        self._ch_visible[key] = vis
        if key in self.curves:
            self.curves[key].setVisible(vis)
        if key in self.side_axes:
            self.side_axes[key].setVisible(vis)
        if label is not None:
            label.setAttr("color", "#ffffff" if vis else "#666666")
            label.updateMin()
        # 우측 축 표시/숨김 → 메인 폭 변화 → 재동기화
        QTimer.singleShot(0, self._sync_side_vbs)
        # 보이는 항목이 바뀌면 공통 Y피팅이 무효 → Y All·XY OFF
        self._y_locked = False
        self._update_actions()
        self._update_stats()

    def _draw_label_regions(self):
        for r in self.label_regions:
            self.plot.removeItem(r)
        for tx in self.label_texts:
            tx.setParentItem(None)
            if tx.scene():
                tx.scene().removeItem(tx)
        self.label_regions.clear()
        self.label_texts.clear()

        axis = self.plot.getAxis("bottom")
        for seg in self.ds.segments:
            col = QColor(label_color(seg.label))
            brush = QColor(col)
            brush.setAlpha(45)
            region = pg.LinearRegionItem(
                values=(seg.t0, seg.t1), movable=False,
                brush=brush, pen=pg.mkPen(col, width=0))
            region.setZValue(-10)
            self.plot.addItem(region)
            self.label_regions.append(region)

            # X축 레이블 영역(AxisItem)에 부착 — 시각 tick 레이블 아래 행
            txt = pg.TextItem(seg.label, color=col, anchor=(0.5, 0))
            txt.setParentItem(axis)
            txt.setFont(pg.QtGui.QFont("Segoe UI", 8))
            txt._data_x  = (seg.t0 + seg.t1) / 2   # 재위치 계산용 데이터 X
            txt._t0      = seg.t0                    # 픽셀 폭 계산용
            txt._t1      = seg.t1
            txt._label   = seg.label
            self.label_texts.append(txt)

        self._update_label_text_x()

    _LABEL_MIN_PX  = 6    # 이 폭 미만: 텍스트 숨김
    _LABEL_DOT_PX  = 20   # 이 폭 미만: "·" 표시

    def _update_label_text_x(self):
        """X범위 변경 시 라벨 텍스트 위치 재계산 + 픽셀 폭 기반 가시성 전환."""
        if not self.label_texts:
            return
        axis = self.plot.getAxis("bottom")
        for txt in self.label_texts:
            scene_x  = self.vb.mapViewToScene(pg.Point(txt._data_x, 0)).x()
            local_x  = axis.mapFromScene(pg.Point(scene_x, 0)).x()
            txt.setPos(local_x, 22)   # 시각값(~20px) 바로 아래, "Time"(~38px) 위

            # 세그먼트 픽셀 폭 계산 → 텍스트 단계적 전환
            px0 = self.vb.mapViewToScene(pg.Point(txt._t0, 0)).x()
            px1 = self.vb.mapViewToScene(pg.Point(txt._t1, 0)).x()
            w   = abs(px1 - px0)
            if w < self._LABEL_MIN_PX:
                txt.setText("")
            elif w < self._LABEL_DOT_PX:
                txt.setText("·")
            else:
                txt.setText(txt._label)

    # ---------- 사용자 커서 A/B ----------
    def _reset_cursor(self):
        for line in (self.cursor_a, self.cursor_b):
            if line is not None:
                self.plot.removeItem(line)
        self.cursor_a = None
        self.cursor_b = None
        self.act_cursor.blockSignals(True)
        self.act_cursor.setChecked(False)
        self.act_cursor.blockSignals(False)
        self._clear_cursor_labels()
        self.grp_cursor_a.setVisible(False)
        self.grp_cursor_b.setVisible(False)

    def _toggle_cursor(self, checked: bool):
        if checked:
            # enable 시 항상 화면 중앙 기준 ±25% 위치로 복귀 (위치 분실 방지)
            # 위치를 먼저 계산해서 생성 시점에 주입 — addItem 전 position=0이 오토레인지 트리거하는 것 방지
            x0, x1 = self.vb.viewRange()[0]
            mid = (x0 + x1) / 2
            qtr = (x1 - x0) / 4
            if self.cursor_a is None:
                self.cursor_a = pg.InfiniteLine(
                    pos=mid - qtr, angle=90, movable=True,
                    pen=pg.mkPen("#ffff66", width=2))
                self.cursor_a.setZValue(1000)
                self.cursor_a.sigPositionChanged.connect(
                    lambda: self._update_cursor_label("A", self.cursor_a))
                self.plot.addItem(self.cursor_a)
            else:
                self.cursor_a.setPos(mid - qtr)
            if self.cursor_b is None:
                self.cursor_b = pg.InfiniteLine(
                    pos=mid + qtr, angle=90, movable=True,
                    pen=pg.mkPen("#66aaff", width=2))
                self.cursor_b.setZValue(1000)
                self.cursor_b.sigPositionChanged.connect(
                    lambda: self._update_cursor_label("B", self.cursor_b))
                self.plot.addItem(self.cursor_b)
            else:
                self.cursor_b.setPos(mid + qtr)
            self.cursor_a.setVisible(True)
            self.cursor_b.setVisible(True)
            self.grp_cursor_a.setVisible(True)
            self.grp_cursor_b.setVisible(True)
            self._update_cursor_label("A", self.cursor_a)
            self._update_cursor_label("B", self.cursor_b)
        else:
            if self.cursor_a:
                self.cursor_a.setVisible(False)
            if self.cursor_b:
                self.cursor_b.setVisible(False)
            self.grp_cursor_a.setVisible(False)
            self.grp_cursor_b.setVisible(False)
            self._clear_cursor_labels()

    def _update_cursor_label(self, ab: str, line: pg.InfiniteLine):
        if line is None:
            return
        if self.ds is None:
            for v in self.cursor_labels[ab].values():
                v.setText("-")
            return
        tx = line.value()
        i = int(np.searchsorted(self.ds.t, tx))
        i = max(0, min(i, self.ds.n - 1))
        ds = self.ds
        ts = ds.start_dt + timedelta(seconds=float(ds.t[i]))
        svm = float(np.sqrt(ds.x[i] ** 2 + ds.y[i] ** 2 + ds.z[i] ** 2))
        lbl = self.cursor_labels[ab]
        lbl["time"].setText(ts.strftime("%H:%M:%S.%f")[:-3])
        lbl["x"].setText(f"{ds.x[i]:+.3f} g")
        lbl["y"].setText(f"{ds.y[i]:+.3f} g")
        lbl["z"].setText(f"{ds.z[i]:+.3f} g")
        lbl["svm"].setText(f"{svm:.3f} g")
        self._update_stats()

    def _clear_cursor_labels(self):
        for ab in ("A", "B"):
            for v in self.cursor_labels[ab].values():
                v.setText("-")
        # 커서 OFF → 화면 기준 통계로 전환 (지우지 않음)
        self._update_stats()

    # ---------- Statistics ----------
    def _cursor_active(self) -> bool:
        return self.cursor_a is not None and self.cursor_a.isVisible()

    def _update_stats(self):
        """커서 ON: A~B 구간 통계 / 커서 OFF: 현재 화면 X 범위 통계."""
        if self.ds is None:
            self._clear_stats()
            return

        if self._cursor_active():
            ta = self.cursor_a.value()
            tb = self.cursor_b.value()
            if ta > tb:
                ta, tb = tb, ta
            self.grp_stats.setTitle("Statistics (A to B)")
        else:
            ta, tb = self.vb.viewRange()[0]
            self.grp_stats.setTitle("Statistics (view)")

        self._calc_show_stats(ta, tb)

    def _calc_show_stats(self, ta: float, tb: float):
        ds = self.ds
        i0 = int(np.searchsorted(ds.t, ta, side="left"))
        i1 = int(np.searchsorted(ds.t, tb, side="right"))
        i0 = max(0, i0)
        i1 = min(ds.n, i1)

        if i0 >= i1:
            self._clear_stats()
            return

        ts_a = ds.start_dt + timedelta(seconds=float(ds.t[i0]))
        ts_b = ds.start_dt + timedelta(seconds=float(ds.t[i1 - 1]))
        self.stats_labels["time_a"].setText(ts_a.strftime("%H:%M:%S.%f")[:-3])
        self.stats_labels["time_b"].setText(ts_b.strftime("%H:%M:%S.%f")[:-3])

        cnt  = i1 - i0
        span = float(ds.t[i1 - 1] - ds.t[i0])
        rate = (cnt - 1) / span if span > 0 else 0.0
        self.lbl_rate.setText(f"{rate:.2f} Hz  ({cnt:,} smpl)")

        for ch in CHANNELS:
            vals = ch.fn(ds)[i0:i1]
            if vals.size == 0:
                self.stats_labels[f"{ch.key}_avgstd"].setText("-/-")
                self.stats_labels[f"{ch.key}_minmax"].setText("-/-")
                continue
            self.stats_labels[f"{ch.key}_avgstd"].setText(
                f"{float(np.mean(vals)):.3f}/{float(np.std(vals)):.3f}")
            self.stats_labels[f"{ch.key}_minmax"].setText(
                f"{float(np.min(vals)):.3f}/{float(np.max(vals)):.3f}")

    def _clear_stats(self):
        if not hasattr(self, "stats_labels"):
            return
        self.stats_labels["time_a"].setText("-")
        self.stats_labels["time_b"].setText("-")
        self.lbl_rate.setText("- Hz  (- smpl)")
        for ch in CHANNELS:
            self.stats_labels[f"{ch.key}_avgstd"].setText("-/-")
            self.stats_labels[f"{ch.key}_minmax"].setText("-/-")

    # ---------- Auto Scale Y ----------
    def _calc_y_range_full(self, vals: np.ndarray) -> tuple[float, float]:
        """실제 min/max 기준 — 데이터가 화면 ~90%에 모두 담기도록(클립 없음)."""
        lo = float(vals.min())
        hi = float(vals.max())
        if lo == hi:
            margin = max(abs(lo) * 0.1, 0.1)
            return lo - margin, hi + margin
        margin = (hi - lo) * 0.055   # 위·아래 합 ~11% 여백 → 데이터 ~90% 채움
        return lo - margin, hi + margin

    @staticmethod
    def _main_group() -> str:
        return next(c.group for c in CHANNELS if c.key == MAIN_CHANNEL_KEY)

    @staticmethod
    def _groups() -> list[str]:
        """표시 순서 기준 그룹 목록(중복 제거)."""
        seen: list[str] = []
        for c in CHANNELS:
            if c.group not in seen:
                seen.append(c.group)
        return seen

    def _common_y_range(self, x0: float, x1: float, group: str
                        ) -> tuple[float, float] | None:
        """[x0,x1] 구간에서 같은 group의 보이는 채널만 합친 공통 Y범위 (실제 min/max)."""
        ds = self.ds
        i0 = int(np.searchsorted(ds.t, x0, side="left"))
        i1 = min(int(np.searchsorted(ds.t, x1, side="right")), ds.n)
        parts = [ch.fn(ds)[i0:i1] for ch in CHANNELS
                 if ch.group == group and self._ch_visible.get(ch.key)]
        vals = np.concatenate(parts) if parts else np.array([])
        if vals.size == 0:
            return None
        return self._calc_y_range_full(vals)

    def _apply_group_y(self, group: str, rng: tuple[float, float]):
        """같은 group 축에 동일 Y범위 적용. 단위가 섞이지 않도록 그룹 단위로만 적용."""
        linked = self._y_link and group == self._main_group()
        for ch in CHANNELS:
            if ch.group != group:
                continue
            if ch.key == MAIN_CHANNEL_KEY:
                self.vb.setYRange(*rng, padding=0)
            elif not linked:   # 연동 ON인 메인그룹 슬레이브는 메인을 자동 추종
                self.side_vbs[ch.key].setYRange(*rng, padding=0)

    def _fit_groups_y(self, x0: float, x1: float):
        """모든 그룹을 각자의 공통 범위로 피팅 (그룹 간 단위 불혼합)."""
        for g in self._groups():
            rng = self._common_y_range(x0, x1, g)
            if rng:
                self._apply_group_y(g, rng)

    def _toggle_labels(self, checked: bool):
        for r in self.label_regions:
            r.setVisible(checked)
        for tx in self.label_texts:
            tx.setVisible(checked)

    def _link_y_zoom(self, factor: float):
        """그룹 연동 줌 — 메인 축을 줌하면 링크된 우측 축들이 함께 전파."""
        self.vb.scaleBy(y=factor)

    def _toggle_ylink(self, checked: bool):
        """그룹 Y축 동일 스케일 연동 ON/OFF — 메인축 group과 같은 우측축만 연동."""
        self._y_link = checked
        main_group = self._main_group()
        for ch in CHANNELS:
            if ch.key == MAIN_CHANNEL_KEY:
                continue
            sv = self.side_vbs.get(ch.key)
            if sv is None:
                continue
            link = checked and ch.group == main_group
            sv.setYLink(self.vb if link else None)
            sv.y_link_cb = self._link_y_zoom if link else None
        # 연동 ON 시 즉시 공통 스케일로 정렬(데이터가 있으면)
        if checked and self.ds is not None:
            self._fit_y_view()

    # ---------- 툴바 버튼 상태 관리 ----------
    def _update_actions(self):
        for act in (self.act_x_all, self.act_y_all, self.act_xy):
            act.setEnabled(True)
            act.blockSignals(True)
        self.act_x_all.setChecked(self._x_locked)
        self.act_y_all.setChecked(self._y_locked)
        self.act_xy.setChecked(self._x_locked and self._y_locked)
        for act in (self.act_x_all, self.act_y_all, self.act_xy):
            act.blockSignals(False)
        has_data = self.ds is not None
        has_segments = bool(self.ds and self.ds.segments)
        self.act_labels.setEnabled(has_segments)
        self.act_overview.setEnabled(has_data)

    # ---------- 툴바 버튼 동작 ----------
    def _fit_x_all(self):
        self._in_reset = True
        if self.ds is not None:
            self.vb.setXRange(self.ds.t[0], self.ds.t[-1], padding=0.02)
        else:
            self.vb.setXRange(0, 100, padding=0)
        self._in_reset = False
        self._x_locked = True
        self._update_actions()
        self._after_fit_sync()

    def _fit_y_view(self):
        """현재 X 뷰 기준, 각 그룹을 공통 Y스케일로 한 화면에 피팅."""
        self._in_reset = True
        if self.ds is not None:
            x0, x1 = self.vb.viewRange()[0]
            self._fit_groups_y(x0, x1)
        else:
            self.vb.setYRange(0, 4, padding=0)
        self._in_reset = False
        self._y_locked = True
        self._update_actions()

    def _fit_xy(self):
        self._in_reset = True
        if self.ds is not None:
            self.vb.setXRange(self.ds.t[0], self.ds.t[-1], padding=0.02)
            self._fit_groups_y(self.ds.t[0], self.ds.t[-1])
        else:
            self.vb.setXRange(0, 100, padding=0)
            self.vb.setYRange(0, 4, padding=0)
        self._in_reset = False
        self._x_locked = True
        self._y_locked = True
        self._update_actions()
        self._after_fit_sync()

    def _on_xrange_changed(self):
        if self._in_reset:
            return
        self._x_locked = False
        self._y_locked = False
        self._update_actions()
        if not self._cursor_active():
            self._update_stats()
        # 미니맵 영역 동기화
        if not self._in_sync and self._overview_region is not None:
            self._in_sync = True
            x0, x1 = self.vb.viewRange()[0]
            self._sync_overview_region(x0, x1)
            self._in_sync = False

    def _on_yrange_changed(self):
        if self._in_reset:
            return
        self._y_locked = False
        self._update_actions()

    def _on_main_y_dragged(self, dy_frac: float):
        """플롯 영역 Y팬 델타를 비링크 보조축에 비례 전파."""
        self._in_reset = True
        for key, sv in self.side_vbs.items():
            if not self._ch_visible.get(key):
                continue
            # Y-Link된 축은 메인 추종 — 별도 이동 불필요
            if sv.state['linkedViews'][1] is not None:
                continue
            y0, y1 = sv.viewRange()[1]
            span = y1 - y0
            sv.setYRange(y0 + dy_frac * span, y1 + dy_frac * span, padding=0)
        self._in_reset = False

    def _populate_overview(self):
        """미니맵에 메인 채널(SVM) 곡선 그리기 + 뷰 영역 초기화."""
        if self.ds is None:
            return
        for c in self._overview_curves.values():
            self.overview_widget.removeItem(c)
        self._overview_curves.clear()

        main_ch = next(c for c in CHANNELS if c.key == MAIN_CHANNEL_KEY)
        y = main_ch.fn(self.ds)
        item = pg.PlotDataItem(self.ds.t, y, pen=pg.mkPen(main_ch.color, width=1))
        self.overview_widget.addItem(item)
        # view 부착 후 설정 (부착 전 호출 시 view 프록시 충돌)
        item.setClipToView(True)
        item.setDownsampling(auto=True, method='peak')
        self._overview_curves[MAIN_CHANNEL_KEY] = item

        ovb = self.overview_widget.getViewBox()
        t0, t1 = float(self.ds.t[0]), float(self.ds.t[-1])
        ovb.setLimits(xMin=t0, xMax=t1)
        ovb.setXRange(t0, t1, padding=0.01)
        lo, hi = float(y.min()), float(y.max())
        margin = max((hi - lo) * 0.1, 0.1)
        ovb.setYRange(lo - margin, hi + margin, padding=0)

        self._overview_region.setBounds((t0, t1))
        x0, x1 = self.vb.viewRange()[0]
        self._in_sync = True
        self._sync_overview_region(x0, x1)
        self._in_sync = False

    def _overview_nav_to_x(self, x: float):
        """미니맵 클릭/드래그 → 현재 줌 유지, x 기준 뷰 중앙 이동."""
        if self.ds is None:
            return
        vx0, vx1 = self.vb.viewRange()[0]
        span = vx1 - vx0
        t0, t1 = float(self.ds.t[0]), float(self.ds.t[-1])
        new_x0 = x - span / 2
        new_x1 = x + span / 2
        if new_x0 < t0:
            new_x0, new_x1 = t0, min(t0 + span, t1)
        if new_x1 > t1:
            new_x0, new_x1 = max(t1 - span, t0), t1
        self._in_reset = True
        self._in_sync = True
        self.vb.setXRange(new_x0, new_x1, padding=0)
        self._sync_overview_region(new_x0, new_x1)
        self._in_reset = False
        self._in_sync = False
        self._x_locked = False
        self._y_locked = False
        self._update_actions()
        if not self._cursor_active():
            self._update_stats()

    def _overview_zoom_at_x(self, x: float, factor: float):
        """미니맵 휠 → 메인 플롯 X 줌 (마우스 위치 x 기준)."""
        if self.ds is None:
            return
        vx0, vx1 = self.vb.viewRange()[0]
        new_x0 = x - (x - vx0) * factor
        new_x1 = x + (vx1 - x) * factor
        t0, t1 = float(self.ds.t[0]), float(self.ds.t[-1])
        new_x0 = max(new_x0, t0)
        new_x1 = min(new_x1, t1)
        if new_x1 <= new_x0:
            return
        self.vb.setXRange(new_x0, new_x1, padding=0)

    def _sync_overview_region(self, x0: float, x1: float):
        """미니맵 영역 갱신 — 최소 _OVERVIEW_MIN_PX 보장 (시각 전용, 탐색 무관)."""
        if self._overview_region is None:
            return
        mid = (x0 + x1) / 2
        try:
            ovb = self.overview_widget.getViewBox()
            p0 = ovb.mapViewToScene(pg.Point(x0, 0)).x()
            p1 = ovb.mapViewToScene(pg.Point(x1, 0)).x()
            if abs(p1 - p0) < self._OVERVIEW_MIN_PX:
                ov0, ov1 = ovb.viewRange()[0]
                op0 = ovb.mapViewToScene(pg.Point(ov0, 0)).x()
                op1 = ovb.mapViewToScene(pg.Point(ov1, 0)).x()
                px_span = abs(op1 - op0)
                if px_span > 0:
                    dpx = (ov1 - ov0) / px_span
                    half = (self._OVERVIEW_MIN_PX / 2) * dpx
                    x0, x1 = mid - half, mid + half
        except Exception:
            pass
        self._overview_region.setRegion((x0, x1))

    def _after_fit_sync(self):
        """피팅 후 미니맵 영역 수동 동기화 (_in_reset 중 자동 동기 차단됨)."""
        if self._overview_region is not None:
            x0, x1 = self.vb.viewRange()[0]
            self._in_sync = True
            self._sync_overview_region(x0, x1)
            self._in_sync = False

    def _toggle_overview(self, checked: bool):
        self.overview_widget.setVisible(checked)


def main():
    app = QApplication(sys.argv)
    ThemeManager.apply_theme("Dark")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
