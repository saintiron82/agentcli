# agentcli

[English](README.md) | [한국어](README.ko.md)

**Session-aware Python client for embedding Claude Code, Codex, and GitHub Copilot CLI as application backends.**

`agentcli` is not another agent CLI. It is a small, dependency-free library for
Python apps that already want to call the user's installed agentic CLIs and need
one stable client API for sessions, streaming, usage logs, instruction drift,
and provider fallback.

---

## What this is

Use `agentcli` when your product or automation needs to treat Claude Code,
Codex, or GitHub Copilot CLI as a long-lived AI backend:

```python
resp = await client.chat_async(
    "Review this repository and summarize the main risks.",
    provider="codex",
    owner="my-app",
    alias="repo-reviewer",
    cwd="/path/to/project",
)
```

The host app gets a normal Python API. The provider CLI keeps owning its native
session, tools, auth, and local configuration.

## What this is not

- Not a replacement for Claude Code, Codex, or GitHub Copilot CLI.
- Not a hosted LLM API client and not a credential broker.
- Not a full agent framework with its own tool loop.
- Not a session-sync product that copies native CLI histories between tools.

Each user must install and authenticate the provider CLIs in their own
environment. `agentcli` does not ship credentials, sessions, or provider
binaries.

## Why

Three CLIs in the "agentic CLI" category have converged on similar primitives but speak different event formats, session schemes, and permission flags:

| | Claude Code | Codex CLI | GitHub Copilot CLI |
|---|---|---|---|
| Session | `--session-id`, `--resume <sid>` | `codex exec resume <sid>` | `--resume=<sid>`, `--name=<alias>` |
| Streaming | `--output-format stream-json` | `--json` JSONL | `--output-format json` JSONL |
| Sandbox/permission | `--permission-mode`, `--allowedTools` | `-s <mode>`, `-c approval_policy=...` | `--allow-tool`, `--deny-tool`, `--add-dir` |
| Session storage | `~/.claude/projects/<cwd>/<sid>.jsonl` | `~/.codex/sessions/…/<sid>.jsonl` | managed by Copilot CLI |

`agentcli` normalizes all three into one contract so apps can switch, parallelize, or combine them without rewriting per-CLI glue.

The important boundary is higher than `subprocess.run(...)`: `agentcli` gives
apps a client layer for `owner + alias + cwd` identity, native session handles,
usage accounting, instruction freshness, safe health output, streaming errors,
and opt-in provider fallback.

## Project status

`agentcli` is beta-quality. The API is tested and usable, but provider CLIs move
quickly, so early adopters should pin versions and expect minor breaking changes
before 1.0.

For a fuller product boundary, see [docs/positioning.md](docs/positioning.md).

### Security hardening in v0.7.6

Version 0.7.6 includes the hardening developed on `fix/security-hardening`.
See [the change report](docs/security-hardening.md)
and [the operating runbook](docs/operations.md).

- Conversations require the same `owner` and canonical workspace. Cross-owner
  `inject_context` needs an explicit host `context_authorizer`; `owner` is not authentication.
- Profile tool/MCP policies are forwarded. Unsupported security options and
  incompatible restricted fallbacks fail closed. Changing Codex resume policy
  requires `new_session=True`.
  Claude's default `env="explicit"` is restricted too: `fallback=True` does not
  authorize switching to another native provider without equivalent policy.
- Windows batch shims launch their interpreter directly; unknown wrappers are
  rejected. User skills are preserved during materialization.
- Kiro exposes explicit filesystem flags and a 1 MiB default file cap.
- Same-session calls coordinate across clients/modes and local SQLite processes;
  multi-server writers require host coordination and native history availability.
- Explicit `wall_timeout` is shared across retries; default `timeout` remains
  per attempt. Tool side effects are not rolled back. Cleanup and lease waiting
  can exceed the execution budget. Debug traces use schema 2 with payload omission.

### Independent service authentication

Bind each service's client with `LLMClient(..., auth_profile=AuthProfile(...))`.
Profiles separate credentials and native CLI directories without switching the
shared machine login or modifying global environment variables. Rotation and
disabling affect only that client's future calls; active calls retain their
snapshot. Claude OAuth/API keys, Codex API keys/profile-local auth.json, and
explicit Copilot GitHub tokens are supported. Kiro is not supported in profile mode.

See [service authentication](docs/service-auth.md) for setup, concurrency examples,
credential rotation and security boundaries. Clients without a profile retain
legacy shared authentication; existing services are not automatically migrated.

## Design principle

**The CLI session is the single source of truth for history.** The library stores only `session_id` per provider — it does not re-inject prior turns into prompts. This is what keeps the library lightweight and tokens predictable.

