# MotionView ? Claude 작업 지침

## 프로젝트 개요

3축 가속도 센서 데이터를 시각화하는 **GUI 데스크탑 툴**이다.
(본격적인 구현에 앞서, 개발 환경 검증을 위한 콘솔 기반 Hello World 예제를 포함하고 있다.)
Python + venv 기반 프로젝트이며, Windows 환경에서 cmd 파일로 개발/빌드를 관리한다.

## 프로젝트 구조

```
MotionView/
├── 00_pyConfig.cfg            ← Python 경로(PYTHON_DIR) 설정 (사용자 수정)
├── 01_startVenv.cmd           ← venv 없으면 생성+설치, 새 cmd 창 열기
├── 01_runApp.cmd              ← venv 진입 → main_MotionView.py 실행
├── 01_buildPyApp.cmd          ← venv 진입 → PyInstaller 빌드 → 종료
├── 01_distClean.cmd           ← 빌드/캐시/venv 전체 삭제
├── CLAUDE.md                  ← 이 파일 (형상관리 포함)
├── README.md                  ← 개발환경 안내
├── main_MotionView.py         ← 진입점 (PySide6 계측화면)
├── requirements-venv-install.txt ← venv 패키지 목록 (설치 소스 겸 pip freeze 저장 대상)
├── core/                      ← 설정·알고리즘 (config, channels, data_loader)
├── ui/                        ← 플롯 아이템·테마 (plot_items, theme_manager)
├── datas/                     ← 예제 데이터셋 (JapaneseBlackBeefData CSV)
├── help/                      ← 번들 헬프 페이지 (index.html, F1)
├── .vscode/                   ← VS Code 공유 설정 (형상관리 포함)
│   ├── settings.json          ← 인터프리터(venv) 자동 지정
│   ├── tasks.json             ← venv 셋업 태스크
│   ├── launch.json            ← F5 실행 설정 (preLaunchTask: venv setup)
│   ├── extensions.json        ← 권장 익스텐션 (Python, Pylance)
│   └── .gitignore             ← 머신별 로컬 파일 제외
├── venv/                      ← 로컬 가상환경 (형상관리 제외)
└── scripts/                   ← 내부 헬퍼 cmd (01_*.cmd 에서 호출)
    ├── loadConfig.cmd         ← 00_pyConfig.cfg 파싱
    ├── setupVenv.cmd          ← venv 생성 또는 활성화
    ├── enterVenv.cmd          ← venv\Scripts\activate.bat 호출
    ├── installModules.cmd     ← pip install -r requirements-venv-install.txt
    └── makeVenvFreeze.cmd     ← pip freeze > requirements-venv-install.txt
```

## CMD 파일 규칙

- `01_*.cmd` : 직접 더블클릭 또는 cmd에서 실행하는 파일 (루트에 위치)
- `scripts/*.cmd` : 다른 cmd 파일에서 `call`하는 내부 헬퍼 (직접 실행 불필요)
- **주의**: CMD 파일에 한글을 절대 포함하지 않는다. Windows CMD는 기본 CP949 코드페이지를 사용하므로 UTF-8 한글이 깨져 명령어로 오인식된다.

## 인코딩 규칙

- 소스코드·문서(`.py`, `.md`, `.txt`, `.cfg`)는 **UTF-8**로 저장한다. 한글을 포함하므로 ASCII/CP949로 저장하면 실행 OS의 기본 언어설정에 따라 인코딩이 깨질 수 있다.
- **예외**: CMD 파일(`.cmd`)만 한글 없이 ASCII로 작성한다 (위 CMD 파일 규칙 참조).

## 설정 파일

- `00_pyConfig.cfg` : Python 경로(`PYTHON_DIR`) 설정
- `requirements-venv-install.txt` : venv 패키지 목록. `installModules.cmd`로 설치, `makeVenvFreeze.cmd`(pip freeze)로 갱신하는 단일 파일

## 버전 관리 룰 (모든 브랜치·모든 커밋 공통)

버전은 `ver_X.X.X` 형식의 Git 태그로 관리하며, 모든 커밋에서 동일한 룰을 따른다.
버전 함수는 항상 `core/config.py` 의 `get_app_version()` 이며, 실행 시(런타임) **3단 우선순위**로 결정한다:

1. **`.git` 존재 시** ? 현재 브랜치에서 가장 최근 `ver_*` 태그
   (`git describe --tags --match "ver_*" --abbrev=0` → `ver_` 접두어 제거)
