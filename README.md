# Hermes Project Diagnostics

Private Hermes Agent extension. This repository tracks source and offline regression tests only; runtime settings, credentials, sessions, and state are not included.

## Verification

From this directory with Hermes 1.0 installed, run:

```sh
hermes --run-module unittest discover -s . -p test_compat.py
```

Use the native plugin lifecycle and review operator permissions before enabling the extension.
