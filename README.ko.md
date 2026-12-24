# agentcli

[English](README.md) | [한국어](README.ko.md)

**Claude Code, Codex, GitHub Copilot CLI를 Python 앱의 세션형 AI 백엔드로 붙이기 위한 경량 클라이언트입니다.**

`agentcli`는 또 하나의 agent CLI가 아닙니다. 이미 사용자의 컴퓨터에 설치되고 로그인된 agentic CLI를 Python 제품이나 자동화 코드 안에서 호출할 때 필요한 세션, 스트리밍, 사용량 기록, 지시문 변경 감지, provider fallback을 하나의 API로 묶는 작은 라이브러리입니다.

---

## 이 프로젝트는 무엇인가

제품이나 자동화 파이프라인에서 Claude Code, Codex, GitHub Copilot CLI를 장기 실행 AI 백엔드처럼 다루고 싶을 때 사용합니다.

```python
resp = await client.chat_async(
    "이 저장소를 검토하고 주요 위험을 요약해줘.",
    provider="codex",
    owner="my-app",
    alias="repo-reviewer",
    cwd="/path/to/project",
)
```

호스트 앱은 일반적인 Python API를 사용합니다. 실제 도구 실행, 인증, 로컬 설정, 네이티브 세션은 각 provider CLI가 계속 소유합니다.

## 이 프로젝트가 아닌 것

- Claude Code, Codex, GitHub Copilot CLI의 대체품이 아닙니다.
- hosted LLM API 클라이언트나 인증 정보 중계기가 아닙니다.
- 자체 tool loop를 가진 풀 agent framework가 아닙니다.
- 여러 CLI의 네이티브 히스토리를 복사/동기화하는 session-sync 제품이 아닙니다.

각 사용자는 자기 환경에서 provider CLI를 설치하고 로그인해야 합니다. `agentcli`는 인증 정보, 세션, provider 바이너리를 포함하지 않습니다.

## 왜 필요한가

Claude Code, Codex CLI, GitHub Copilot CLI는 비슷한 문제를 풀지만 세션 방식, 출력 이벤트, 권한 옵션이 서로 다릅니다.

| | Claude Code | Codex CLI | GitHub Copilot CLI |
|---|---|---|---|
| 세션 | `--session-id`, `--resume <sid>` | `codex exec resume <sid>` | `--resume=<sid>`, `--name=<alias>` |
| 스트리밍 | `--output-format stream-json` | `--json` JSONL | `--output-format json` JSONL |
| 권한/샌드박스 | `--permission-mode`, `--allowedTools` | `-s <mode>`, `-c approval_policy=...` | `--allow-tool`, `--deny-tool`, `--add-dir` |
| 세션 저장 | `~/.claude/projects/<cwd>/<sid>.jsonl` | `~/.codex/sessions/.../<sid>.jsonl` | Copilot CLI가 관리 |

`agentcli`는 이 차이를 하나의 계약으로 감싸서 앱이 provider별 glue code를 직접 다시 만들지 않게 합니다.

중요한 경계는 단순 `subprocess.run(...)`보다 위에 있습니다. `agentcli`는 `owner + alias + cwd` 기반 agent identity, 네이티브 세션 handle, 사용량 집계, 지시문 freshness, 안전한 health output, 표준화된 streaming error, 명시적 fallback 정책을 제공합니다.

## 프로젝트 상태

현재 상태는 public beta입니다. API는 테스트되어 있고 실제 통합에 사용할 수 있지만, provider CLI들이 빠르게 바뀌기 때문에 1.0 전까지는 작은 breaking change가 있을 수 있습니다.

더 자세한 제품 경계는 [docs/positioning.ko.md](docs/positioning.ko.md)를 보세요.

### v0.7.6 보안 보강

v0.7.6에는 `fix/security-hardening`에서 개발한 보안 보강을 포함합니다.
[변경 보고서](docs/security-hardening.ko.md)와
[운영 지침](docs/operations.ko.md)을 확인하십시오.

- 대화는 동일한 `owner`와 정규화한 작업 경로를 요구합니다. 다른 owner의
  `inject_context`는 호스트의 `context_authorizer` 승인이 필요합니다. owner는 인증이 아닙니다.
- 프로필의 도구·MCP 정책을 전달하고 미지원 보안 옵션·제한을 잃는 fallback은
  차단합니다. Codex resume 정책 변경에는 `new_session=True`가 필요합니다.
  Claude 기본 `env="explicit"`도 제한 정책입니다. `fallback=True`만으로 동등한
  정책이 확인되지 않은 다른 native provider로 전환하지 않습니다.
- Windows batch shim은 해석기를 직접 실행하며 알 수 없는 wrapper는 거부합니다.
  materialization은 사용자 스킬을 삭제하지 않습니다.
- Kiro 파일 접근 권한을 명시하고 파일 크기는 기본 1 MiB로 제한합니다.
- 같은 세션의 클라이언트·호출 모드·로컬 SQLite 프로세스를 조정합니다.
  다중 서버 writer는 별도 조정과 네이티브 히스토리 접근 구성이 필요합니다.
- 명시한 `wall_timeout`은 재시도 전체에 공유하며 기본 `timeout`은 시도별로
  유지합니다. 도구의 외부 변경은 rollback되지 않습니다. 정리·잠금 대기 시간은
  실행 예산을 넘을 수 있습니다. 진단 trace는 본문을 제외하는 schema 2입니다.

### 서비스별 독립 인증

서비스 client마다 `LLMClient(..., auth_profile=AuthProfile(...))`로 연결합니다.
공용 머신 로그인·전역 환경 변수 변경 없이 인증과 네이티브 CLI 경로를 분리합니다.
토큰 교체·비활성화는 해당 client의 이후 호출에만 적용하며 진행 중인 호출은
스냅샷을 유지합니다. Claude OAuth/API key·Codex API key/프로필 내부 auth.json·
명시적 Copilot GitHub 토큰을 지원합니다. 프로필 모드에서 Kiro는 미지원입니다.

[서비스 인증 문서](docs/service-auth.ko.md)에 준비·동시 실행·교체 예제와 보안
경계를 정리했습니다. 프로필 없는 client는 기존 공유 인증을 유지하며 기존 서비스는
자동 이행되지 않습니다.

## 핵심 설계 원칙

**대화 히스토리의 single source of truth는 provider CLI 세션입니다.** 라이브러리는 provider별 `session_id`만 저장하고 이전 대화를 prompt에 다시 주입하지 않습니다. 이 원칙 때문에 토큰 중복, 히스토리 중복 저장, 예측하기 어려운 context 증가를 피할 수 있습니다.