2. **빌드(패키징) 산출물** ? `01_buildPyApp.cmd`가 PyInstaller 직전 git 태그를 `core/_version.py`(`APP_VERSION_BAKED`)에 박는다.
   배포 exe엔 `.git`이 없어 런타임 git 조회가 불가하므로 필요. 빌드 임시파일이라 **gitignore 대상**.
3. **정적 폴백** ? 위 둘 다 없으면 `core/config.py` 의 `FALLBACK_VERSION` 상수.

- `core/config.py` 의 `APP_VERSION` 은 위 함수로 **결정된 최종 버전**(import 시 1회 계산)이며, 앱 전역은 이것을 쓴다.
- `FALLBACK_VERSION` 은 git 태그로 버전을 알 수 없을 때만 쓰는 정적 대안값이다 (메인 버전 아님).
- 빌드 로그(`dist\buildlog_*.txt`)에도 동일 우선순위로 구한 버전을 출력한다.

## 개발 단계 (main 브랜치)

1. **완료** ? 콘솔 백본 → tag `Init_Consol`
2. **완료** ? PySide6 최소 창 → tag `Init_PySide6`
3. **진행중** ? MotionView 계측화면 구현 (main 브랜치)

## 파일 명명 규칙

- 새 파일 생성 시 `_claude` 접미어 불필요 (단독 프로젝트이므로 병행 작업 없음)
- `venv/`, `dist/`, `build/`, `__pycache__/` 하위는 수정하지 않는다.

## 작성 규칙 (주석·커밋)

- 코드 주석은 키포인트만 간결하게 단다. 장황한 설명·자명한 코드 중복 설명은 금지.
- AI/도구가 작성했다는 흔적을 남기지 않는다. 주석에 "Claude/AI generated" 류 문구, 커밋 메시지·코드에 도구 명시, `Co-Authored-By` 트레일러 등 자동 생성 표식을 넣지 않는다.
- **AI는 사용자가 명시적으로 요청할 때만 `git commit`을 수행한다.** 요청 없이 임의로(자동으로) 커밋하지 않는다.

## 브랜치 구성

```
main:  C1(Init_Consol) ──→ C2(Init_PySide6) ──→ ...
          │
          ├── b_qt5    : Init_Consol 기준 → Qt5 빈 윈도우(Init_Qt5) → 메뉴·헬프 GUI
          └── b_pygame : Init_Consol 기준 → pygame Hello World(Init_Pygame) → 핀볼
```

- 태그 prefix `Init_` : Hello World 수준 첫 커밋 스냅샷 (총 4개)
- 브랜치 prefix `b_` : 재사용 백본 브랜치 구분

## 개발 지침 (PySide6 단계부터 적용)

- Qt 바인딩: **PySide6** 확정
- 메인 진입점: `main_MotionView.py` (PySide6 전환 후에도 동일 파일명 유지)
- UI 파일(`.ui`)은 Qt Designer에서 생성, `ui/` 서브폴더에 위치
- 알고리즘 로직은 `core/` 서브폴더에 분리
- 빌드 후 결과물은 `dist/` 에 위치 (형상관리 제외)

## 데이터 규격 (로더 입출력)

### 입력 CSV 형식 (현재: JapaneseBlackBeefData)
- 인코딩: UTF-8, 구분자: 쉼표, 헤더 1행

| 컬럼명 | 타입 | 설명 |
|---|---|---|
| TimeStamp_UNIX | int (ms) | Unix 타임스탬프 (밀리초) |
| TimeStamp_JST | str | 로더에서 스킵 (usecols 제외) |
| AccX | float (g) | X축 가속도 |
| AccY | float (g) | Y축 가속도 |
| AccZ | float (g) | Z축 가속도 |
| Label | str | 행동 라벨 (없으면 빈 문자열) |

### Dataset 구조체 (`core/data_loader.py`)
채널·플롯 코드가 참조하는 공통 구조. **다른 데이터 타입으로 바꿔도 이 구조는 유지.**

| 필드 | 타입 | 내용 |
|---|---|---|
| name | str | 파일 stem |
| t | ndarray float64 | 경과초 (t[0] = 0.0 기준) |
| x, y, z | ndarray float64 | 채널값 (현재: AccX/Y/Z [g]) |
| labels | ndarray str | 샘플별 라벨 (없으면 빈 문자열) |
| ts_unix | ndarray int64 | 원본 Unix ms 타임스탬프 |
| start_dt | datetime | 첫 샘플 절대시각 |
| segments | list[LabelSegment] | 연속 동일 라벨 구간 목록 |

