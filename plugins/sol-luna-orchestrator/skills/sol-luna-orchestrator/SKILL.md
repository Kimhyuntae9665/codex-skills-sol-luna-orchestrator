---
name: sol-luna-orchestrator
description: Configure, repair, explain, or verify a Codex multi-agent setup that uses GPT-5.6 Sol as the root orchestrator and GPT-5.6 Luna at Max reasoning for bounded worker tasks. Use for config.toml agent defaults, custom luna_worker setup, default-mode user-input support, model-role checks, and safe installation of this exact Sol/Luna pattern. Do not use for ordinary one-off model switching or unrelated agent design.
---

# Sol Luna Orchestrator

Configure Codex so Sol owns ambiguous planning and final integration while Luna
workers handle clearly bounded, independently verifiable tasks.

## Choose the operation

- For a request to install, configure, repair, or enable the setup, follow the
  write workflow.
- For a request to inspect or verify an existing setup, run only the read-only
  checks.
- For a conceptual question, explain the roles and tradeoffs without changing
  files. Read `references/configuration.md` when exact keys or limitations are
  relevant.
- Do not change `service_tier`, approval policy, sandbox policy, MCP settings, or
  unrelated configuration.

## Write workflow

1. Resolve Codex home from `CODEX_HOME`, or use `~/.codex` when it is unset.
2. Inspect the existing `config.toml` and `agents/luna-worker.toml`. Preserve all
   unrelated settings.
3. Check that the installed Codex build and account expose `gpt-5.6-sol`,
   `gpt-5.6-luna`, multi-agent configuration, and `max` effort. If model
   availability cannot be confirmed, state that limitation before changing
   files.
4. Preview the exact changes:

   ```bash
   python scripts/configure_sol_luna.py --dry-run
   ```

5. If the user authorized configuration, apply it:

   ```bash
   python scripts/configure_sol_luna.py
   ```

   The script must create timestamped backups before replacing existing files.

6. Verify the installed state:

   ```bash
   python scripts/configure_sol_luna.py --check
   codex doctor
   ```

   If `codex doctor` is unavailable in that build, use `codex --version` and
   inspect the effective configuration with the build's supported diagnostic
   command.

7. Tell the user to start a new Codex session so the new root model, defaults,
   and custom role are loaded.

## Read-only verification

Run:

```bash
python scripts/configure_sol_luna.py --check
```

Also inspect:

- the effective root model and reasoning effort;
- the default subagent model and reasoning effort;
- the `luna_worker` custom role;
- whether the active backend actually offers both named models.

Do not treat a syntactically valid config as proof that an unavailable model can
be used by the user's account.

## Delegation contract

- Keep Sol as the root owner of goals, ambiguity, decomposition, integration,
  and the final answer.
- Give Luna only bounded tasks with explicit scope, inputs, constraints, success
  criteria, and permitted files or systems.
- Require each worker result to say what changed, how it was verified, and what
  remains unresolved.
- Do not delegate merely because the setup exists. Delegate only when the user
  asks for subagents or the active host instructions permit delegation.
- Keep unclear, high-risk, tightly coupled, or authorization-sensitive work with
  the root agent until its boundaries are resolved.

## Safety and limits

- Preserve comments and unrelated TOML entries.
- Never overwrite the entire config with a template.
- Never delete backups automatically.
- Stop if the existing TOML is invalid or contains duplicate target tables that
  cannot be updated safely.
- Explain that Max reasoning usually costs more tokens and latency.
- Explain that `default_mode_request_user_input = true` makes the user-input tool
  available outside Plan mode only when the current Codex surface supports it;
  it does not force Codex to ask a question on every decision.
- Explain that configuration enables the roles but does not guarantee that every
  task will be delegated.