- 새 호출은 새 CLI 세션을 만들거나 기존 `session_id`로 resume합니다(전 플랫폼). Claude는 첫 호출에서 `--session-id`를 발급하고 이후 같은 대화에서 `--resume <sid>`로 이어갑니다(Claude Code 2.1.x에서 검증, resume해도 동일 ID 유지). 과거 Windows hang(issue #4)은 stdin이 항상 EOF가 되도록 spawn하면서 전제가 해소되어 Windows resume 가드를 제거했습니다(issue #27, Windows 11에서 검증 완료).
- `Conversation.metadata["session_id:<provider>"]`만 저장합니다.
- `system_prompt`와 `AgentProfile.instructions`는 해당 지시문 hash를 세션이 아직 보지 않았거나 변경되었을 때만 주입합니다.
- 세션이 없는 custom provider를 추가할 경우에만 라이브러리가 이전 messages를 직렬화할 수 있습니다.

이 원칙은 프로젝트의 4대 불변식 중 하나입니다. 전체 목록(런타임 의존성 0, 세션 = 단일 진실 소스, 세 provider 정규화, 한/영 문서 페어링)은 [설계 불변식](docs/positioning.ko.md#설계-불변식)을 보세요.

### 히스토리 사용 방식 선택

모든 호출은 세 가지 히스토리 모드 중 하나를 명시적으로 선택합니다.

| 모드 | 방법 |
|---|---|
| CLI 네이티브 세션 (기본) | 같은 `owner` + `alias` → provider 자체 세션을 resume. 이전 턴은 CLI가 기억. |
| 호스트 주입 컨텍스트 | `inject_context=[{"conversation_id": ..., "limit": 10, "agent": ""}]` — 호스트가 큐레이션한 메시지를 라벨된 컨텍스트 블록으로 프롬프트에 직렬화. 세션 provider에도 적용됨. |
| 히스토리 미사용 | `new_session=True` — 이 호출만 새 CLI 세션에서 시작 (이후 alias는 새 세션을 추적). 또는 새 alias 사용. |

provider CLI가 자기 실행 환경을 소유하므로, `cwd`의 프로젝트 레벨
`CLAUDE.md`/`AGENTS.md`, Agent Skills(`.claude/skills/`), 커스텀
서브에이전트(`.claude/agents/`)는 CLI가 네이티브로 로드합니다 —
Claude Code 2.1.x 대상 E2E로 검증.

## 저장소 모델

`agentcli`의 저장소는 chat transcript 보관용이 아니라 **세션 라우팅과 사용량 감사**를 위한 것입니다.

- `MemoryStore`는 기본 경량 저장소입니다.
- `SQLiteStore`는 alias, provider session ID, instruction hash, usage row를 프로세스 재시작 후에도 유지합니다.
- Claude/Codex/Copilot은 자체 세션 히스토리를 소유하므로 SQLite `messages` 테이블은 비어 있습니다.
- message API는 나중에 추가될 수 있는 세션 없는 custom provider를 위해 남아 있습니다.

## 설치

```bash
# 첫 PyPI 릴리즈 이후:
pip install agentcli-py

# 그 전에는 공개 GitHub 저장소에서 직접 설치:
pip install "agentcli-py @ git+https://github.com/saintiron82/agentcli.git@v0.7.7"

# 로컬 개발:
pip install -e /path/to/agentcli
```

Python 3.11 이상이 필요합니다. 런타임 의존성은 없습니다.

실제 호출 시점에는 아래 CLI가 사용자의 `PATH`에서 발견되어야 합니다.

- `claude` (Claude Code)
- `codex`
- `copilot` 또는 `gh copilot`

## 빠른 시작

```python
import asyncio
from agentcli import LLMClient, MemoryStore

async def main():
    client = LLMClient(store=MemoryStore())

    health = client.health_check("claude")
    if not health.ok:
        raise RuntimeError(health.suggested_action or health.message)

    resp = await client.chat_async(
        "이 저장소를 세 문장으로 요약해줘.",
        provider="claude",
        model=client.select_model("claude", "sonnet"),
        strict_model=True,
        owner="demo",
        alias="repo-summary",
        cwd="/path/to/workspace",
        reset_on_instruction_change=True,
        wall_timeout=300,
    )
    if not resp.content:
        raise RuntimeError(resp.suggested_action or resp.error)
    print(resp.content)

asyncio.run(main())
```

명시한 provider 호출은 기본적으로 그 provider만 시도합니다. 다른 provider로 넘어가는 fallback은 명시적으로 켜야 합니다.

```python
resp = await client.chat_async(
    "Claude를 먼저 시도하고 실패하면 fallback chain을 사용해줘.",
    provider="claude",
    fallback=True,
)
```

## 주요 기능

- `LLMClient.chat`, `chat_async`, `chat_stream`
- `owner + alias + cwd` 기반 장기 세션 identity
- provider별 session ID 저장과 resume
- 명시적 provider/model 선택
- opt-in fallback
- health check와 UI/log-safe `ProviderHealth.public_dict()`
- usage stats와 cached token 집계
- `AGENTS.md`, `CLAUDE.md`, `GUIDE.md`, `AGENTS.override.md` 변경 감지
- `AgentProfile`과 `AgentRegistry` 기반 instruction materialization
- `MemoryStore`와 `SQLiteStore`

## 보안과 운영 경계

기본 provider 설정은 개발 편의성에 맞춰 비교적 permissive합니다. 멀티테넌트 또는 신뢰할 수 없는 작업공간에 넣을 때는 provider별 권한 옵션을 직접 좁혀야 합니다.

```python
from agentcli.providers.claude import ClaudeProvider
from agentcli.providers.codex import CodexProvider
from agentcli.providers.copilot import CopilotProvider
from agentcli.providers.kiro import KiroProvider
from agentcli import ProviderRegistry

registry = ProviderRegistry()
registry.register(ClaudeProvider(
    permission_mode="default",
    allowed_tools=["Read", "Grep"],
    disallowed_tools=["Bash"],
))
registry.register(CodexProvider(
    sandbox_mode="workspace-write",
    full_auto=False,
))
registry.register(CopilotProvider(
    allow_all_tools=False,
    allowed_tools=["Read", "Grep"],
    disallowed_tools=["Bash"],
    add_dirs=["/tmp"],
))
# KiroProvider 기본값은 trust_all=True (모든 도구 호출 자동 승인).
# 멀티테넌트/신뢰할 수 없는 환경에서는 trust_all=False 와 trust_tools 로 좁혀야 한다.
registry.register(KiroProvider(
    trust_all=False,
    trust_tools=["Read", "Grep"],
))
```

### 신뢰할 수 없는 입력 (claude, v0.7.7)

Claude Code는 프롬프트에 `@경로`가 있으면 **모델이 돌기 전에** 그 파일 내용을
붙입니다. 도구를 모두 끄거나(`--tools ""`) `--safe-mode`를 켜도 마찬가지입니다
(Claude Code 2.1.356에서 확인). agentcli는 받은 글을 그대로 넘기므로, 외부 글(웹
사용자, 메일, 문서)을 Claude에 넣는 서비스에서는 그 글로 서버 파일을 읽을 수
있습니다. 예: `@/etc/passwd`, `@"C:\공백 있는 경로\secret.txt"`, 작업 폴더의
`@notes.txt`.

이런 서비스에서는 `untrusted_input`을 켭니다. 기본값은 꺼짐이라 로컬 개발에서는
`@파일` 첨부가 그대로 동작합니다.

```python
provider = ClaudeProvider(untrusted_input=True)          # 생성자 기본값
client.chat(text, provider="claude",
            provider_options={"untrusted_input": True})   # 또는 호출 단위
session = await open_warm(untrusted_input=True)           # 상주 세션
```

켜면 이렇게 동작합니다.

- 프롬프트의 모든 `@`를 전각 `＠`(U+FF20)로 바꿉니다. 프롬프트에 직렬화되는
  호스트 주입 이력도 포함됩니다. CLI는 아무것도 붙이지 않습니다. 이것이 주
  방어이고 CLI 버전과 상관없이 동작합니다.
- 설치된 CLI의 `--help`에 `--restricted`가 있으면 붙입니다. 구버전 CLI에는
  경고를 남기고 치환만 적용합니다.
- 빌트인 도구는 `allowed_tools`에 적은 것만 남기고, 없으면 `--tools ""`로 모두
  끕니다. `--restricted`만으로는 `Read` 도구가 작업 폴더 파일을 읽었습니다
  (2.1.356에서 확인). `allowed_tools`에 적은 MCP 도구는 유지합니다.
- 기본값 `bypassPermissions`는 `default`로 내립니다. `--restricted`가 bypass를
  거부하기 때문입니다. 옵션과 함께 `permission_mode="bypassPermissions"`를
  직접 넘기면 `ValueError`가 납니다.
- 답변의 `＠`는 `@`로 되돌려 메일 주소가 정상으로 보이게 합니다(`text`,
  `thinking`, `done` 청크, `LLMResponse.content`, 상주 세션 `send`/`stream`.
  상주 세션 `stream_events`의 원본 이벤트는 그대로 둡니다).
- system 프롬프트와 `AgentProfile` 지시문은 호스트가 쓴 글로 보고 바꾸지
  않습니다.
- 이 옵션은 Claude만 지원합니다. 다른 provider에 넘기면 오류가 나고, fallback도
  이 옵션이 없는 provider로 넘어가지 않습니다. `codex exec`(0.167.2)에서는
  `@경로` 첨부가 없었지만, 도구와 MCP 서버로 파일을 읽을 수 있으니 따로 좁혀야
  합니다. Copilot과 Kiro는 확인하지 못했습니다.

### 호출 시점 provider 옵션 (MCP & 권한)

위 생성자 플래그는 provider 인스턴스 단위로 고정된다. 도구/권한/MCP 서버를
**호출마다** 바꾸려면 — 예: *같은* 대화를 읽기 전용에서 행위로 전환 —
`chat`/`chat_async`/`chat_stream` 에 `provider_options` 를 넘긴다. 각 키는 그
키를 받는 provider에게 전달하되, 미지원 보안 제어는 `ValueError`로 거부한다.
제한된 fallback은 정책 동등성을 확인할 수 있을 때만 허용한다. 비보안 미지원
키는 무시한다. Codex 정책 변경은 새 세션이 필요하다.

```python
# 읽기 턴: plan 권한, 외부 도구 없음.
client.chat("열린 이슈를 요약해줘.", provider="claude",
            owner="team", alias="triager",
            provider_options={"permission_mode": "plan"})

# 같은 세션에서 행위 턴: 외부 MCP 서버를 붙이고 쓰기 도구를 허용. 대화는
# 이어지고 권한/도구만 바뀐다.
client.chat("이슈 #154에 'investigating' 코멘트 달아줘.", provider="claude",
            owner="team", alias="triager",
            provider_options={
                "permission_mode": "acceptEdits",
                "mcp_config": {"pair": {                # ClaudeProvider 가
                    "type": "http",                     # {"mcpServers": ...} 로 감쌈
                    "url": "https://pair.example/mcp",
                    "headers": {"Authorization": "Bearer <token>"}}},
                "strict_mcp_config": True,              # 주변 MCP 설정 무시
                "allowed_tools": ["mcp__pair__add_comment"]})
```

지원하는 `provider_options` 키:

- **claude** — `mcp_config`(dict → `--mcp-config` 로 직렬화, 또는 경로/JSON
  문자열), `strict_mcp_config`, `permission_mode`, `allowed_tools`,
  `disallowed_tools`, `env`(환경 티어), `lean`, `isolated`,
  `exclude_dynamic_system_prompt`(캐시 안정 프리픽스), `debug`,
  `debug_log_path`, `partial_messages` (스트리밍 전용).
- **codex** — `mcp_config`, `sandbox_mode`, `approval_policy`. codex 는 MCP 서버를
  `~/.codex/config.toml` 에서 읽으므로, codex 의 `mcp_config` 는 **codex 네이티브
  형태** — `{name: {url, bearer_token_env_var?}}`(HTTP; 토큰은 inline 헤더가 아니라
  환경변수 *이름*) 또는 `{name: {command, args?, env?}}`(stdio) — 이고, 각 서버를
  호출 시점에 `-c mcp_servers.<name>=<toml>` 로 주입한다. 쓰기 권한이 필요한 행위
  턴은 `provider_options={"sandbox_mode": "workspace-write"}` 를 `new_session=True`
  와 함께 쓴다(resume 는 `-s` 무시). **주의:** 비대화형 `codex exec` 에서 MCP 도구
  호출은 codex 의 승인 게이트를 통과해야 하며, 그렇지 않으면 취소된다
  (`user cancelled MCP tool call`) — 승인 설정을 그에 맞게 조정할 것.

`mcp_config` 는 **provider 별 형태**다: claude 는 `{name: {type, url, headers}}`
(`mcpServers` 로 감쌈), codex 는 위 `mcp_servers` 스키마. `cwd` 안의 파일만
편집한다면 `mcp_config` 는 필요 없다 — 생성자 `permission_mode`/`allowed_tools`
(또는 이 호출 시점 오버라이드)로 충분하다.

### 환경 티어 (claude) — spawn 된 CLI 가 무엇을 상속하는가

spawn 된 `claude` 프로세스는 호스트 머신의 Claude Code 커스터마이즈 — MCP
서버·skills·CLAUDE.md·hooks — 를 상속할 수 있다. 임베드된 백엔드에서 이것은
거의 항상 원하는 동작이 아니다: 서비스와 무관한 툴 정의가 매 턴 실려가고
(issue #56 실측: 같은 요청이 794k prompt 토큰/타임아웃 vs 196k/성공), 서비스를
돌리는 머신에 뭐가 깔렸느냐에 따라 동작이 달라져 재현성이 깨진다. 무엇을 들고
들어갈지는 `env` 한 축이다:

| 티어 | 들어가는 것 | ctx 토큰* | 용도 |
|---|---|---:|---|
| `"inherit"` | 호스트의 전부 (0.7.2 이전 기본) | 50.7k | 호스트 구성을 *원하는* 개발 도구 |
| `"explicit"` — **기본** | 지정한 것만 — `mcp_config`, `allowed_tools`, 시스템 프롬프트 — + 빌트인 툴 | 31.6k | 임베드된 백엔드 |
| `"isolated"` | 빌트인 툴만; 명시 `mcp_config` 도 죽음 (`--safe-mode`, issue #56) | 29.5k | 강한 격리 + 툴 유지 |
| `"lean"` | 없음 — 커스터마이즈도 툴도 없음 | 4.8k | 단일 completion |

*같은 한 줄 프롬프트, MCP 서버 2개 + skill 28개 깔린 개발 머신, Claude Code
2.1.229.

```python
ClaudeProvider()                       # explicit: 지정한 mcp_config/allowed_tools 만
ClaudeProvider(env="inherit")          # 0.7.2 이전 상속 동작 복원
client.chat(..., provider_options={"env": "inherit"})    # 호출 시점에도
```

**0.7.2 브레이킹 체인지:** 기본이 `inherit` 였다. 호스트 MCP 서버/skills/
CLAUDE.md 에 의존하던 호출은 이제 `env="inherit"` 를 명시해야 한다.
`lean=True` / `isolated=True` 는 해당 티어의 부울 별칭으로 계속 동작하며,
`env` 와 동시에 주면 `ValueError`.

`explicit`/`isolated` 의 툴 배선: `allowed_tools` 의 빌트인 이름은
`--tools`(정의 allowlist — 턴당 컨텍스트를 실제로 ~1/3 줄이는 것이 실측됨)로
가고, `mcp__*` 이름이 하나라도 섞이면 목록 전체가 `--allowedTools`(권한
게이트)로 가서 자기 MCP 서버의 툴을 좁히는 패턴이 계속 동작한다.
`mcp_config` 는 `explicit` 에서 동작한다 — 그것이 이 티어의 존재 이유다
(`--setting-sources ""` 는 ambient 상속을 끊되 명시적 `--mcp-config` 는
존중한다; 둘 다 죽이는 `--safe-mode` 와의 결정적 차이) — `isolated`/`lean`
에서는 무시된다. `explicit` 의 알려진 한계: CLAUDE.md auto-discovery 는 CLI
의 별개 메커니즘이라 ~1k 토큰이 여전히 실린다 — 그것까지 막아야 하면
`isolated` 를 쓴다. 세션 resume 은 모든 티어에서 동작한다(라이브 검증).

### 성능 가이드 (claude)

내 상황에 맞는 답만 바로 원하면 [요리책](docs/cookbook.ko.md)에 케이스별
복붙 처방(대량 배치, 임베딩, 캐싱, Windows, 병렬, 업그레이드)이 있다. 이
섹션은 그 처방들의 원리를 설명한다.

`claude -p` 호출에서 시간이 어디로 가는지, 어떤 레버가 어느 부분을 줄이는지.
별도 표기 없으면 전부 Claude Code 2.1.229 / macOS 실측이다.

**1. 호출의 해부.** 벽시계 = 하네스 부팅 + 컨텍스트 처리 + 출력 생성.
실제 2만자 "문서 정리" 작업:

| 티어 | wall | 누적 ctx 토큰 | 무슨 일이 있었나 |
|---|---:|---:|---|
| `inherit` | 369.6초 | 592,752 | 모델이 멀티턴 툴 루프로 방황 |
| `explicit` | 265.4초 | 529,211 | 여전히 툴 루프(빌트인 툴이 있으므로) |
| `lean` | 145.6초 | 25,563 | 단일 턴; wall ≈ 순수 출력 생성 |

**워크로드로 티어를 고른다**: 텍스트 변환만 하는 데이터 파이프라인 →
`lean`(툴은 느려지게만 한다); 툴이 필요한 임베디드 에이전트 → `explicit`;
로컬 MCP/skills 를 원하는 호스트 통합 개발 도구 → `inherit`.

**2. 부팅 (~1–3초, 구버전 CLI 는 3–11초였다).** agentcli 는 0.7.3 부터 모든
자식을 `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` 로 spawn 한다 —
업데이트 체크/텔레메트리/에러 리포팅/릴리스노트 페치가 빠지고, lean 1회
호출 기준 3.0–3.1초 → 2.0초 실측. 사용자의 대화형 `claude` 는 영향받지
않는다(이 var 는 자식 env 에만 실린다). 끄려면 부모 환경에 그 변수를 직접
설정하면 된다 — 부모의 명시 값이 항상 이긴다. 연속 호출이 많으면 [warm
세션](#상주warm-claude-세션)으로 부팅을 사실상 0 으로 상각한다.

**3. 프롬프트 캐싱 (서버측).** Anthropic 캐시는 요청 *프리픽스*를 바이트
단위로 정확히 맞춰야 한다 — 프리픽스를 안정시키는 것이 전부다:

- CLI 시스템 프롬프트에는 **동적 섹션** — cwd, OS 정보, git 브랜치/상태/
  최근 커밋, auto-memory 경로 — 이 임베드된다. 호출 사이의 커밋이나 파일
  변경이 그 바이트를 흔들면 그 뒤 전부 — **`system_prompt` 블록 포함** —
  캐시 미스다. `exclude_dynamic_system_prompt=True`(생성자 또는 호출
  시점)를 켜면 동적 섹션이 첫 user 메시지로 이동해 프리픽스가 정적화된다
  — git 변경을 사이에 넣은 실측: `cache_creation` 1693 → 519,
  `cache_read` 3289 → 4219. 옵트인인 이유: 플래그 없는 구버전 CLI 는
  unknown-option 으로 실패. 트레이드오프: 환경 컨텍스트가 user 메시지로
  가서 지시 가중치가 소폭 낮아질 수 있다.
- **캐시 키에 모델과 effort 가 포함된다.** 호출 사이에 어느 쪽이든 바꾸면
  전체 미스 — 배치 단위로 고정할 것.
- 구독 인증은 메인 대화에 **1시간 캐시 TTL**(사용 크레딧 소진 시 5분으로
  강하). 캐시 히트마다 타이머가 리셋된다.
- **같은 디렉토리의 병렬 세션은 캐시를 공유**한다 — 첫 호출 하나를 먼저
  완주시켜 캐시를 만든 뒤 나머지를 푸는 순서가 유리하다.
- CLI 업그레이드는 시스템 프롬프트 변경 = 전체 캐시 재구축.
- 전부 `TokenUsage.cached_tokens` / `cache_creation_tokens`(0.7.2)로
  검증한다 — 추측하지 말 것.

**4. 보통은 생성이 지배한다.** 위 표에서 lean 의 145초는 거의 전부 출력
토큰 생성(17k 출력 토큰)이다. 레버는 선호 순으로: 호출당 항목 수를 줄인다;
더 빠른 모델을 고른다(품질이 허용하면 `haiku`); `effort` 를 낮춘다 — **단
effort/thinking 은 출력 품질을 바꾸므로, 품질 민감 작업에서는 자기 작업
기준의 A/B 없이 낮추지 말 것**(실사례: sonnet 이 보안 기사를 거부해 opus
의 11% 속도 손해가 옳은 선택이었다). effort 는 캐시 키의 일부라는 것도
기억할 것.

그 A/B 를 위한 근거 앵커(2026-08 조사): thinking 하드 오프
(`MAX_THINKING_TOKENS=0`)는 독립 벤치마크들에서 재현적으로 **정확도
10–15%p** 를 깎는다 — 쓴다면 effort 제어가 없는 모델의 순수 분류/추출
전용으로만. 공식 effort 앵커: **Sonnet 5 의 `medium` ≈ Sonnet 4.6 의
`high`**, Opus 4.5 의 `medium` 은 Sonnet 4.5 최고 SWE-bench 점수와
동점이면서 출력 토큰 76% 절감 — 즉 `medium` 이 가장 근거가 탄탄한
스텝다운이지만, Anthropic 자체 가이드도 **자기 eval 로 품질 유지를 확인한
후에만** 내리라고 조건을 건다. `low` 는 문서상 "일부 능력 저하"가 명시돼
있고 비코딩 챗 용도로만 권고된다. effort 는 하드 캡이 아니라 행동
신호라서, 낮은 수준에서도 정말 어려운 문제에는 모델이 여전히 thinking 을
한다.

**5. 동시성.** 레이트리밋은 세션이 아니라 계정 풀 단위다. 커뮤니티 보고
(개별 사례, 체계적 실측 아님): 동시 spawn ~3–4개를 넘는 버스트는 최상위
유료 티어에서도 429(`Server is temporarily limiting requests`)를 맞는다.
동시 자식 3–4개 + 시작 지터를 주는 큐가 합리적 기본값이고, 위의 같은
디렉토리 캐시 워밍 순서와 조합한다.

**6. 알려진 업스트림 이슈.**

- **claude-code#83859**: v2.1.220/221 의 headless `-p` 가 세션 초반
  ~405초 스톨할 수 있다(업스트림 미해결). 이 버전을 써야 한다면 서브프로세스
  타임아웃을 420초 이상으로 잡아 스톨이 행으로 오인되지 않게 하고, 가능하면
  CLI 를 올려라.
- **claude-code#5653**: 비대해진 `~/.claude.json` 이 매 시작을 늦춘다 —
  반복 `-p` 호출이 프로젝트 히스토리를 거기 쌓으므로 바쁜 호스트에서는
  주기적으로 정리할 것.

### lean 모드 & debug (claude)

툴이 필요 없는 단일 completion — 큰 컨텍스트에 대한 요약/생성/초안 — 에서는
`lean=True` 가 에이전트 하네스를 걷어낸다: `--safe-mode`(CLAUDE.md/skills/
plugins/hooks/MCP/custom agents 없음) + `--tools ""`(빌트인 툴 없음). 그러면
completion 이 MCP 기동 비용을 내지 않고 자율 툴 루프로 빠지지도 않는다. 남는
지배 비용은 출력 토큰 생성이므로, 지연이 중요하면 더 빠른 모델도 함께 고른다.
`lean` 은 가장 좁은 환경 티어다(`env="lean"`; 위 *환경 티어* 참고).

```python
# 약 5만 자 텍스트 → 회의록, 툴 불필요:
client.chat(report_text, provider="claude",
            model="claude-haiku-4-5",            # 출력 속도가 본질적 레버
            provider_options={"lean": True})     # 하네스 제거 + 툴 루프 차단
```

호출이 이유 없이 느리면 `debug=True`(필요 시 `debug_log_path` 와 함께)가 Claude
의 `--debug` 를 붙이고, 민감한 payload가 가려진 argv 를 로깅하며, 스트리밍에서는
청크별 타임라인을 기록해 툴 루프나 init 지연을 보이게 한다. `debug_log_path` 를
주면 JSON Lines trace(argv·청크 타임라인·stderr 길이·총 소요)가 append 되어, 느린
호출을 재현한 뒤 들여다볼 수 있다.

```python
async for chunk in client.chat_stream(prompt, provider="claude",
                                       provider_options={
                                           "debug": True,
                                           "debug_log_path": "/tmp/agentcli.jsonl"}):
    ...
```

기본적으로 Claude 의 `stream-json` 은 메시지 블록 단위로 방출하므로, 단일 긴
completion 은 거의 끝에 `text` 청크 하나로 온다. `partial_messages=True`(스트리밍
전용)를 주면 `--include-partial-messages` 가 붙어 Claude 가 토큰 단위
`text_delta`/`thinking_delta` 를 내보내고, `chat_stream` 이 이를 증분 `text`/
`thinking` 청크로 흘린다(라이브 A/B: 12초 생성의 첫 토큰이 ~12초 → ~6초, 청크
1개 → 28개).

```python
async for chunk in client.chat_stream(prompt, provider="claude",
                                      provider_options={"partial_messages": True}):
    if chunk.type == "text":
        print(chunk.content, end="", flush=True)   # 토큰 단위
```

`env`/`lean`/`isolated`는 Claude 전용 실행 제어입니다. 미지원 보안 옵션은 거부하고
fallback도 정책을 유지해야 합니다. 비보안 진단 옵션의 미지원 키는 계속 무시할 수
있습니다. `debug`는 Codex/Copilot도 지원하며 `partial_messages`는 Claude 전용입니다.

### 계정 한도 사용량 (Claude / Codex)

`get_account_usage()`는 agentcli 밖의 활동까지 포함한 구독 계정의 한도 사용률과
초기화 시각을 조회한다. `get_token_stats()`(로컬 호출 누적 통계),
`health_check()`(CLI 준비 상태)와는 별개다. 공개 타입은 `AccountUsage`, `UsageWindow`다.

```python
quota = client.get_account_usage("claude")
print(quota.public_dict())
if quota.ok:
    for name, window in quota.windows.items():
        print(name, window.used_percentage, window.remaining_percentage,
              window.resets_at)  # 초기화: Unix 초, 또는 None

codex_quota = await client.get_account_usage_async("codex", timeout=15)
client.supports("codex", "account_usage")  # True; Copilot/Kiro: False

# 한도를 소비하는 실제 모델 요청을 허용할 때만:
probe = client.get_account_usage("claude", allow_probe=True)
```

- Claude 브라우저 OAuth는 `GET https://api.anthropic.com/api/oauth/usage`를
  사용하며 `user:profile` 권한이 필요하다. setup-token은 `allow_probe=True`일
  때만 Messages API 응답의 한도 헤더를 읽는다. Haiku에 `max_tokens=1`로
  요청하며, 이는 출력 상한이지 총 소비량이 1토큰이라는 뜻이 아니다.
  허용하지 않으면 `probe_required`를 반환한다. 추론 전용 권한이 확인되면
  요청을 보내지 않고, 권한이 불명확하면 GET을 시도한 뒤 HTTP 403에서
  `probe_required`를 반환할 수 있다.
- Claude는 기존 호출별/생성자/agentcli OAuth 토큰 우선순위를 따르고,
  이어서 `CLAUDE_CODE_OAUTH_TOKEN`, `CLAUDE_CONFIG_DIR` 또는 `~/.claude`의
  `.credentials.json`을 사용한다. `oauth_token=`은 토큰을 지정하고,
  `credentials_path=`는 토큰 기본값을 건너뛰어 특정 인증 파일을 선택한다.
  둘을 함께 전달하지 않는다. 브라우저 권한이 확인된 토큰의 오류에는 probe로
  우회하지 않는다.
- Codex는 `CODEX_HOME` 또는 `~/.codex`의 `auth.json`을 읽고
  `GET https://chatgpt.com/backend-api/wham/usage`를 호출한다. 계정 ID가 있으면
  `ChatGPT-Account-Id`도 전달한다. 다른 저장된 인증 파일은 `credentials_path=`로
  지정한다. 계정 정보가 필요할 수 있어 Codex에는 단독 `oauth_token=`을 허용하지 않는다.
- GET 조회는 모델 출력을 생성하지 않는다. 토큰 갱신, 인증 파일 수정, 계정 전환,
  대화 세션 생성, 사용량 로그 기록을 하지 않는다. 파일 기반 인증을 지원하며,
  키체인 전용 로그인은 명시 토큰(Claude) 또는 접근 가능한 인증 파일이 필요하다.
  API-key 과금 통계와 Copilot/Kiro 한도 조회는 지원하지 않는다.
- 결과에는 `windows`(응답에 있는 `five_hour` / `seven_day`), `source`,
  `observed_at`, `http_status`, `probe_performed`가 포함된다. `ok=True`는 조회
  성공을 뜻하므로 사용률 100%여도 참이다. 누락된 한도는 미확인이지 0%가 아니다.
  실패는 `auth_required`, `token_expired`, `rate_limited`, `network_error`,
  `timeout`, `invalid_response` 등의 상태로 반환하며 원문 응답이나 토큰을
  노출하지 않는다. GET 요청 제한이 계정 한도 소진을 뜻하지는 않는다.
  자동 폴링·재시도·캐시는 없다.

CLI 내부 엔드포인트이므로 변경될 수 있다. `timeout`은 유한한 양수이며 소켓
작업의 제한 시간이지 전체 처리 시간의 엄격한 상한은 아니다. 비동기 조회는
스레드에서 실행되며 취소해도 이미 진행 중인 HTTP 요청은 중단되지 않는다.

### 실행 중인 CLI 추적 (진단)

각 호출이 자기 프로세스 그룹으로 도므로(0.6.2+), 동봉된 `scripts/agentcli_ps.py`
가 진행 중인 `claude -p` / `codex exec` / `copilot -p` 를 PGID 단위(리더 + 자식
MCP 서버·node 헬퍼)로 묶어 보여주고 `[long]`/`[residual]`/`[defunct]` 그룹을
표시한다. 의존성 0 (stdlib + `ps`, POSIX):

```bash
python3 scripts/agentcli_ps.py                  # 실행 중인 agent 그룹
python3 scripts/agentcli_ps.py --older-than 300 # 의심스럽게 오래된 것만
python3 scripts/agentcli_ps.py --kill <PGID>    # 멈춘 그룹 SIGKILL
```

### 세션 유지 & 복구

세션은 호출 간(그리고 `SQLiteStore` 면 재시작 간에도) 재개된다. 저장된 세션이
죽었으면 다음 호출이 자동으로 새 세션을 연다 — claude 는 `No conversation found
with session ID`, codex 는 `no rollout found for thread id` 로 감지 — 그리고 새
id 를 저장한다(재개된 세션은 이전 히스토리가 없다. CLI 가 히스토리를 소유하고
agentcli 는 id 만 저장하므로).

호출 전에 확인하려면 `session_alive` 가 LLM 호출 없이 세션 파일을 검사한다:

```python
alive = client.session_alive("claude", owner="team", alias="triager", cwd=cwd)
# True = 재개 가능 · False = 죽음(다음 호출이 새로 엶) · None = 판단불가(예: copilot)
```

### Pinned context (큰 입력 1회, 다회 질의)

"큰 전사록을 1회 넣고 그 위에서 여러 질의" — 예: 여러 형태의 회의록 + 수정 요구 —
를 위해 `pin_context` 가 `ContextSession`(두 모드)을 반환한다:

```python
ctx = client.pin_context(transcript, provider="claude", owner="u", alias="mtg",
                         model="claude-haiku-4-5")

# refine(): 같은 세션 이어가기 — 전사록은 한 번만 전송, 이후엔 지시만(CLI 세션이
# 전사록을 기억).
ctx.refine("격식 회의록 작성")
ctx.refine("더 짧게 수정")               # 앞 답을 봄

# fork(): 독립 변형 — 변형마다 전사록을 새 세션에 재시드하여 서로 안 섞인다.
ctx.fork("액션아이템만 추출")
ctx.fork("캐주얼 요약", label="summary")
```

**출력도 큰 결과가 여러 개** 필요하면 `fork_many` 가 독립 변형들을 동시 상한과
함께 **병렬** 실행한다(wall-time ≈ 합이 아닌 가장 느린 1개):

```python
results = await ctx.fork_many(
    ["상세 회의록.", "전체 이슈 표.", "이해관계자 보고서."],
    concurrency=3, labels=["minutes", "issues", "report"])
```

큰 출력은 항목별로 `fork_stream` 으로 파일에 흘리거나, lean 을 끄고 에이전트가
직접 파일을 쓰게 한다(`Write` 툴, `cwd` 에).

**잠시 있다가 다시 요청**(또는 프로세스 재시작): 같은 `alias` + 전사록으로 다시
`pin_context`. `refine` 이 `session_alive` 를 확인 — 살아있으면 resume(재전송
없음), 죽었으면(만료/삭제) **전사록을 새 세션에 자동 재시드**. 각 모드는
`*_async`/`*_stream` 변형이 있다. (agentcli 는 세션 id 만 저장하므로 호스트가
전사록을 들고 핸들을 재구성한다.)

## Provider 기능 비교

기능은 provider 마다 다르고, provider 가 OS 별로 다른 값을 선언할 수도 있다.
추측하지 말고 호출 전에 질의하라 — 이 제어기가 "이 기능이 이 provider 에서
여기서 되나?"의 단일 진실 소스다:

```python
client.capabilities("claude")          # ProviderCapabilities (OS 반영)
client.supports("codex", "lean")       # False — lean 은 claude 전용
client.capability_matrix()             # {provider: {...}} 비교표
# 이 provider 가 조용히 버릴 옵션이 뭔지:
client.unsupported_options("codex", {"lean": True, "sandbox_mode": "..."})
# -> ["lean"]   (sandbox_mode 는 지원, lean 은 미지원)
```

| Capability | claude | codex | copilot | kiro |
|---|---|---|---|---|
| `sessions` (resume) | ✅ | ✅ | ✅ | ✅ |
| `streaming` | ✅ | ✅ | ✅ | ✅ |
| `token_streaming` | ✅ (`partial_messages`) | ❌ (블록) | ✅ (네이티브 delta) | ❌ |
| `session_recovery` (자동 재개) | ✅ | ✅ | ✅ | ❌ |
| `session_liveness` (`session_alive`) | ✅ | ✅ | ❌ | ❌ |
| `debug` (청크 타임라인 trace) | ✅ | ✅ | ✅ | ❌ |
| `effort` (입력 다이얼) | `low`–`max` | `minimal`–`high` (`xhigh`/`max`→`high`) | `minimal`–`max` | — |
| `thinking` (출력 가시성) | — | `off`/`concise`/`detailed` | boolean (`concise`=`detailed`) | — |
| claude 전용 옵션 | `env`(티어), `lean`, `isolated`, `partial_messages` | — | — | — |

`debug` 는 claude/codex/copilot 의 **양쪽 경로**를 계측한다: 스트리밍은 청크
타임라인을, `invoke`/`invoke_async` 는 argv·rc·latency·stderr 길이 trace 를 남긴다.
`debug_log_path` 는 JSON-Lines 레코드를 append 한다(각 레코드에 `schema` 버전 +
`call_id` stamp). kiro(ACP)는 debug 계측이 없다.

보안 수정 브랜치의 trace schema 2는 프롬프트·시스템 지시문·MCP/config 본문과
stderr 원문을 길이 표시로 바꾼다. 자동 provider 실패 로그에는 오류 본문 대신
오류 분류와 종료 코드를 남긴다. 실제 CLI 인자, 응답 반환값, 오류 분류 동작은
유지된다. `LLMResponse.error`, `raw_stderr`, 오류 청크는 비공개 진단 데이터이므로
자동으로 공개하거나 로깅하지 않는다. trace에는 세션 ID·경로·도구/이벤트 이름이
남으므로 접근을 제한한다. 기존 schema 1 로그를 자동으로 고치지는 않는다.
진행 상태는 [보안 수정 기록](docs/security-hardening.ko.md)을 참고한다.

| Provider | `supports_sessions` | `supports_streaming` | Session ID 출처 |
|---|---|---|---|
| `ClaudeProvider` | ✅ | ✅ | 첫 호출에서 `--session-id` 발급; 이후 `--resume <sid>` 전달 |
| `CodexProvider` | ✅ | ✅ | `thread.started.thread_id` 파싱 |
| `CopilotProvider` | ✅ | ✅ | `result.sessionId` 파싱 |
| `KiroProvider` | ✅ (ACP `session/load`) | ✅ | `session/new` 결과의 `sessionId`; 전송 계층 = ACP JSON-RPC over stdio (`kiro-cli acp`) |

`KiroProvider`는 `kiro-cli acp`(줄 단위 JSON-RPC 2.0)를 호출당 1회 one-shot turn으로 구동합니다: `initialize` → 첫 턴 `session/new` / 재개 `session/load(저장된 sessionId)` → `session/prompt` → `session/update` 스트림. 토큰 usage는 `usage_update` 알림에서, 권한은 `session/request_permission` 자동응답(`trust_all`/`trust_tools`)으로 처리합니다. 인증은 `KIRO_API_KEY`(또는 `kiro-cli login`).

`ClaudeProvider`는 모든 플랫폼에서 `claude -p`로 네이티브 세션 resume을 지원합니다: 첫 호출에서 `--session-id`를 발급하고, 이후 같은 conversation에서는 `--resume <sid>`로 재개합니다(Claude Code 2.1.x에서 검증). 과거 Windows hang(issue #4)은 인터랙티브 **stdin** 대기가 원인이었는데, 지금은 어느 spawn 경로도 CLI가 읽을 수 있는 stdin을 열어두지 않습니다 — 서브프로세스 헬퍼가 `stdin=DEVNULL`을 설정하거나, 8,000 UTF-8 바이트 초과 프롬프트는 write 후 즉시 닫는 `stdin=PIPE`(issue #30)입니다. 따라서 그 대기가 발생할 수 없어 Windows 가드를 제거했고(issue #27), Windows 11 / Claude Code 2.1.220에서 end-to-end 검증했습니다(일반·8KB 초과 stdin·MCP-on resume 모두 세션 연속성 유지, hang 없음).

### 상주(warm) claude 세션

`claude -p` 는 호출마다 하네스 전체를 부팅한다. 지연에 민감한 호출자를 위해
`agentcli.providers.warm` 은 프로세스를 한 번만 열고 stdin 으로 프롬프트를 계속
먹인다 — 실측 TTFT 가 호출당 6.3~11.1s 에서 0.8~1.7s 로 떨어진다.

```python
from agentcli.providers.warm import open_warm

s = await open_warm(append_system_prompt=COMPANY_RULES)
async for chunk in s.stream("연차 이월은 어느 규정인가?"):
    if chunk.type == "text":
        print(chunk.content, end="")

await s.send("/clear")     # 이전 턴들을 버린다 — session_id 가 바뀐다
print(s.session_id)        # 서비스에 넘겨 나중에 이어받는다
await s.close()
```

범위는 의도적으로 좁다: **상주 모드를 열고 그 `session_id` 를 넘겨주는 것**까지다.
풀링·동시성·liveness 감시·재기동 후 잔여 프로세스 정리는 소비하는 서비스의 일이다 —
agentcli 는 저장소를 스스로 고르지 않고 자기 소유가 아닌 프로세스를 건드리지 않는다.
상주 세션 하나는 직렬이므로 병렬이 필요하면 여러 개를 연다. 자세한 내용은
[docs/releases/v0.7.1.ko.md](docs/releases/v0.7.1.ko.md).


### 구조화 출력 (`output_schema`)

기계가 소비할 JSON 을 받아야 하는 호출 — 배치 분석기, 분류기, 추출기 — 은
모양을 선언하고 클라이언트가 보장하게 한다:

```python
resp = client.chat(payload, provider="claude",
                   output_schema={"type": "object", "required": ["results"],
                                  "properties": {"results": {"type": "array"}}},
                   schema_retries=1)          # 교정 재시도 횟수 (기본 1)
resp.parsed          # 검증을 통과한 파이썬 객체
```

계약: `resp.parsed` 가 스키마에 맞거나, **아니면** `error_type="schema"` 로
실패한다(위반 내용은 `resp.error`, 모델의 마지막 원문은 `resp.raw_content`
에 보존). 위반 시 위반 목록을 되먹인 교정 재시도를 한다("`$.results[0].id`:
필수 필드 누락 — 고쳐서 JSON 만 다시") — 맹목 재시도보다 수렴이 훨씬 좋고,
재시도는 캐시된 system 프리픽스를 타므로 한계 비용이 사실상 출력 토큰뿐이다.
모든 시도의 토큰은 `resp.tokens` 에 합산된다.

의도적으로 zero-dep 이다: 내장 검증기는 JSON Schema 부분집합 `type` /
`required` / `properties` / `items` / `enum` 을 지원하며, 부분집합 밖 키는
호출 시점에 시끄럽게 거부한다(조용한 미검증 방지). 더 넓은 검증은
`validator=` (임의 callable — `False` 반환 또는 raise 로 거부)가 탈출구다.
스키마는 표준 system 프롬프트 블록으로 모델에게도 선언된다. client 계층
구현이라 세 provider 가 같은 보장을 받는다. 스트리밍은 `output_schema` 를
명시적으로 거부한다 — 검증은 완결 응답을 전제한다.

### Reasoning 제어

호출마다, 또는 provider 기본값으로 지정할 수 있는 두 개의 독립된 정규화 제어:

- `effort` — 모델이 얼마나 세게 추론하는지: `minimal · low · medium · high · xhigh · max`.
- `thinking` — 추론 결과의 노출 정도: `off · concise · detailed`.

```python
resp = await client.chat_async("…", provider="codex",
                               effort="high", thinking="concise")
print(resp.reasoning.effort.applied)   # 실제 적용된 native 레벨
```

지원하지 않는 레벨은 가장 가까운 값으로 clamp 되고 그 사실이 보고된다
(`resp.reasoning`, 그리고 스트리밍 `event` 청크). Provider 별 특이사항: codex 는
effort 를 `high` 까지만 지원(xhigh/max 는 clamp); copilot 의 thinking 은
불리언(`concise`/`detailed` 모두 summaries 를 켠다); claude 는 thinking 토글이
없다(미지원으로 보고). 스트리밍 reasoning `event` 는 요청이 실행되었는지가 아니라
*어떻게 해석되었는지*를 보고하므로 provider 바이너리를 찾지 못한 경우에도 그대로
방출되며, 반대로 비스트리밍 `invoke`/`invoke_async` 는 CLI 가 아예 실행되지
않았다면 `LLMResponse.reasoning` 을 설정하지 않는다.

### Claude OAuth 토큰 (headless/컨테이너)

`~/.claude` 가 read-only 로 마운트된 컨테이너 환경에서는 Claude 의 네이티브
토큰 갱신이 차단되어 매일 401 인증 실패가 발생한다.
`ClaudeProvider` 는 agentcli 가 관리하는 별도의 OAuth 토큰을 주입할 수 있다:

**토큰 해석 우선순위** (첫 발견 승리):
1. 호출 시 `oauth_token` kwarg
2. 생성자 `oauth_token` 인자
3. `AGENTCLI_CLAUDE_OAUTH_TOKEN` 환경 변수
4. `~/.agentcli/claude_oauth_token` 파일 (자동 읽기 + strip)

어느 소스도 토큰을 제공하지 않으면 라이브러리는 기존 CLI 인증을 사용한다
— 완전히 하위호환이다.

**사용법:**

```python
# 생성자 기본값 (모든 호출):
provider = ClaudeProvider(oauth_token="ag-xxx...")

# 호출 시 오버라이드:
resp = await client.chat_async(
    "...", provider="claude",
    provider_options={"oauth_token": "ag-xxx..."})

# 파일 경로 (~/.agentcli/claude_oauth_token):
# - 권장 권한: `chmod 600`
# - 그룹/전체 읽기 권한이 있으면 경로만 경고 (토큰 값은 로그에 안 남김)
# - 읽기 불가/없는 파일 → 다음 소스로 자동 폴백
```

토큰은 절대 로깅되지 않으며 subprocess 환경 변수 `CLAUDE_CODE_OAUTH_TOKEN` 에만
나타난다 — argv 나 debug trace 에는 절대 안 나타난다.

## 테스트

```bash
pip install -e ".[dev]"
pytest
```

테스트 스위트는 session routing, async/streaming parity, alias resolution, health check, drift detection, usage aggregation, profile materialization, SQLite session persistence, 같은 conversation 동시 호출 직렬화, lean/debug 커맨드 빌딩, partial-message 토큰 스트리밍, 프로세스 그룹 teardown, Codex/Copilot JSONL parsing을 다룹니다.

## 릴리즈

- 현재 릴리즈: `0.7.7` — Claude `untrusted_input`: 외부 글의 `@경로` 파일 첨부 차단
- 이전 릴리즈: `0.7.6` — 보안 보강, 서비스 인증 분리, 세션·스트림 수명 및 CLI 실패 응답 수정 (#81/#82)
- 릴리즈 노트: [docs/releases/v0.7.7.ko.md](docs/releases/v0.7.7.ko.md) / [v0.7.6](docs/releases/v0.7.6.ko.md)
- 보안 수정: [docs/security-hardening.ko.md](docs/security-hardening.ko.md) / [docs/security-hardening.md](docs/security-hardening.md)
- 운영 지침: [docs/operations.ko.md](docs/operations.ko.md) / [docs/operations.md](docs/operations.md)
- 릴리즈 절차: [docs/release.ko.md](docs/release.ko.md)
- Android(Termux)에서 가동: [docs/termux-setup.ko.md](docs/termux-setup.ko.md) / [docs/termux-setup.md](docs/termux-setup.md)

## 라이선스

MIT. [LICENSE](LICENSE)를 보세요.
