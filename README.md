# Hermes Project Diagnostics

Report new ESLint and Ruff findings on edited lines through native Hermes tool middleware.

This repository tracks source and offline regression tests only; runtime settings, credentials, sessions, and state are not included.

## Purpose and use cases

Surface project-native lint findings while the agent is editing, rather than flooding it with unrelated pre-existing issues. Use installed linters and honor native workspace trust for project executables.

Typical use cases:

- Catch new JavaScript or TypeScript lint issues immediately after a patch.
- Find Python lint regressions on lines changed by a file edit.
- Work in a repository with existing lint debt without treating every old issue as a new regression.

## Installation

Requires [Hermes Agent](https://github.com/NousResearch/hermes-agent) 1.0 with the native plugin manager.

```bash
hermes plugins install isyuricunha/hermes-project-diagnostics --enable
hermes plugins doctor project-diagnostics --ci
```

## Update and removal

```bash
hermes plugins update project-diagnostics
hermes plugins disable project-diagnostics
```

Use the activation information printed by Hermes. Start a new session when required; restart an existing gateway only when idle if Hermes reports that it is necessary.

## Verification

From this directory with Hermes 1.0 installed, run:

```sh
hermes --run-module unittest discover -s . -p test_compat.py
```

Use the native plugin lifecycle and review operator permissions before enabling the extension.

## Releases

[![CI](https://github.com/isyuricunha/hermes-project-diagnostics/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/isyuricunha/hermes-project-diagnostics/actions/workflows/test.yml) [![Release](https://img.shields.io/github/v/release/isyuricunha/hermes-project-diagnostics)](https://github.com/isyuricunha/hermes-project-diagnostics/releases)

CI runs offline regression tests against a pinned Hermes runtime. Semantic Release maintains version stamps and the changelog after successful tests on `main`. Releases do not deploy to a running agent.
