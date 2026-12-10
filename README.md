# Hermes Project Diagnostics

Hermes Agent extension. This repository tracks source and offline regression tests only; runtime settings, credentials, sessions, and state are not included.

## Verification

From this directory with Hermes 1.0 installed, run:

```sh
hermes --run-module unittest discover -s . -p test_compat.py
```

Use the native plugin lifecycle and review operator permissions before enabling the extension.

## Releases

[![CI](https://github.com/isyuricunha/hermes-project-diagnostics/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/isyuricunha/hermes-project-diagnostics/actions/workflows/test.yml) [![Release](https://img.shields.io/github/v/release/isyuricunha/hermes-project-diagnostics)](https://github.com/isyuricunha/hermes-project-diagnostics/releases)

CI runs offline regression tests against a pinned Hermes runtime. Semantic Release maintains version stamps and the changelog after successful tests on `main`. Releases do not deploy to a running agent.
