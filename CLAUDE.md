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
├── main_MotionView.py         ← 진입점 (현재: 콘솔, 이후 Qt로 전환)
├── requirements-venv-install.txt ← venv 패키지 목록 (설치 소스 겸 pip freeze 저장 대상)
├── core/                      ← 전역 상수·버전
│   ├── __init__.py
│   └── config.py              ← APP_NAME / 버전 결정(get_app_version) / FALLBACK_VERSION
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

## 개발 단계

1. **완료** ? 콘솔 기반 Hello World (`main_MotionView.py`) → tag `Init_Consol`
2. **다음** ? PySide6 최소 창 → tag `Init_PySide6`
3. **이후** ? MotionView 기능 개발 (main 브랜치)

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

