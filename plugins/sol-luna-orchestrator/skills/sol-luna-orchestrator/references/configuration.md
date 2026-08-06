# Configuration contract

The setup intentionally changes only these user-level Codex values:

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

It also installs `~/.codex/agents/luna-worker.toml` with the custom role name
`luna_worker`.

## Why these roles

- Sol is the root model for open-ended reasoning, decomposition, arbitration,
  integration, and final ownership.
- Luna is the worker model for clear, repeatable, bounded execution.
- Max reasoning gives Luna more room to reason, but normally increases latency
  and token use.

## User-input feature

`default_mode_request_user_input = true` exposes Codex's structured
request-user-input capability outside Plan mode on surfaces that support it.
It reduces the chance that a default-mode run silently commits to a material
assumption. It does not require a question for every uncertainty and cannot add
the tool to a surface that does not support it.

## Operational limits

- Model names and available effort levels depend on the current Codex build,
  account, provider, and workspace policy.
- Agent defaults do not force delegation. Runtime instructions still decide
  whether subagents may be spawned.
- Existing project or managed configuration can override user configuration.
- A new session is required after configuration changes.

## Official references

- Codex subagents:
  https://learn.chatgpt.com/docs/agent-configuration/subagents
- Codex models:
  https://learn.chatgpt.com/docs/models
- Build skills:
  https://learn.chatgpt.com/docs/build-skills
- Package plugins:
  https://developers.openai.com/plugins/build/plugins