- Each call either starts a new session (library captures the sid) or resumes (library supplies the sid via CLI flag), on every platform — see [Provider capabilities](#provider-capabilities).
- `Conversation.metadata["session_id:<provider>"]` is persisted; content is not.
- `system_prompt` / `AgentProfile.instructions` are injected only when a session has not seen that instruction hash yet, or when the instruction changes; prior user/assistant turns are not.
- Sessionless providers (e.g., plain HTTP models if added later) still work — the library serializes prior messages for them.

This principle is one of four project invariants. See [Design invariants](docs/positioning.md#design-invariants) for the full set (zero runtime deps, session as source of truth, three-provider parity, paired docs).

### Choosing how history is used

Every call picks one of three history modes explicitly:

| Mode | How |
|---|---|
| CLI-native session (default) | Same `owner` + `alias` resumes the provider's own session — the CLI remembers prior turns. |
| Host-injected context | `inject_context=[{"conversation_id": ..., "limit": 10, "agent": ""}]` serializes host-curated messages into the prompt as a labeled context block. Works with session providers too. |
| No history | `new_session=True` runs this call in a fresh CLI session (the alias then tracks the new session). Or simply use a new alias. |

Because the provider CLI owns its execution environment, project-level
`CLAUDE.md`/`AGENTS.md`, Agent Skills (`.claude/skills/`), and custom
subagents (`.claude/agents/`) in `cwd` are picked up natively by the CLI —
verified end-to-end against Claude Code 2.1.x.

## Storage model

Storage in `agentcli` is for **session routing and usage audit**, not chat
transcripts.

- `MemoryStore` is the default lightweight choice.
- `SQLiteStore` persists aliases, provider session IDs, instruction hashes, and
  usage rows across process restarts.
- For Claude/Codex/Copilot, the SQLite `messages` table stays empty because
  those CLIs own their own history.
- The message APIs exist for future or custom non-session providers that need
  library-managed context.

## Install

```bash
# After the first PyPI release:
pip install agentcli-py

# Until then, install directly from the public GitHub repository:
pip install "agentcli-py @ git+https://github.com/saintiron82/agentcli.git@v0.7.7"

# For local development:
pip install -e /path/to/agentcli
```

Requires Python 3.11+. Zero runtime dependencies.

External CLI binaries are looked up on `PATH` at call time:
- `claude` (Claude Code)
- `codex`
- `copilot` (or `gh copilot`)

## Quick start

The normal path is deliberately small:

1. Choose the provider and model explicitly.
2. Check the CLI before a long job.
3. Use `owner` + `alias` + `cwd` when you want a resumable CLI session.
4. Use `reset_on_instruction_change=True` when `AGENTS.md` / `GUIDE.md` can change.

```python
import asyncio
from agentcli import LLMClient, MemoryStore

async def main():
    client = LLMClient(store=MemoryStore())

    health = client.health_check("claude")
    if not health.ok:
        raise RuntimeError(health.suggested_action or health.message)

    resp = await client.chat_async(
        "Summarize this repository in three bullets.",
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

A call to a named provider tries that provider only. Cross-provider retry is opt-in:

```python
resp = await client.chat_async(
    "Try Claude first, then the configured fallback chain if it fails.",
    provider="claude",
    fallback=True,
)
```

Leave `fallback=False` when you need strict usage control or clear failure attribution.
`owner` + `alias` identifies one logical session; passing the same alias with a
different `conversation_id` is rejected instead of silently switching sessions.

### Streaming

```python
async for chunk in client.chat_stream(
    "Draft a blog post about embeddings.",
    provider="claude", owner="writer", alias="blog",
    fallback=True,       # only before the first output chunk
    idle_timeout=300,   # max silence between stream chunks
    wall_timeout=900,   # max total wall-clock runtime
):
    if chunk.type == "text":
        print(chunk.content, end="", flush=True)
    elif chunk.type == "tool_use":
        print(f"\n[tool: {chunk.data.get('name')}]", flush=True)
    elif chunk.type == "done":
        print(f"\n[total tokens: {chunk.usage.total_tokens}]")
```

Normalized chunk types: `text` · `thinking` · `tool_use` · `tool_result` · `event` · `error` · `done`.
If `fallback=True`, streaming fallback is attempted only before the first output
chunk. Once any text/tool/event chunk has been yielded, later failure is returned
as a structured `error` chunk and the provider is not switched.

### Agent profile + materialization

Keep agent instructions in one place and materialize them per project:

```
~/agents-registry/
├── bull-analyst/
│   ├── AGENTS.md           # the canonical instructions (read by Codex + Copilot)
│   ├── profile.json        # {model, provider, allowed_tools, ...}
│   └── skills/             # optional Agent Skills bundle
├── bear-analyst/
└── trader/
```

```python
from agentcli import AgentRegistry

registry = AgentRegistry.from_dir("~/agents-registry")

bull = registry.get("bull-analyst")
# Write AGENTS.md + CLAUDE.md into project dir (protects user-authored files)
bull.materialize("/path/to/project")

# Or do both in one shot:
resp = await bull.chat_async(
    "Analyze MSFT", owner="team",
    cwd="/path/to/project", materialize=True,
)
```

Materialize writes `AGENTS.md` (Codex/Copilot convention) and `CLAUDE.md` (Claude Code convention) with a managed marker. User-authored files without the marker are **not** overwritten — content is written to `AGENTS.override.md` instead (Codex's override convention).

## Operational details

### Health checks

Run diagnostics before starting a production job:

```python
health = client.health_check("claude")
print(health.status, health.message, health.suggested_action)
print(health.public_dict())  # UI/log-safe; raw stdout/stderr excluded

# Optional: performs a minimal model call to catch quota/usage-limit failures.
deep = client.health_check("codex", probe=True, timeout=20)
```

Health checks distinguish binary missing, auth required, usage limit, timeout,
and ok states where the underlying CLI exposes enough signal. They do not
perform login flows automatically; they return the command the operator should
run, such as `claude auth login`, `codex login`, or `copilot login`.

### Instruction refresh

Successful calls hash `AGENTS.md` / `CLAUDE.md` / `GUIDE.md` /
`AGENTS.override.md` in `cwd` (mtime-cached) and record to
`Conversation.metadata`. A warning log fires when instructions change between
calls on the same conversation.

```python
drifts = client.list_drifts(owner="team")
for row in drifts:
    print(row["alias"], row["cwd_hashes"])

status = client.get_alias_status("team", "collector", "/path/to/project")
print(status["status"], status["session_providers"])
```

Set `reset_on_instruction_change=True` to start a fresh provider session when
those hashes or the inline `system_prompt` hash no longer match the previous
successful call.

### Token tracking

```python
# Raw totals
stats = client.get_token_stats(owner="team")
# {total_tokens, total_prompt, total_completion, total_cached,
#  total_payload_prompt, prompt_tokens_unreliable_calls,
#  total_latency_ms, total_calls, by_provider}

# Group by alias / model / provider / agent / day
by_alias = client.get_token_stats(owner="team", group_by="alias")
for alias, b in by_alias["groups"].items():
    print(alias, b["total_tokens"], "cached:", b["total_cached"])

# Filter
sonnet_only = client.get_token_stats(owner="team",
                                     provider="claude", model="sonnet")
```

`total_prompt` remains the provider CLI reported prompt/input token count.
For session CLIs this value is not a portable "payload size": Codex can include
its internal agent context, Claude Code can report only a partial input count,
and Copilot does not expose input tokens. Use `total_payload_prompt` for the
small prompt string estimate that agentcli passed to the CLI, and check
`prompt_tokens_unreliable_calls` before using provider-reported prompt totals
for cost or comparison.

### Account quota usage (Claude / Codex)

`get_account_usage()` reads subscription limit utilization and reset times,
including activity outside agentcli. It is separate from `get_token_stats()`
(local call totals) and `health_check()` (CLI readiness).

```python
quota = client.get_account_usage("claude")
print(quota.public_dict())
if quota.ok:
    for name, window in quota.windows.items():
        print(name, window.used_percentage, window.remaining_percentage,
              window.resets_at)  # reset: Unix seconds, or None

codex_quota = await client.get_account_usage_async("codex", timeout=15)
client.supports("codex", "account_usage")  # True; Copilot/Kiro: False

# Only when a real model request consuming quota is acceptable:
probe = client.get_account_usage("claude", allow_probe=True)
```

- Claude browser OAuth uses `GET https://api.anthropic.com/api/oauth/usage`.
  It requires `user:profile`. A setup-token uses Messages API rate-limit headers
  instead, only with `allow_probe=True`: Haiku with `max_tokens=1` (an output
  cap, not a promise of one total token). Without permission, the result is
  `probe_required`; known inference-only scopes send no request. Unknown-scope
  tokens first try the GET and may return `probe_required` on HTTP 403.
- Claude honors existing per-call/constructor/agentcli OAuth token precedence,
  then `CLAUDE_CODE_OAUTH_TOKEN`, then `.credentials.json` under
  `CLAUDE_CONFIG_DIR` or `~/.claude`. `oauth_token=` overrides the token;
  `credentials_path=` explicitly selects a credentials file and bypasses token
  defaults. Do not pass both. Known browser-scope failures do not trigger probes.
- Codex reads `auth.json` under `CODEX_HOME` or `~/.codex` and uses
  `GET https://chatgpt.com/backend-api/wham/usage`, passing `ChatGPT-Account-Id`
  when available. Use `credentials_path=` for another saved auth file. Bare
  `oauth_token=` is rejected for Codex because account context can be required.
- GET lookups do not generate model output. Neither provider refreshes tokens,
  writes credentials, switches accounts, nor creates chat sessions/usage-log
  rows. File-based credentials are supported; keychain-only logins need an
  explicit token (Claude) or an accessible credentials file. API-key billing,
  Copilot, and Kiro quota lookup are not supported.
- `AccountUsage` contains `windows` (`five_hour` / `seven_day`, when supplied),
  `source`, `observed_at`, `http_status`, and `probe_performed`. `ok=True` means
  the lookup succeeded, even if usage is 100%. Missing windows are unknown,
  not 0%. Failures return structured statuses (`auth_required`, `token_expired`,
  `rate_limited`, `network_error`, `timeout`, `invalid_response`, etc.) without
  raw server bodies/tokens. A rate-limited GET does not prove the account is
  out of quota. There is no automatic polling, retry, or caching.

These are CLI-internal endpoints and may change. Network timeout must be a finite
positive number; it bounds socket operations, not a strict end-to-end deadline.
Async lookup runs in a thread; cancellation cannot abort an in-flight request.

### Model selection

`list_models()` exposes the models this library knows how to pass to each CLI.
Use `strict_model=True` to reject unsupported model selectors before a subprocess
is started.

```python
client.list_models("codex")
# includes: gpt-5.3-codex, gpt-5.2-codex, gpt-5.5, gpt-5.4-mini, ...

model = client.select_model("codex", "gpt-5.3-codex")
resp = await client.chat_async(
    "Review this repository",
    provider="codex",
    model=model,
    strict_model=True,
    owner="review-bot",
    alias="repo-review",
)
```

This is explicit selection, not autonomous model routing. If `model=""`, the
underlying CLI default is used.

Copilot models are based on the local `copilot help config` catalog for the
installed CLI. Codex models are based on the current OpenAI model catalog.

## API surface

```python
from agentcli import (
    __version__,

    # Client
    LLMClient,

    # Data
    Message, Conversation, LLMResponse, ProviderHealth, TokenUsage,
    AccountUsage, UsageWindow,
    StreamChunk, make_error_chunk, standardize_error_chunk,

    # Providers
    LLMProvider, ProviderRegistry, create_default_registry,

    # Storage
    ConversationStore, MemoryStore, SQLiteStore, SQLiteSessionStore,

    # Profiles
    AgentProfile, AgentRegistry, set_default_client,
)
```

| Method | Returns |
|---|---|
| `client.chat(prompt, *, provider, alias, cwd, fallback=False, …)` | `LLMResponse` |
| `client.chat_async(prompt, *, provider, fallback=False, …)` | `awaitable[LLMResponse]` |
| `client.chat_stream(prompt, *, fallback=False, …)` | `AsyncIterator[StreamChunk]` |
| `client.list_models(provider=)` | `list[dict]` |
| `client.select_model(provider, model)` | `str` |
| `client.health_check(provider, probe=False)` | `ProviderHealth` |
| `client.get_token_stats(owner, …, group_by=)` | `dict` |
| `client.get_account_usage(provider, allow_probe=False, …)` | `AccountUsage` |
| `client.get_account_usage_async(provider, …)` | `awaitable[AccountUsage]` |
| `client.list_drifts(owner=, alias=)` | `list[dict]` |
| `client.get_alias_status(owner, alias, cwd)` | `dict` |
| `client.clear_session_metadata(owner=, alias=, provider=)` | `list[dict]` |
| `profile.chat_async(prompt, client=None, cwd=, materialize=)` | `awaitable[LLMResponse]` |
| `profile.materialize(cwd)` | `dict` (write manifest) |

`SQLiteSessionStore` is an alias for `SQLiteStore` that documents the intended
use: durable session handles and usage logs, not conversation history.

## Provider capabilities

Capabilities differ per provider, and a provider may declare different values
per OS. Query them before calling instead of guessing — the controller is the
source of truth for "does this feature work on this provider here?":

```python
client.capabilities("claude")          # ProviderCapabilities (OS-aware)
client.supports("codex", "lean")       # False — lean is claude-only
client.capability_matrix()             # {provider: {...}} comparison table
# Which passed options this provider will silently drop:
client.unsupported_options("codex", {"lean": True, "sandbox_mode": "..."})
# -> ["lean"]   (sandbox_mode is supported, lean is not)
```

| Capability | claude | codex | copilot | kiro |
|---|---|---|---|---|
| `sessions` (resume) | ✅ | ✅ | ✅ | ✅ |
| `streaming` | ✅ | ✅ | ✅ | ✅ |
| `token_streaming` | ✅ (`partial_messages`) | ❌ (block) | ✅ (native delta) | ❌ |
| `session_recovery` (auto-reopen) | ✅ | ✅ | ✅ | ❌ |
| `session_liveness` (`session_alive`) | ✅ | ✅ | ❌ | ❌ |
| `debug` (chunk-timeline trace) | ✅ | ✅ | ✅ | ❌ |
| `effort` (reasoning intensity) | `low`–`max` | `minimal`–`high` (`xhigh`/`max`→`high`) | `minimal`–`max` | — |
| `thinking` (visibility) | — | `off`/`concise`/`detailed` | boolean (`concise`=`detailed`) | — |
| claude-only options | `env` (tier), `lean`, `isolated`, `partial_messages` | — | — | — |

`debug` instruments both paths on claude/codex/copilot: streaming records a
per-chunk timeline, and `invoke`/`invoke_async` record an argv/rc/latency/stderr-length
trace. `debug_log_path` appends JSON-Lines records (each stamped with a `schema`
version and `call_id`). kiro (ACP) has no debug instrumentation.

On the security-hardening branch, trace schema 2 omits prompt, system-prompt,
MCP/config payloads and raw stderr, using length markers instead. Automatic
provider-failure logs record error categories and exit codes, not error bodies.
CLI arguments, returned responses and error classification are unchanged.
`LLMResponse.error`, `raw_stderr` and error chunks remain private diagnostic
data: do not automatically publish or log them. Traces still contain session
IDs, paths and tool/event names; restrict access. Existing schema 1 logs are not
rewritten. See [security hardening status](docs/security-hardening.md).

| Provider | `supports_sessions` | `supports_streaming` | Session ID source |
|---|---|---|---|
| `ClaudeProvider` | ✅ | ✅ | First call mints `--session-id`; later calls pass `--resume <sid>` |
| `CodexProvider` | ✅ | ✅ | Parsed from `thread.started.thread_id` |
| `CopilotProvider` | ✅ | ✅ | Parsed from `result.sessionId` |
| `KiroProvider` | ✅ (ACP `session/load`) | ✅ | `session/new` result `sessionId`; transport = ACP JSON-RPC over stdio (`kiro-cli acp`) |

`KiroProvider` drives `kiro-cli acp` (line-delimited JSON-RPC 2.0) as one-shot turns per call: `initialize` → first turn `session/new` / resume `session/load(stored sessionId)` → `session/prompt` → `session/update` stream. Token usage comes from `usage_update` notifications; permissions are auto-answered via `session/request_permission` (`trust_all`/`trust_tools`). Authentication uses `KIRO_API_KEY` (or `kiro-cli login`).

`ClaudeProvider` runs `claude -p` with native session resume on every platform:
the first call mints a fresh `--session-id`, the library stores it, and later
calls on the same conversation pass `--resume <sid>`. The resumed session keeps
the same ID (verified against Claude Code 2.1.x). The earlier Windows hang
(issue #4) was caused by an interactive **stdin** wait. No spawn path leaves
stdin open for the CLI to read from: the subprocess helpers set `stdin=DEVNULL`,
or `stdin=PIPE` written and closed immediately for prompts over 8,000 UTF-8
bytes (issue #30). So that wait cannot happen. The Windows guard was removed in issue #27 and
verified end-to-end on Windows 11 / Claude Code 2.1.220 (plain, >8KB-via-stdin,
and MCP-on resume all keep session continuity without hanging). No conversation
content is persisted by the library.

### Warm (persistent) claude sessions

`claude -p` boots the whole harness per call. For latency-sensitive callers,
`agentcli.providers.warm` opens the process once and keeps feeding it prompts
over stdin — measured TTFT drops from 6.3–11.1s per call to 0.8–1.7s.

```python
from agentcli.providers.warm import open_warm

s = await open_warm(append_system_prompt=COMPANY_RULES)
async for chunk in s.stream("Which rule covers carryover?"):
    if chunk.type == "text":
        print(chunk.content, end="")

await s.send("/clear")     # drop the previous turns; session_id changes
print(s.session_id)        # hand this to your service to resume later
await s.close()
```

Scope is deliberately narrow: **open warm mode and hand over its `session_id`.**
Pooling, concurrency, liveness supervision, and cleaning up residual processes
after a restart belong to the consuming service — agentcli never picks its own
storage and never touches processes it does not own. One warm session is serial;
open several for parallelism. See
[docs/releases/v0.7.1.md](docs/releases/v0.7.1.md).


### Structured output (`output_schema`)

For calls that must return machine-consumable JSON — batch analyzers,
classifiers, extractors — declare the shape and let the client enforce it:

```python
resp = client.chat(payload, provider="claude",
                   output_schema={"type": "object", "required": ["results"],
                                  "properties": {"results": {"type": "array"}}},
                   schema_retries=1)          # corrective retries (default 1)
resp.parsed          # the validated Python object
```

The contract: `resp.parsed` matches the schema, **or** the call fails with
`error_type="schema"` (violations in `resp.error`, the model's last raw
text preserved in `resp.raw_content`). On a violation the client retries
with the violations fed back ("`$.results[0].id`: required field missing —
fix and return JSON only"), which converges far better than blind
re-asking; retries ride the cached system prefix, so their marginal cost
is mostly output tokens. Every attempt's tokens are summed into
`resp.tokens`.

Zero-dependency by design: the built-in validator covers the JSON-Schema
subset `type` / `required` / `properties` / `items` / `enum` — keys outside
the subset are rejected loudly at call time (no silent non-validation).
For anything richer, pass `validator=` (any callable: return `False` or
raise to reject). The schema is also declared to the model via a standard
system-prompt block. Client-level, so all three providers get the same
guarantee. Streaming calls reject `output_schema` explicitly — validation
presumes a complete response.

### Reasoning controls

Two independent, normalized controls, per call or as provider defaults:

- `effort` — how hard the model reasons: `minimal · low · medium · high · xhigh · max`.
- `thinking` — reasoning-output visibility: `off · concise · detailed`.

```python
resp = await client.chat_async("…", provider="codex",
                               effort="high", thinking="concise")
print(resp.reasoning.effort.applied)   # native level actually used
```

Unsupported levels clamp to the nearest and are reported (`resp.reasoning`,
and a streaming `event` chunk). Provider specifics: codex caps effort at
`high` (xhigh/max clamp); copilot thinking is boolean (`concise`/`detailed`
both enable summaries); claude has no thinking toggle (reported unsupported).
The streaming reasoning `event` reports how the request was *resolved*, not
whether it executed, so it is still emitted when the provider binary turns
out to be missing — whereas non-streaming `invoke`/`invoke_async` leave
`LLMResponse.reasoning` unset when the CLI never ran.

### Claude OAuth token (headless/containers)

In containerized or read-only environments where `~/.claude` is mounted
read-only, Claude's native token refresh is blocked, causing daily 401 auth failures.
`ClaudeProvider` can inject a separate OAuth token managed by agentcli:

**Token resolution** (first match wins):
1. Per-call `oauth_token` kwarg
2. Constructor `oauth_token` argument
3. `AGENTCLI_CLAUDE_OAUTH_TOKEN` environment variable
4. `~/.agentcli/claude_oauth_token` file (auto-read and stripped)

If no source provides a token, the library uses ambient CLI credentials — fully backward compatible.

**Usage:**

```python
# Constructor default (all calls):
provider = ClaudeProvider(oauth_token="ag-xxx...")

# Or per-call override:
resp = await client.chat_async(
    "...", provider="claude",
    provider_options={"oauth_token": "ag-xxx..."})

# File path (~/.agentcli/claude_oauth_token):
# - Recommended permissions: `chmod 600`
# - Group/world-readable files trigger a path-only warning (token value not logged)
# - Unreadable/missing file → silent fallback to next source
```

The token is never logged and appears only in the subprocess environment
variable `CLAUDE_CODE_OAUTH_TOKEN` — never in argv or debug traces.

## Security notes

Each provider exposes its permission flags. **Defaults are permissive for dev convenience** — tighten them when embedding into multi-tenant or untrusted contexts.

```python
from agentcli.providers.claude import ClaudeProvider
from agentcli.providers.codex import CodexProvider
from agentcli.providers.copilot import CopilotProvider
from agentcli.providers.kiro import KiroProvider
from agentcli import ProviderRegistry

registry = ProviderRegistry()
registry.register(ClaudeProvider(
    permission_mode="default",           # default | acceptEdits | plan | bypassPermissions
    allowed_tools=["Read", "Grep"],
    disallowed_tools=["Bash"],
))
registry.register(CodexProvider(
    sandbox_mode="workspace-write",      # read-only | workspace-write | danger-full-access
    full_auto=False,
))
registry.register(CopilotProvider(
    allow_all_tools=False,
    allowed_tools=["Read", "Grep"],
    disallowed_tools=["Bash"],
    add_dirs=["/tmp"],
))
# KiroProvider defaults to trust_all=True (auto-approves every tool call).
# In multi-tenant or untrusted contexts, set trust_all=False with explicit trust_tools.
registry.register(KiroProvider(
    trust_all=False,
    trust_tools=["Read", "Grep"],
))
```

### Untrusted input (claude, v0.7.7)

Claude Code attaches the contents of any `@<path>` in a prompt **before the
model runs**, even with every tool disabled (`--tools ""`) and under
`--safe-mode` (verified on Claude Code 2.1.356). agentcli forwards prompt text
as is, so a service that passes outside text (web users, mail, documents) to
Claude lets that text read files on the server: `@/etc/passwd`,
`@"C:\path with spaces\secret.txt"` or `@notes.txt` in the working folder.

Turn on `untrusted_input` for such services. It is off by default, so local
development keeps `@file` attachment.

```python
provider = ClaudeProvider(untrusted_input=True)          # constructor default
client.chat(text, provider="claude",
            provider_options={"untrusted_input": True})   # or per call
session = await open_warm(untrusted_input=True)           # warm sessions
```

When it is on:

- Every `@` in the prompt, including host-injected history serialized into
  it, becomes the full-width `＠` (U+FF20), so the CLI attaches nothing. This
  is the main defense and works on every CLI version.
- `--restricted` is added when the installed CLI lists it in `--help`.
  Older CLIs get the substitution only, with a warning.
- Built-in tools are limited to those named in `allowed_tools`; with none,
  `--tools ""`. `--restricted` alone still let the `Read` tool open files in
  the working folder (verified on 2.1.356). MCP tools named in
  `allowed_tools` are kept.
- The default `bypassPermissions` becomes `default`, because `--restricted`
  refuses bypass. Passing `permission_mode="bypassPermissions"` together with
  the option raises `ValueError`.
- `＠` in answers is turned back into `@`, so e-mail addresses read normally
  (`text`, `thinking` and `done` chunks, `LLMResponse.content`, warm
  `send`/`stream`; raw warm `stream_events` are left as received).
- System prompts and `AgentProfile` instructions are host-written and are not
  changed.
- Only Claude supports the option. Passing it to another provider fails
  closed, and fallback does not switch to a provider without it. `codex exec`
  (0.167.2) showed no `@path` attachment, but its tools and MCP servers can
  still read files; restrict them separately. Copilot and Kiro were not
  verified.

### Call-time provider options (MCP & permissions)

The constructor flags above are fixed per provider instance. To switch tools /
permissions / MCP servers **per call** — e.g. flip the *same* conversation from
read-only to acting — pass `provider_options` to `chat` / `chat_async` /
`chat_stream`. Unsupported security controls raise `ValueError`; restricted
fallback is allowed only when policy equivalence is known. Other unsupported
non-security keys are ignored. Codex policy changes require a fresh session.

```python
# Read turn: planning permission, no external tools.
client.chat("Summarize the open issues.", provider="claude",
            owner="team", alias="triager",
            provider_options={"permission_mode": "plan"})

# Act turn on the SAME session: attach an external MCP server and allow its
# write tools. The conversation continues; only permissions/tools change.
client.chat("Comment 'investigating' on issue #154.", provider="claude",
            owner="team", alias="triager",
            provider_options={
                "permission_mode": "acceptEdits",
                "mcp_config": {"pair": {                # ClaudeProvider wraps this
                    "type": "http",                     # under {"mcpServers": ...}
                    "url": "https://pair.example/mcp",
                    "headers": {"Authorization": "Bearer <token>"}}},
                "strict_mcp_config": True,              # ignore ambient MCP config
                "allowed_tools": ["mcp__pair__add_comment"]})
```

Supported `provider_options` keys:

- **claude** — `mcp_config` (dict → serialized under `--mcp-config`, or a
  path/JSON string), `strict_mcp_config`, `permission_mode`, `allowed_tools`,
  `disallowed_tools`, `env` (environment tier), `lean`, `isolated`,
  `exclude_dynamic_system_prompt` (cache-stable prefix), `debug`,
  `debug_log_path`, `partial_messages` (streaming-only).
- **codex** — `mcp_config`, `sandbox_mode`, `approval_policy`. Codex reads MCP
  servers from `~/.codex/config.toml`, so its `mcp_config` uses the
  **codex-native shape** — `{name: {url, bearer_token_env_var?}}` (HTTP; the
  token is an env-var *name*, not inline headers like claude) or
  `{name: {command, args?, env?}}` (stdio) — and each server is injected
  per-call as `-c mcp_servers.<name>=<toml>`. An act turn that needs write
  access pairs `provider_options={"sandbox_mode": "workspace-write"}` with
  `new_session=True` (resume ignores `-s`). **Caveat:** in non-interactive
  `codex exec` an MCP tool call must pass codex's approval gate or it is
  cancelled (`user cancelled MCP tool call`) — configure approval accordingly.

`mcp_config` is **provider-shaped**: claude expects `{name: {type, url,
headers}}` (wrapped under `mcpServers`), codex expects the `mcp_servers` schema
above. If you only edit files in `cwd`, you don't need `mcp_config` at all — the
`permission_mode` / `allowed_tools` constructor flags (or these per-call
overrides) are enough.

### Environment tiers (claude) — what the spawned CLI inherits

A spawned `claude` process can inherit the host machine's Claude Code
customizations — MCP servers, skills, CLAUDE.md, hooks. For an embedded
backend that is almost never what you want: tool definitions irrelevant to
your service ride along on every turn (measured in issue #56: 794k prompt
tokens and a timeout vs 196k and success for the same request), and behavior
stops being reproducible because it depends on whatever is installed on the
machine running the service. What gets in is one axis, `env`:

| tier | what gets in | ctx tokens* | for |
|---|---|---:|---|
| `"inherit"` | everything on the host (pre-0.7.2 default) | 50.7k | dev tools that *want* the host setup |
| `"explicit"` — **default** | only what you pass — `mcp_config`, `allowed_tools`, system prompt — plus built-in tools | 31.6k | embedded backends |
| `"isolated"` | built-in tools only; even explicit `mcp_config` is dead (`--safe-mode`, issue #56) | 29.5k | hard isolation, tools kept |
| `"lean"` | nothing — no customization, no tools | 4.8k | single completions |

*Same one-line prompt on a dev machine with 2 MCP servers + 28 skills,
Claude Code 2.1.229.

```python
ClaudeProvider()                       # explicit: your mcp_config/allowed_tools only
ClaudeProvider(env="inherit")          # restore pre-0.7.2 inheritance
client.chat(..., provider_options={"env": "inherit"})    # or per call
```

**Breaking change in 0.7.2:** the default used to be `inherit`. Calls that
relied on host MCP servers / skills / CLAUDE.md must now pass
`env="inherit"`. `lean=True` / `isolated=True` keep working as boolean
aliases for their tiers; combining them with `env` raises `ValueError`.

Tool routing under `explicit`/`isolated`: built-in names in `allowed_tools`
ride `--tools` (the definition allowlist — measured to actually shrink
per-turn context ~3x), while any `mcp__*` name switches the list to
`--allowedTools` (a permission gate) so narrowing your own MCP server's
tools keeps working. `mcp_config` works under `explicit` — that is the
point of the tier (`--setting-sources ""` cuts ambient inheritance but
honors explicit `--mcp-config`, unlike `--safe-mode` which kills both) —
and is ignored under `isolated`/`lean`. Known limit of `explicit`:
CLAUDE.md auto-discovery is a separate CLI mechanism, so ~1k tokens of it
still load — use `isolated` when that matters. Session resume works under
every tier (verified live).

### Performance guide (claude)

Just want the answer for your situation? The
[cookbook](docs/cookbook.md) has copy-paste recipes per case (bulk
batches, embedding, caching, Windows, parallelism, upgrades). This section
explains the mechanics behind them.

Where the time goes on a `claude -p` call, and which lever cuts which part.
All numbers measured on Claude Code 2.1.229 / macOS unless noted.

**1. Anatomy of a call.** Wall time = harness boot + context processing +
output generation. A realistic 20k-char "organize this document" job:

| tier | wall | cumulative ctx tokens | what happened |
|---|---:|---:|---|
| `inherit` | 369.6s | 592,752 | model wandered into a multi-turn tool loop |
| `explicit` | 265.4s | 529,211 | still tool-looped (built-in tools available) |
| `lean` | 145.6s | 25,563 | single turn; wall ≈ pure output generation |

**Pick the tier by workload**: data pipelines that only transform text →
`lean` (tools can only slow them down); embedded agents that need tools →
`explicit`; host-integrated dev tooling that wants your local MCP/skills →
`inherit`.

**2. Boot (~1–3s, was 3–11s on older CLIs).** agentcli spawns every child
with `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` by default (0.7.3) —
update checks / telemetry / error reporting / release-note fetches are
skipped, measured 3.0–3.1s → 2.0s per lean call. Your interactive `claude`
is unaffected (the variable rides only the child's env). To opt out, set
that variable yourself (any value) in the parent environment — an explicit
parent value always wins. For many sequential calls, amortize boot to ~zero
with a [warm session](#warm-persistent-claude-sessions).

**3. Prompt caching (server-side).** Anthropic's cache matches the request
*prefix* byte-for-byte, so keeping the prefix stable is everything:

- The CLI's system prompt embeds **dynamic sections** — cwd, OS info, git
  branch/status/recent commits, auto-memory paths. Any commit or file
  change between calls shifts those bytes and invalidates everything after
  them, **including your `system_prompt` block**. Opt in to
  `exclude_dynamic_system_prompt=True` (constructor or per call) to move
  those sections into the first user message so the prefix stays static —
  measured across a git change: `cache_creation` 1693 → 519,
  `cache_read` 3289 → 4219. Opt-in because older CLIs without the flag
  fail with unknown-option; trade-off: environment context moves to the
  user message, slightly lowering its instruction weight.
- **The cache key includes model and effort.** Switching either between
  calls is a full cache miss — pin them per batch.
- Subscription auth gets a **1-hour cache TTL** on the main conversation
  (drops to 5 minutes when usage credits are exhausted). Every cache hit
  resets the timer.
- Parallel sessions in the **same directory share the cache** — run one
  call to completion first to build it, then release the rest.
- A CLI upgrade changes the system prompt → full cache rebuild.
- Verify all of this from `TokenUsage.cached_tokens` /
  `cache_creation_tokens` (0.7.2) — don't guess.

**4. Generation usually dominates.** In the table above, lean's 145s is
almost entirely output-token generation (17k output tokens). Levers, in
order of preference: batch fewer items per call; pick a faster model
(`haiku` where quality allows); lower `effort` — **but effort/thinking
changes output quality, so never lower it on quality-sensitive work
without an A/B on your own task** (one real case here: sonnet refused
security-related articles that opus processed, so the 11% speed cost of
opus was the right trade). Remember effort is part of the cache key.

Evidence anchors for that A/B (researched 2026-08): hard-disabling
thinking (`MAX_THINKING_TOKENS=0`) costs a reproducible **10–15pp of
accuracy** across independent benchmarks — reserve it for pure
classification/extraction on models without effort control, if anywhere.
Official effort anchors: **Sonnet 5 at `medium` ≈ Sonnet 4.6 at `high`**,
and Opus 4.5 at `medium` matched Sonnet 4.5's best SWE-bench score while
emitting 76% fewer output tokens — so `medium` is the best-grounded
stepdown, but Anthropic's own guidance is to lower effort **only after
your own eval confirms quality holds**. `low` is documented as "some
capability reduction" and recommended for non-coding chat only. Effort is
a behavioral signal, not a hard cap — the model still thinks on genuinely
hard problems even at lower levels.

**5. Concurrency.** Rate limits are pooled per account, not per session.
Community reports (anecdotal, not systematic): bursts beyond ~3–4
simultaneous spawns hit 429 (`Server is temporarily limiting requests`)
even on top paid tiers. A queue with 3–4 concurrent children plus start
jitter is a sensible default; combine with the same-directory cache-warming
order above.

**6. Known upstream issues.**

- **claude-code#83859**: v2.1.220/221 headless `-p` can stall ~405s early
  in a session (unresolved upstream). If you must run those versions, keep
  subprocess timeouts ≥ 420s so a stall doesn't read as a hang; better,
  upgrade the CLI.
- **claude-code#5653**: a bloated `~/.claude.json` slows every startup —
  repeated `-p` calls accumulate project history there; trim it
  periodically on busy hosts.

### Lean mode & debug (claude)

For a single completion that needs no tools — summarize / generate / draft over
a large context — `lean=True` strips the agent harness: it adds `--safe-mode`
(no CLAUDE.md/skills/plugins/hooks/MCP/custom agents) and `--tools ""` (no
built-in tools). `lean` is the strictest environment tier (`env="lean"`;
see *Environment tiers* above). The completion then can't pay for MCP startup or wander into an
autonomous tool loop. The dominant remaining cost is output-token generation, so
also pick a faster model when latency matters.

```python
# ~50k-char text → meeting minutes, no tools needed:
client.chat(report_text, provider="claude",
            model="claude-haiku-4-5",            # output speed is the main lever
            provider_options={"lean": True})     # strip harness; block tool loops
```

When a call is mysteriously slow, `debug=True` (optionally with
`debug_log_path`) appends Claude's `--debug`, logs the payload-redacted argv, and
for streaming records a per-chunk timeline so a tool loop or init stall is
visible. A `debug_log_path` appends a JSON-Lines trace (argv, chunk timeline,
stderr length, elapsed) you can inspect after reproducing the slow call.

```python
async for chunk in client.chat_stream(prompt, provider="claude",
                                       provider_options={
                                           "debug": True,
                                           "debug_log_path": "/tmp/agentcli.jsonl"}):
    ...
```

By default Claude's `stream-json` emits whole message blocks, so a single long
completion arrives as one `text` chunk near the end. Pass
`partial_messages=True` (streaming only) to add `--include-partial-messages` so
Claude emits token-level `text_delta`/`thinking_delta` events — `chat_stream`
then yields incremental `text`/`thinking` chunks (live A/B: a 12s generation's
first token dropped from ~12s to ~6s, 1 chunk → 28).

```python
async for chunk in client.chat_stream(prompt, provider="claude",
                                      provider_options={"partial_messages": True}):
    if chunk.type == "text":
        print(chunk.content, end="", flush=True)   # token-by-token
```

`env` / `lean` / `isolated` / `debug` / `partial_messages` are
provider-specific controls. Unsupported security options are rejected and
fallback must preserve the policy. Unknown non-security diagnostic keys can
still be ignored. `debug` is also supported by Codex/Copilot;
`partial_messages` remains Claude-specific.

### Tracking running CLIs (diagnostics)

Because each spawn runs in its own process group (0.6.2+), the bundled
`scripts/agentcli_ps.py` lists in-flight `claude -p` / `codex exec` /
`copilot -p` runs grouped by PGID — leader plus its children (MCP servers, node
helpers) — and flags `[long]` / `[residual]` / `[defunct]` groups. Zero deps
(stdlib + `ps`, POSIX):

```bash
python3 scripts/agentcli_ps.py                 # running agent groups
python3 scripts/agentcli_ps.py --older-than 300  # only suspiciously long ones
python3 scripts/agentcli_ps.py --kill <PGID>     # SIGKILL a stuck group
```

### Session liveness & recovery

Sessions resume across calls (and across restarts with `SQLiteStore`). If a
stored session is gone, the next call auto-opens a fresh one — claude on
`No conversation found with session ID`, codex on `no rollout found for thread
id` — and persists the new id (the reopened session starts without prior
history, since the CLI owns history and agentcli stores only the id).

To check before calling, `session_alive` probes the session file without an LLM
call:

```python
alive = client.session_alive("claude", owner="team", alias="triager", cwd=cwd)
# True = resumable · False = gone (next call reopens) · None = unknown (e.g. copilot)
```

### Pinned context (one big input, many queries)

For "load a big transcript once, then ask many things against it" — e.g. several
meeting-minute formats and revision requests — `pin_context` returns a
`ContextSession` with two modes:

```python
ctx = client.pin_context(transcript, provider="claude", owner="u", alias="mtg",
                         model="claude-haiku-4-5")

# refine(): continue the same session — the transcript is sent ONCE, follow-ups
# send only the instruction (the CLI session remembers it).
ctx.refine("Draft formal minutes.")
ctx.refine("Make them shorter.")          # sees the prior answer

# fork(): independent variations — each re-seeds the transcript in a fresh
# session so they don't see each other.
ctx.fork("Extract action items only.")
ctx.fork("Write a casual summary.", label="summary")
```

When you need **several big outputs**, `fork_many` runs independent variations
in parallel with a concurrency cap (wall-time ≈ the slowest, not the sum):

```python
results = await ctx.fork_many(
    ["Detailed minutes.", "Full issue table.", "Stakeholder report."],
    concurrency=3, labels=["minutes", "issues", "report"])
```

For large outputs, `fork_stream` each item to a file, or run non-lean and let
the agent write the files itself (`Write` tool in `cwd`).

Come back later (or after a process restart): re-`pin_context` with the same
`alias` and transcript. `refine` checks `session_alive` — if the session is
still alive it resumes (no re-send); if it died (expired/deleted) it
**auto-re-seeds** the transcript into a fresh session. Each mode has
`*_async` / `*_stream` variants. (agentcli stores only the session id, so the
host holds the transcript to reconstruct the handle.)

## Testing

```bash
pip install -e ".[dev]"
pytest
```

The test suite covers session routing, async/streaming parity, alias resolution, health checks, drift detection, usage aggregation, profile materialization, SQLite session persistence, same-conversation concurrency, lean/debug command building, partial-message token streaming, process-group teardown, and Codex/Copilot JSONL parsing.

## Status

- **0.7.7** — `untrusted_input` for Claude: blocks `@<path>` file attachment from outside text (see [Untrusted input](#untrusted-input-claude-v077)).
- **0.7.6** — security hardening, service authentication isolation, session and stream lifecycle repairs, and structured CLI failure preservation (#81/#82).
- **0.7.5** — account quota lookup, structured output, and modern Codex CLI compatibility.

- **0.5.1** — Claude native session resume on macOS/Linux (stateless only on Windows, #4), explicit history modes (`new_session`, working `inject_context`), Copilot stream error normalization, same-conversation call serialization, Codex `--` argument hardening.
- **0.4.3** — Claude provider declared stateless: `-p` mode no longer pairs with `--resume`, fixing a 5-minute Windows hang (#4).
- **0.4.2** — Codex bootstrap greeting filtering and one-time resume retry for greeting-only first turns.
- **0.4.1** — Windows Codex binary resolution and explicit provider token usage reliability metadata.
- **0.4.0** — product-facing polish: safe health output, standardized stream errors, pre-output stream fallback, alias status, and metadata-only session cleanup.
- Runtime deps: **none**.
- Existing CI covers Linux/macOS. A manual Windows security workflow covers
  Python 3.11/3.14; local Windows tests cover native launchers and npm shims.
  Copilot supports its standalone CLI or the `gh copilot` wrapper.

## Documentation

- Korean README: [README.ko.md](README.ko.md)
- Product positioning: [docs/positioning.md](docs/positioning.md) / [docs/positioning.ko.md](docs/positioning.ko.md)
- Release checklist: [docs/release.md](docs/release.md) / [docs/release.ko.md](docs/release.ko.md)
- v0.7.7 release note: [docs/releases/v0.7.7.md](docs/releases/v0.7.7.md) / [docs/releases/v0.7.7.ko.md](docs/releases/v0.7.7.ko.md)
- v0.7.6 release note: [docs/releases/v0.7.6.md](docs/releases/v0.7.6.md) / [docs/releases/v0.7.6.ko.md](docs/releases/v0.7.6.ko.md)
- Security hardening: [docs/security-hardening.md](docs/security-hardening.md) / [docs/security-hardening.ko.md](docs/security-hardening.ko.md)
- Operating runbook: [docs/operations.md](docs/operations.md) / [docs/operations.ko.md](docs/operations.ko.md)
- Run on Android (Termux): [docs/termux-setup.md](docs/termux-setup.md) / [docs/termux-setup.ko.md](docs/termux-setup.ko.md)

## License

MIT. See `LICENSE`.
