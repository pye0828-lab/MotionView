# MotionView

**pygame-ce** 기반 게임 백본 스캐폴드.
이 브랜치(`b_pygame`)는 공이 벽과 패들에 튕기는 핀볼 예제를 제공한다.

프로젝트 로컬 `venv` + cmd 런처로 개발/실행/빌드를 관리한다.

---

## 1. 사전 설치

### Python

[python.org](https://www.python.org/downloads/) 에서 Python **3.12** 를 설치한다.  
설치 시 **"Add Python to PATH"** 를 체크한다.

> 이 프로젝트는 **Python 3.12** 에서 동작이 확인되었다.

### Git for Windows (선택)

[git-scm.com](https://git-scm.com/download/win) 에서 설치한다.  
소스 관리(checkout·branch) 및 빌드 로그의 Git 해시 출력에 사용된다.  
없어도 앱 실행·빌드는 가능하며, 빌드 로그의 Git 해시는 `unknown` 으로 표시된다.

---

PATH에 Python이 없거나 여러 버전이 설치된 경우, `00_pyConfig.cfg` 의 `PYTHON_DIR` 을 지정한다.  
기본값: `%USERPROFILE%\AppData\Local\Programs\Python\Python312` (Windows 사용자 폴더 하위 설치 기준)

```
# 00_pyConfig.cfg
PYTHON_DIR=%USERPROFILE%\AppData\Local\Programs\Python\Python312
```

---

## 2. 환경 설정 · 실행

루트의 `01_*.cmd` 를 더블클릭한다.

| 파일 | 동작 |
|------|------|
| `01_startVenv.cmd` | venv 없으면 생성 + 패키지 설치, 있으면 활성화 → cmd 창 진입 |
| `01_runApp.cmd` | venv 활성화 후 `main_MotionView.py` 실행 (핀볼 / 방향키로 패들 조작) |
| `01_buildPyApp.cmd` | venv 활성화 후 PyInstaller 빌드 → `dist\MotionView\` 폴더 |
| `01_distClean.cmd` | venv·빌드 산출물 삭제 (clone 직후 상태로 복원) |

> 최초 1회 `01_startVenv.cmd` 만 실행하면 venv 생성과 패키지 설치가 끝난다.

> **💡 빌드 디버깅 팁**: `01_buildPyApp.cmd` 는 기본적으로 `--windowed` 옵션으로 빌드하여 배포 exe에 콘솔 창이 뜨지 않는다.
> 빌드된 exe에서 `print()` 출력·예외 메시지를 확인하려면 `01_buildPyApp.cmd` 의 해당 줄에서 `--windowed` 를 제거하고 빌드한다.
> 소스를 직접 실행(`01_runApp.cmd` 또는 VS Code F5)할 때는 이 옵션이 적용되지 않으므로 항상 콘솔 출력을 볼 수 있다.

> **💡 전체화면 팁**: `main_MotionView.py` 의 `pygame.display.set_mode((WIDTH, HEIGHT))` 에 `pygame.FULLSCREEN` 플래그를 추가하면 전체화면으로 실행된다.
> 모니터 해상도 그대로 쓰려면 `set_mode((0, 0), pygame.FULLSCREEN)`. 전체화면에는 닫기 버튼이 없으므로 ESC 키 종료 처리를 함께 넣는다.
> ```python
> screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.FULLSCREEN)
> # 이벤트 루프에 추가:
> if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
>     running = False
> ```

---

## 3. 패키지 관리

`01_startVenv.cmd` 로 venv 창에 진입한 뒤:

| 명령 | 동작 |
|------|------|
| `scripts\installModules.cmd` | `requirements-venv-install.txt` 의 패키지 설치 |
| `scripts\makeVenvFreeze.cmd` | 현재 설치 목록을 `requirements-venv-install.txt` 에 덮어쓰기 (`pip freeze`) |

새 패키지를 설치했다면 `makeVenvFreeze.cmd` 로 목록을 갱신해 커밋한다.

---

## 4. VS Code (선택)

`.vscode/` 폴더가 형상관리에 포함되어 있어 아래 항목이 자동으로 적용된다.

| 파일 | 자동 적용 내용 |
|------|--------------|
| `settings.json` | venv 인터프리터 자동 지정, 터미널 활성화 |
| `tasks.json` | venv 셋업 태스크 (`venv: setup`) |
| `launch.json` | **F5** 실행 시 venv 자동 생성 후 앱 실행 |
| `extensions.json` | Python · Pylance 설치 권장 팝업 표시 |

> venv가 없는 상태에서 **F5** 를 누르면 자동으로 venv를 생성하고 앱을 실행한다.

---

## 5. 버전 관리

버전은 `ver_X.X.X` 형식의 Git 태그로 관리한다.

```
git tag ver_1.0.0          # 현재 HEAD에 태그
git tag ver_1.0.0 <hash>   # 특정 커밋에 태그
git push origin --tags     # 서버에 태그 푸시
```

### 런타임 버전 결정 (3단 우선순위)

앱 실행 시 `core/config.py` 의 `get_app_version()` 이 아래 순서로 버전을 결정한다.
(모든 브랜치·모든 커밋이 동일한 룰을 사용한다.)

1. **`.git` 존재** → 현재 브랜치의 가장 최근 `ver_*` 태그
   (`git describe --tags --match "ver_*" --abbrev=0`, `ver_` 접두어 제거)
2. **`core/_version.py`** → 빌드(`01_buildPyApp.cmd`) 시 git 태그를 박아둔 파일(`APP_VERSION_BAKED`).
   배포 exe엔 `.git` 이 없으므로 이 파일로 버전을 표시한다. (빌드 산출물 → gitignore)
3. **`FALLBACK_VERSION` 상수** → 위 둘 다 없을 때만 쓰는 정적 대안값.

```python
# core/config.py
FALLBACK_VERSION = "0.1.0"      # git 태그로 버전을 알 수 없을 때만 사용 (메인 버전 아님)
APP_VERSION = get_app_version() # 위 3단 룰로 결정된 최종 버전 — 앱 전역이 사용
```

| 실행 상황 | 표시 버전 |
|------|-------------------|
| 소스 실행 (`.git` 있음) | 최근 `ver_*` 태그 (예: `0.1.0`) |
| 배포 exe (`core/_version.py` 번들) | 빌드 시점의 태그 버전 |
| git·빌드파일 모두 없음 | `FALLBACK_VERSION` 상수값 |

> 빌드 로그(`dist\buildlog_*.txt`)에도 동일 우선순위로 구한 버전이 출력된다.

---

## 6. 브랜치 구성

콘솔 백본(C1)을 공통 뿌리로, 용도별 백본을 브랜치로 분리한다.  
`main` 에서 PySide6 기반 MotionView 본체를 구현한다.

```
main:   C1 ─────────────────── C2 ──→ ...
           │  tag:Init_Consol         tag:Init_PySide6
           │  (콘솔 Hello World)      (PySide6 빈 윈도우)
           │
           ├── b_qt5 :   C1' ──────────────── C2'
           │              tag:Init_Qt5         (메뉴·헬프 GUI)
           │              (PyQt5 빈 윈도우)
           │
           └── b_pygame : C1'' ─────────────── C2''
                           tag:Init_Pygame      (핀볼 게임)
                           (pygame-ce Hello World)
```

| 브랜치 | 태그 (Init_ 커밋) | 다음 커밋 (태그 없음) |
|--------|-------------------|-----------------------|
| `main` | `Init_Consol`: 콘솔 Hello World / `Init_PySide6`: PySide6 빈 윈도우 | MotionView 본 구현 |
| `b_qt5` | `Init_Qt5`: PyQt5 빈 윈도우 | 메뉴바·헬프 GUI |
| `b_pygame` | `Init_Pygame`: pygame-ce Hello World | 핀볼 게임 |

- `Init_` 태그는 항상 **Hello World 수준의 첫 커밋**에 부착
- 브랜치 prefix `b_` : 재사용 백본 브랜치 구분

---

## 7. 백본으로 재사용

태그 또는 브랜치명으로 원하는 시점의 소스로 이동한다.

```bash
# 태그로 체크아웃 (Init_ 커밋 = Hello World 수준)
git checkout Init_Consol      # 콘솔 venv 백본
git checkout Init_PySide6     # PySide6 빈 윈도우
git checkout Init_Qt5         # PyQt5 빈 윈도우
git checkout Init_Pygame      # pygame-ce Hello World

# 브랜치로 체크아웃 (해당 브랜치의 최신 커밋)
git checkout b_qt5            # PyQt5 메뉴·헬프 GUI
git checkout b_pygame         # pygame-ce 핀볼 게임
git checkout main           # main 최신
```

### 앱 이름 변경

아래 위치를 모두 수정한다.

| 위치 | 변경 내용 |
|------|----------|
| `core/config.py` | `APP_NAME` 상수 수정 |
| `main_MotionView.py` | 파일명 변경 |
| `01_runApp.cmd` | `python main_MotionView.py` → `python main_<새이름>.py` |
| `01_buildPyApp.cmd` | `set APP_NAME=MotionView` → `set APP_NAME=<새이름>` 및 `main_<새이름>.py` |
| `01_distClean.cmd` | `MotionView.spec` → `<새이름>.spec` |
| `.vscode/launch.json` | `name`, `program` 의 `MotionView` → `<새이름>` |

```
예) MyApp 으로 변경 시:
  core/config.py:       APP_NAME = "MyApp"
  main_MotionView.py  → main_MyApp.py (파일명 변경)
  01_runApp.cmd:        python main_MyApp.py
  01_buildPyApp.cmd:    set APP_NAME=MyApp ... main_MyApp.py
  01_distClean.cmd:     MyApp.spec
  .vscode/launch.json:  "Run MyApp" / main_MyApp.py
```

