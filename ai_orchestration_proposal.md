# AI 오케스트레이션 워크플로우 제안 (AI Workflow Orchestration)

이 문서는 여러 AI 모델(Claude, Codex, Gemini)을 각 소프트웨어 개발 수명 주기(SDLC) 단계에 맞게 통합하고 자동화하는 전략을 정의합니다.

## 1. 핵심 전략: 문서 기반의 파이프라인 (Document-Driven Pipeline)

각각의 AI 도구들은 서로 직접 소통할 수 없으므로, **버전 관리되는 마크다운(Markdown) 문서**를 매개체로 사용해야 합니다. 이전 단계의 AI가 생성한 산출물(기획/설계 문서)이 다음 단계 AI(구현)의 **시스템 프롬프트(지시문)**로 주입되는 구조를 만듭니다.

### 구조적 디렉토리 설계 (제안)
프로젝트 루트에 AI 간의 '컨텍스트 공유'를 위한 전용 디렉토리(`.ai/` 또는 `docs/`)를 구성합니다.
```text
ai_workflow/
├── docs/                # 각 AI 단계의 산출물 저장소 (SSOT: Single Source of Truth)
│   ├── 01_PRD.md        # 기획서 (Claude가 작성)
│   ├── 02_DESIGN.md     # 아키텍처 및 시스템 설계도 (Claude/Gemini가 작성)
│   ├── 03_TASKS.md      # 구현 태스크 보드 (할 일 목록)
│   └── 04_REVIEW.md     # 코드 리뷰 및 취약점 분석 결과
├── src/                 # 실제 소스 코드 (Codex/Gemini CLI가 작성)
├── tests/               # 테스트 코드 (Gemini CLI가 작성)
└── GEMINI.md            # Gemini CLI 등 로컬 AI 도구의 전역 설정 및 지침
```

---

## 2. 단계별 AI 역할 및 핸드오버(Handover) 프로세스

### 단계 1: 기획 및 설계 (Planning & Design)
*   **주력 AI:** Claude (강력한 추론, 긴 문맥 이해, 복잡한 시스템의 구조화 능력)
*   **프로세스:**
    1. 사용자가 요구사항을 Claude에게 전달하여 상세 기획안을 요구합니다.
    2. Claude가 요구사항을 분석하여 `docs/01_PRD.md` 와 `docs/02_DESIGN.md`를 생성합니다.
    3. 설계 문서에는 반드시 **API 스펙, 데이터 모델, 제약 조건**이 명확히 포함되어야 합니다.

### 단계 2: 구현 (Implementation)
*   **주력 AI:** Gemini CLI (또는 IDE 플러그인 환경의 Copilot/Codex)
*   **프로세스:**
    1. 사용자가 로컬 터미널에서 Gemini CLI를 실행합니다.
    2. 명령어 예시: `"docs/02_DESIGN.md를 기반으로 src/ 디렉토리에 핵심 로직을 구현해줘."`
    3. Gemini CLI는 설계서를 읽고(`read_file`), 로컬 파일 시스템에 코드를 생성 및 수정(`write_file`, `replace`)합니다.

### 단계 3: 검증 및 테스트 (Verification & Testing)
*   **주력 AI:** Gemini CLI (단위 테스트 작성/실행) + Claude (복잡한 로직의 코드 리뷰)
*   **프로세스:**
    1. **단위 테스트:** Gemini CLI에게 `"작성된 src/ 코드에 대한 테스트 코드를 tests/ 디렉토리에 작성하고 실행해줘"`라고 요청합니다. CLI 환경이므로 직접 테스트 명령어를 실행하고 오류를 즉시 수정할 수 있습니다.
    2. **심층 리뷰 (선택):** 핵심 로직 파일(`.py`, `.ts` 등)을 복사하여 Claude에게 전달, 보안 취약점이나 아키텍처 결함 리뷰를 요청합니다. 결과를 `docs/04_REVIEW.md`에 저장하여 다시 Gemini CLI가 반영하도록 합니다.

### 단계 4: 배포 (Deployment)
*   **주력 AI:** Gemini CLI (또는 ChatGPT)
*   **프로세스:**
    1. 현재 프로젝트 구조와 환경에 맞는 CI/CD 파이프라인 (GitHub Actions, Dockerfile, Makefile 등) 스크립트를 생성하도록 지시합니다.
    2. 프롬프트 예시: `"현재 의존성 파일과 소스 코드를 분석하여 Dockerfile과 docker-compose.yml을 작성하고 빌드 테스트를 진행해줘."`

---

## 3. 통합을 위한 자동화 도구 (Automation Tooling)

단순히 문서를 주고받는 것을 넘어, 로컬 환경에서 파이프라인을 자동화할 수 있는 스크립트(예: Makefile, npm scripts)를 도입하여 AI 통합 효율을 극대화합니다.

**예시: Makefile 활용**
```makefile
# Makefile 예시 (명령어 한 줄로 컨텍스트를 주입)

# 설계 문서를 바탕으로 Gemini CLI에게 구현 지시
implement-api:
	gemini-cli "docs/02_DESIGN.md를 읽고 API 엔드포인트를 src/api에 구현해."

# 전체 테스트 코드를 작성하고 실행하라는 지시
auto-test:
	gemini-cli "src/ 폴더의 모든 파일을 검토하고 누락된 테스트를 작성한 후 테스트를 실행해."
```

## 4. 요약 및 권장 사항

1.  **AI 도구의 성격 분리:**
    *   **사고력(Thinking) & 구조화:** Claude
    *   **실행력(Doing) & 파일 조작:** Gemini CLI, Codex
2.  **모든 산출물의 파일화:** 웹 UI에서의 대화에 의존하지 않고, 모든 중간 단계(기획, 설계, 리뷰)를 프로젝트 폴더 내 `.md` 파일로 저장하여 언제든 다른 AI 도구가 읽어들일 수 있는 '컨텍스트'로 활용합니다.
3.  **명확한 `GEMINI.md` 규칙 활용:** AI가 코드를 짤 때 준수해야 할 컨벤션을 명시하여, 여러 도구가 개입해도 일관된 코드 품질을 유지합니다.