### 다른 데이터 타입 전환 시 변경 지점
1. **`core/data_loader.py`** — 파서 교체 (Dataset 구조는 그대로 유지)
   - x/y/z 에 새 채널값 매핑. 채널이 1~2개면 나머지는 `np.zeros`로 채움.
   - 타임스탬프 형식이 다르면 `t` 계산식과 `start_dt` 파싱 수정.
   - 라벨이 없는 데이터면 `labels`를 빈 문자열 배열로 채움.
2. **`core/channels.py`** — `CHANNELS` 리스트 교체 (채널명·단위·색상·수식·**group**).
   - 단위가 다른 채널은 반드시 `group`을 다르게 준다 (아래 "멀티 Y축 그룹 규칙" 참조).
3. **`main_MotionView.py`** — Y축 레이블 단위 수정 (`plot.setLabel("left", ..., units=...)`).

### 멀티 Y축 그룹 규칙 (반드시 준수)

계측화면은 **좌측 메인 Y축 1개 + 우측 개별 Y축 N개**(채널 수만큼)로 구성된다.
`MAIN_CHANNEL_KEY`(현재 `"svm"`)가 좌측 메인축, 나머지는 우측 개별축이다.

`Channel.group` 필드로 **같은 단위·비교 대상 채널을 묶는다.** 그룹은 다음을 결정한다:

- **Y-Link (⇕ 토글)**: 좌측 메인축의 group과 **같은 group인 우측축만** 메인축에 스케일 연동.
  다른 group(예: 온도)은 연동에서 제외되어 자기 스케일 유지.
- **Y All / XY 피팅**: `_fit_groups_y()`가 **그룹별로 따로** 공통 min/max를 구해 적용.
  → 단위가 다른 채널(g vs °C)의 값이 한 범위에 섞이지 않는다.

**온도/습도 등 추가 시 지켜야 할 것:**
1. 새 채널에 `group="temp"` 등 **acc와 다른 group**을 부여한다. (절대 단위를 섞지 않는다.)
2. 우측축은 `CHANNELS` 순서대로 하드코딩 생성되므로 순서만 맞추면 그룹이 섞이지 않는다.
3. 그룹별 자체 연동 마스터가 필요하면(예: 온도끼리 연동) 별도 확장. 현재는 **메인축 그룹만 Y-Link** 대상.

## 구현 현황 (계측화면, 진행중)

### 모듈 구조
- `core/data_loader.py` — `load_cow_csv(path, progress_cb, max_rows)`→`Dataset`.
  csv.reader 청크 로드(진행률 콜백), numpy 사전할당(종료 속도). 연속 동일 라벨 → `LabelSegment`.
- `core/config.py` — 앱 전역 상수·버전(`APP_NAME` / `get_app_version`→`APP_VERSION` / `FALLBACK_VERSION` / `MAX_LOAD_ROWS=1024*1024`).
- `core/channels.py` — 채널 정의(SVM=메인 + AccX/Y/Z 우측). `group`으로 Y축 그룹. 라벨 색상.
- `ui/plot_items.py` — `TimeAxisItem`(경과초→시각+행동라벨), `CustomViewBox`(플롯=X팬·XY줌 / 축영역=개별),
  `SideViewBox`(우측 개별 Y축 + `y_link_cb` 그룹연동).
- `main_MotionView.py` — `MainWindow`. `CsvLoaderThread`/`FileSplitterThread`(백그라운드).

### 기능 사양
- **멀티 Y축**: 좌측 메인(SVM, g) + 우측 개별축(AccX/Y/Z). 보이는 채널만 우측축 표시.
  `group`별 동일 단위. **Y-Link(⇕)**: 같은 group을 동일 스케일로 연동(값 비교용).
- **마우스**: 플롯영역=X팬·XY줌 / 좌·우 Y축영역=해당축 Y줌·팬 / X축영역=X줌·팬.
- **Predefined 라벨 영역**: `Label` 연속구간을 읽기전용 영역+X축 하단 텍스트로 표시. `⊞ Labels` 토글.
- **사용자 커서 A/B**: `⊕ Cursor` 토글. 화면 중앙 ±25% 위치. 좌측 Cursor A/B 패널.
- **Statistics**: 커서 ON=A~B 구간 / 커서 OFF=현재 화면 범위 기준. Time/Rate/채널별 Avg·Std·Min·Max.
- **툴바**: X All(X 초기복귀)·Y All(그룹별 화면기준 공통피팅)·XY(전체복귀)는 지시등 겸 복귀버튼
  (뷰 조작 시 OFF, 누르면 ON). `⇕ Y-Link`(그룹 동일스케일), `⊞ Labels`, `⊕ Cursor`.
- **대용량**: `MAX_LOAD_ROWS`(=1024×1024) 초과 시 분할 팝업. 진행률 표시. `setClipToView`+다운샘플링.

