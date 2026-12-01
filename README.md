# 나의 포트폴리오 (C&C 오픈세션 실습)

GDGoC 대전대학교 Collect & Create(C&C) 2026 오픈세션 실습 저장소입니다.

- **1차 실습**: 템플릿 하나를 골라 `docs` 폴더에 포트폴리오 웹사이트를 만들고, GitHub Pages로 배포합니다.
- **2차 실습**: 웹에서 정보를 모아 Discord로 알림을 보내는 프로그램과 GitHub Actions 워크플로를 추가합니다.

실습 방법은 운영진이 공유한 실습 자료를 따라 주세요.

## 포트폴리오 템플릿

1차 실습 2단계에서 아래 네 가지 중 하나를 고릅니다. 내용 칸은 모두 같고, 배치와 분위기가 다릅니다.

| terminal | sticker |
| --- | --- |
| ![terminal](.agents/skills/portfolio/templates/terminal/preview.png) | ![sticker](.agents/skills/portfolio/templates/sticker/preview.png) |
| 터미널 세션처럼 명령과 출력이 이어지는 배치 | 크기가 다른 타일과 스티커 카드 |

| magazine | sidebar |
| --- | --- |
| ![magazine](.agents/skills/portfolio/templates/magazine/preview.png) | ![sidebar](.agents/skills/portfolio/templates/sidebar/preview.png) |
| 신문 1면처럼 제호와 여러 단 기사 | 왼쪽 프로필 고정, 오른쪽 내용 스크롤 |

## 폴더 구조

```text
.
├── docs/                      # GitHub Pages로 공개되는 사이트 (처음에는 .nojekyll만 있음)
├── .agents/skills/
│   ├── portfolio/             # 템플릿 4종과 채우는 방법 (AI 에이전트용)
│   └── deploy-pages/          # "페이지 배포해줘" 순서 (AI 에이전트용)
├── AGENTS.md                  # AI 에이전트가 먼저 읽는 공통 규칙
└── .env.example               # 2차 실습에서 쓰는 설정 예시
```

## 라이선스

[LICENSE](LICENSE)(MIT)는 템플릿 코드에 적용돼요. 내가 쓴 소개·프로젝트 내용의 권리는 나에게 있고, 원하면 LICENSE의 이름을 내 이름으로 바꿔도 돼요.

템플릿 색 일부는 Hallmark 테마를 참고했습니다. 자세한 내용은 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)를 보세요.

## 한국시리즈 Discord 알림

이 프로젝트는 한국어 위키백과의 [2026년 한국시리즈 문서](https://ko.wikipedia.org/wiki/2026%EB%85%84_%ED%95%9C%EA%B5%AD%EC%8B%9C%EB%A6%AC%EC%A6%88)에서 확인한 1~5차전 결과를 `collected.json`에 저장하고 Discord에 알립니다. 저장된 위키백과 결과는 KBO 공식 기록과 따로 대조하지 않았습니다. 데이터 출처와 라이선스는 [DATA_LICENSE.md](DATA_LICENSE.md)를 참고하세요.

### 로컬 실행

Python 3.12 이상이 필요합니다. 터미널에서 저장소 폴더로 이동한 뒤 실행하세요.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python discord_bot.py
```

위 명령은 Windows PowerShell 기준입니다. macOS/Linux에서는 `. .venv/bin/activate`로 가상환경을 활성화하세요. 기본 실행은 전송하지 않는 미리보기입니다. 실제 전송을 결정한 경우 `.env`의 `DISCORD_WEBHOOK_URL` 설정을 확인하고 다음 명령을 실행하세요.

```powershell
$env:PYTHONUTF8 = '1'
python discord_bot.py --send
```

전송 전에 Discord 채널과 메시지 내용을 확인하세요. `.env`와 웹후크 주소는 공개하거나 커밋하지 마세요.

### GitHub Actions 수동 실행

1. 필요한 파일을 검토하고 직접 Commit 및 Push합니다. `collected.json`, `discord_bot.py`, `requirements.txt`, `.github/workflows/notify.yml`이 포함되어야 합니다. `.env`는 포함하지 마세요. 워크플로 파일은 기본 브랜치에 있어야 수동 실행 메뉴에 표시됩니다.
2. GitHub 저장소의 **Settings → Secrets and variables → Actions → New repository secret**에서 이름을 `DISCORD_WEBHOOK_URL`로 만들고 Discord 웹후크 주소를 값으로 등록합니다. 주소는 문서나 코드에 적지 마세요.
3. 저장소의 **Actions → Discord 알림 → Run workflow**에서 브랜치를 선택하고 실행합니다.
4. 실행 상세 화면에서 결과와 오류를 확인하고, Discord 채널에서 다섯 항목이 모두 표시되는지 확인합니다.

버튼을 누르면 해당 브랜치에 저장된 `collected.json`을 그대로 보냅니다. 새 수집이나 예약 실행은 하지 않습니다. [GitHub 수동 실행 안내](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)를 참고하세요.

### 자주 나는 오류

- 웹후크 주소가 없다는 오류: 로컬 `.env` 또는 GitHub Repository Secret 이름 `DISCORD_WEBHOOK_URL`을 확인하세요. `.env` 파일이 있으면 환경 변수보다 우선합니다.
- HTTP 401 또는 404: 웹후크가 유효한지 확인하고 필요하면 새 웹후크를 만들어 설정을 갱신하세요.
- HTTP 403: 요청이 거부된 상태입니다. 원인은 응답 코드만으로 확정할 수 없으므로 웹후크 설정과 네트워크 접근을 확인하세요.
- HTTP 429: 안내된 시간만큼 기다리세요. 자동 재전송하지 않습니다.
- 전송 결과가 불확실함: 중복을 피하려고 자동 재전송하지 않습니다. Discord 채널을 먼저 확인하세요.
- Actions 목록에 워크플로가 없음: 워크플로가 기본 브랜치에 반영됐는지와 저장소 Actions 설정을 확인하세요.

다음 과제: 예약 실행으로 매일 자동 알림 받기 (수집처 이용 조건 확인 후)
