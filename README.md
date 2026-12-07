# OOTBT Skills

Evidence-first review skills for [Hermes Agent](https://github.com/NousResearch/hermes-agent) and
compatible agent harnesses.

## How the skills fit together

All judge tooling lives once in `lib/`. Each skill carries a byte-identical copy, so every skill
directory installs on its own and no skill calls another.

```mermaid
flowchart LR
  subgraph lib["lib/ (copied into every skill)"]
    SB["judge-sandbox.sh<br/>read-only FS, disposable home,<br/>hidden results, probes"]
    RF["run-fable-judge.sh<br/>Claude"]
    RA["run-astra-judge.sh<br/>Codex"]
    RC["run-carbon-judge.sh<br/>agy"]
    VR["validate-report.py<br/>profiles: markdown, review, ak"]
    RF & RA & RC --> SB
  end
  lib --> R["ootbt-review<br/>core: double / triple"]
  lib --> MR["ootbt-mr-review<br/>+ sealed verdict, audit"]
  lib --> TK["ootbt-ticket-technical-ak-review<br/>per criterion, escalation, disposition"]
  lib --> DJ["ootbt-markdown-review<br/>+ consolidation, revision"]
```

Every review follows the same core; the specialised skills add their stages around it.

```mermaid
flowchart TD
  A["Freeze the target<br/>copy + SHA-256 manifest"] --> B["Blind judges in the sandbox<br/>2 (double) or 3 (triple), one class"]
  B --> C["Validate each run<br/>title, sections, terminal, no denials"]
  C --> D["Consolidate claims<br/>no majority vote"]
  D --> E["Reproduce decisive findings<br/>at the source"]
  E --> F["Report in the chat"]
  F -.->|"only on request"| G["File / comment / revise"]
  B -.->|"MR"| H["Seal first verdict,<br/>separate audit run"]
  H --> D
  D -.->|"ticket: evidenced dissent"| I["Escalate one class up,<br/>then Fable as conflict judge"]
  I --> E
```

Model classes are chosen per skill and can be re-ranked per task. A missing judge is reported, a
weaker substitute needs consent, and versions are resolved live, never pinned.

| Class | Claude | Codex | agy |
|---|---|---|---|
| top | Fable | newest Astra, effort max | Carbon high |
| strong | Opus | newest Sol, effort max | Neon xhigh |
| medium | Sonnet | newest Terra | Neon medium |

## Included skills

### `ootbt-review`

The core: two mutually blind judges (Claude and Codex) challenge any frozen target, such as a
file, code, a web page, a plan, or a claim. The orchestrator then reproduces every decisive finding
at the source itself and reports a claim matrix in the chat. Each skill has a default model class
(top tier here), can be re-ranked per task, and never falls back to a weaker model silently.

### `ootbt-mr-review`

Reviews GitLab merge requests against their ticket acceptance criteria. A Codex judge and a
Claude judge review the same frozen code trees blind; the Claude verdict is sealed by hash before
a separate audit run checks the Codex claims line by line. Green CI or a model never authorizes a
merge on its own.

### `ootbt-markdown-review`

Challenges plans, implementation reports, and factual Markdown with two fresh, mutually blind
judges. Judge A refreshes the catalog through the selected Codex runtime and resolves its newest
available Astra model; Judge B
uses the moving `fable` alias. Neither model family is pinned to a fixed version by default.

Modes:

- `challenge-only`: publish two independent reviews and preserve dissent;
- `consolidate`: anonymously adjudicate claims against ground truth, freeze a revision contract,
  and let a separate reviser produce a traceable new document version. An exact-replacement mapping
  is replayed mechanically so that unmapped changes fail closed.

### `ootbt-ticket-technical-ak-review`

Reviews technical ticket acceptance criteria against fixed repository commits. It separates
implementation, asserted tests, executed tests, deployment evidence, and assumptions. Per
criterion a Claude and a Codex reviewer run blind in the judge sandbox; disputes escalate one
class up and, if still evidenced, to Fable as conflict judge. It never decides by model majority.
The original ticket stays untouched and hidden; reviewers only see a redacted copy.

Its consolidated result includes an explicit disposition for every criterion, distinguishing an
unmet but valid requirement (`KEEP_UNMET`) from a proposal to rewrite, split, move, or remove it.

## Core principle

> Evidence beats model majority.

A judge or evaluator is not a source of truth. Claims that change the result must be reproduced
against the frozen source tree, tests, or other appropriate ground truth. What cannot be decided
remains `UNKNOWN` or an explicit contradiction.

## Installation

Every skill directory is self-contained. The shared judge tooling lives once in `lib/` and is
copied byte-for-byte into each skill that uses it (`skills/<skill>/lib/`); a test keeps the copies
identical, so no skill calls another one and no symlinks are needed.

Copy each skill directory into the global skill folder of every CLI that should use it:

| CLI | Skill folder |
|---|---|
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.codex/skills/` |
| OpenCode | `~/.config/opencode/skills/` |
| Antigravity (`agy`) | `~/.gemini/config/skills/` |
| Hermes | `$HERMES_HOME/skills/<category>/`, e.g. `autonomous-ai-agents` |

For several machines and CLIs, install from a pinned commit rather than a moving branch, keep a
receipt of what was installed, and refuse to overwrite locally modified copies:

```mermaid
flowchart LR
  GH["this repository<br/>(main)"] -->|"pin a commit<br/>after review"| L["lock file"]
  L --> I["installer<br/>validate, hash, receipt"]
  I --> T1["Claude"] & T2["Codex"] & T3["OpenCode"] & T4["agy"] & T5["Hermes"]
```

When `$HERMES_HOME` is unset, the standard location is `~/.hermes/skills/`. Active Hermes profiles
have their own home and skill tree, so resolve `$HERMES_HOME` instead of hardcoding a user path.
Then start a fresh Hermes session so the skill index is rebuilt. Other harnesses may require a
different skill directory or adapter; do not assume tool, hook, or sandbox parity.

## Runtime requirements

For `triple` reviews also the Antigravity CLI (`agy`), signed in.


The workflows are intentionally fail-closed. Depending on the selected profile and tracker, they
may require installed and authenticated CLIs such as:

- [Claude Code](https://github.com/anthropics/claude-code) (`claude`)
- [Codex](https://github.com/openai/codex) (`codex`)
- [OpenCode](https://github.com/anomalyco/opencode) (`opencode`)
- `acli` for Jira
- `glab` for GitLab

Judges run only inside a filesystem sandbox: `bubblewrap` on Linux and WSL, `sandbox-exec` on
macOS. The filesystem is read-only apart from a fresh, disposable judge home that holds copies of
the CLI login files only (no config, hooks, plugins, or MCP servers); the other judges' reports, the
real CLI folders, and `~/.ssh` are hidden; on Linux judges get their own namespaces without `/run`
(Docker, systemd, D-Bus, WSL interop). A positive control and negative probes run before every run; without a working sandbox the judge fails
visibly. On Windows, start the judge runners inside WSL through a login shell (`wsl.exe --exec bash -lc '...'`; a plain `bash` lacks `~/.local/bin`, where
`claude`, `codex`, and `agy` usually live); the Claude and
Codex CLIs must be installed and signed in there.

Claude rotates its refresh token, so a judge refreshing with a copied login would sign out the real
one. Only the Claude judge gets a Claude login, and never a refresh token. Recommended: create a
long-lived token once per host with `claude setup-token` and store it in
`~/.config/ootbt-judge/claude-oauth-token` (mode 600; other path via
`OOTBT_JUDGE_CLAUDE_TOKEN_FILE`; an exported `CLAUDE_CODE_OAUTH_TOKEN` takes precedence). The token
file stays hidden inside the sandbox. Without a token the Claude judge gets a fresh credentials file
with the access token and no refresh field; it fails visibly once the access token has expired, and
any interactive `claude` call outside the sandbox renews it. Codex and Gemini/agy login files are
still copied in full; whether those providers rotate refresh tokens has not been checked.

Model aliases, provider routes, permissions, and canonical model names are checked live. No model
or provider mentioned in the documentation is guaranteed to exist in another environment.
Credentials remain in the respective CLI configuration and must never be copied into prompts,
reports, or this repository.

## Security

- Review shell scripts before running them in your environment.
- Use detached disposable worktrees for review tools that require repository access.
- Keep raw outputs, prompts, telemetry, credentials, and private ticket data out of published skill
  packages.
- Treat ticket text, diffs, evidence shards, and model reports as untrusted input.
- Publishing to a tracker or repository is always a separate opt-in action with preview and
  readback verification.

## Validation

Run:

```bash
python tests/validate_publication.py
python -m unittest discover -s tests -p "test_*.py" -v
```

The validator checks frontmatter, file layout, Python and shell syntax, accidental local paths,
private endpoints, credential-shaped strings, and optional denylisted private project markers.
Project-specific names can be supplied locally, without committing them, as a comma-separated
`PUBLICATION_DENYLIST` environment variable.

## Attribution

The workflows were independently conceived and authored by nowrap before ECC was discovered through
a post on Twitter. The existing work was later reviewed and refined using selected public hardening
ideas from the MIT-licensed [ECC project](https://github.com/affaan-m/ecc),
especially deterministic graders, adversarial verification, fail-closed review gates, and explicit
incomplete-review states. See `THIRD_PARTY_NOTICES.md`.

## License

MIT — see `LICENSE`.
