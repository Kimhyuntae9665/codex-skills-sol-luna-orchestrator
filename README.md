# Sol–Luna Orchestrator for Codex

[![Validate](https://github.com/Kimhyuntae9665/codex-skills-sol-luna-orchestrator/actions/workflows/validate.yml/badge.svg)](https://github.com/Kimhyuntae9665/codex-skills-sol-luna-orchestrator/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Codex의 루트 지휘자는 **GPT-5.6 Sol**, 범위가 명확한 작업자는
**GPT-5.6 Luna + Max reasoning**으로 구성하는 공개 Skill/Plugin입니다.

```text
사용자
  └─ GPT-5.6 Sol (root orchestrator)
       ├─ 목표 해석·계획·작업 분해
       ├─ Luna worker 결과 검토·통합
       └─ 최종 답변 책임
            └─ luna_worker (GPT-5.6 Luna, Max)
                 └─ 범위·완료 조건이 명확한 독립 작업
```

## 무엇을 설정하나요?

Skill을 실행하면 기존 설정을 통째로 덮어쓰지 않고 다음 값만
`~/.codex/config.toml`에 추가하거나 갱신합니다.

```toml
model = "gpt-5.6-sol"
model_reasoning_effort = "max"

[features]
default_mode_request_user_input = true

[agents]
enabled = true
default_subagent_model = "gpt-5.6-luna"
default_subagent_reasoning_effort = "max"
```

그리고 `~/.codex/agents/luna-worker.toml`에 `luna_worker` 역할을 설치합니다.
기존 파일이 바뀌는 경우 같은 폴더에 `*.backup-YYYYMMDD-HHMMSS` 백업을
먼저 만듭니다.

`default_mode_request_user_input = true`는 지원되는 Codex 화면에서 Plan
모드가 아니어도 구조화된 사용자 확인 도구를 사용할 수 있게 합니다.
중요한 선택이 필요한 상황에서 잘못된 가정으로 바로 실행할 가능성을
낮추지만, 모든 판단마다 질문하도록 강제하는 옵션은 아닙니다.

## 설치

### 방법 1 — Plugin으로 설치하기 (권장)

Codex CLI에서 이 공개 GitHub Marketplace를 추가하고 Plugin을 설치합니다.

```powershell
codex plugin marketplace add Kimhyuntae9665/codex-skills-sol-luna-orchestrator --ref main
codex plugin add sol-luna-orchestrator@sol-luna-orchestrator
```

설치 후 새 Codex 세션을 시작하고 `/skills`에서 **Sol Luna Orchestrator**를
선택한 뒤 다음처럼 요청하세요.

```text
Sol을 루트 지휘자로, Luna Max를 worker로 설정하고 검증해줘.
```

### 방법 2 — 독립형 Skill로 설치하기

Codex에서 `$skill-installer`에 GitHub의 Skill 경로를 전달하세요.

```text
$skill-installer Install the skill from https://github.com/Kimhyuntae9665/codex-skills-sol-luna-orchestrator/tree/main/plugins/sol-luna-orchestrator/skills/sol-luna-orchestrator
```

설치 후 새 세션에서 다음처럼 명시적으로 실행할 수 있습니다.

```text
$sol-luna-orchestrator 내 Codex를 Sol 지휘자 + Luna Max worker 구성으로 설정하고 검증해줘.
```

독립형 설치 위치는 `$CODEX_HOME/skills/sol-luna-orchestrator`이며,
`CODEX_HOME`이 없으면 보통 `~/.codex/skills/sol-luna-orchestrator`입니다.

## 미리보기와 검증

Skill 내부 스크립트는 Python 3.11 이상과 표준 라이브러리만 사용하며
네트워크에 접속하지 않습니다.

```powershell
python scripts/configure_sol_luna.py --dry-run
python scripts/configure_sol_luna.py
python scripts/configure_sol_luna.py --check
codex doctor
```

- `--dry-run`: 변경 예정 diff만 표시
- 기본 실행: 백업 후 필요한 값만 적용
- `--check`: 파일을 쓰지 않고 목표 상태 확인

설정 후에는 반드시 새 Codex 세션을 시작해야 새 모델과 Agent 역할이
적용됩니다.

## 이 구성이 잘 맞는 작업

- Sol이 요구사항 해석과 작업 분해를 맡고 여러 독립 작업을 통합할 때
- Luna가 테스트, 문서화, 제한된 파일 수정처럼 완료 조건이 명확한 일을 맡을 때
- worker가 범위를 넓히지 않고 결과와 검증 근거만 간결하게 반환해야 할 때

다음은 Luna에 바로 넘기지 않는 편이 좋습니다.

- 범위 자체가 불명확한 작업
- 여러 시스템이 강하게 얽힌 고위험 변경
- 추가 권한이나 사용자 결정이 필요한 작업
- 최종 방향과 우선순위를 정해야 하는 작업

## 알아둘 점

- `Max`는 보통 더 많은 추론 토큰과 시간을 사용합니다.
- 설정이 올바르더라도 계정, 제공자 또는 조직 정책에 두 모델이 없으면 실행할 수
  없습니다.
- Agent 기본값은 위임을 가능하게 할 뿐, 모든 작업의 자동 위임을 보장하지 않습니다.
- 프로젝트 또는 관리형 설정이 사용자 설정보다 우선할 수 있습니다.
- 이 저장소는 Codex CLI `0.146.1`에서 검증했습니다. Codex 설정 형식은 이후
  버전에서 바뀔 수 있습니다.
- GitHub Marketplace로 공개 설치할 수 있지만, OpenAI의 Universal Public
  Plugins Directory 등재는 별도의 심사·제출 절차입니다.

## 저장소 구조

```text
.agents/plugins/marketplace.json
plugins/sol-luna-orchestrator/
  .codex-plugin/plugin.json
  skills/sol-luna-orchestrator/
    SKILL.md
    agents/openai.yaml
    assets/luna-worker.toml
    references/configuration.md
    scripts/configure_sol_luna.py
tests/
```

## English quick start

This plugin configures GPT-5.6 Sol as the Codex root orchestrator and GPT-5.6
Luna at Max reasoning as the default worker. It preserves unrelated TOML,
creates timestamped backups, supports dry runs, and verifies the result.

```bash
codex plugin marketplace add Kimhyuntae9665/codex-skills-sol-luna-orchestrator --ref main
codex plugin add sol-luna-orchestrator@sol-luna-orchestrator
```

Start a new Codex session, open `/skills`, select **Sol Luna Orchestrator**, and
ask it to configure and verify the setup.

## 공식 문서

- [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)
- [Codex models](https://learn.chatgpt.com/docs/models)
- [Build skills](https://learn.chatgpt.com/docs/build-skills)
- [Package plugins](https://developers.openai.com/plugins/build/plugins)

## License

[MIT](LICENSE)
