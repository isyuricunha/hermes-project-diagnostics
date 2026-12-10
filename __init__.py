"""Project linter feedback after edits (Claude Code surfaces IDE diagnostics after each edit).

Hermes already checks syntax and LSP diagnostics on write. This adds the PROJECT linter for the file
just written: ESLint (nearest eslint config + local node_modules/.bin/eslint) for
JS/TS, Ruff for Python. Only findings on lines the edit added or changed are
reported, attached to the tool result as `lint_new_issues`. Silent when clean,
when no linter is set up. Project executables require native workspace trust.
Enrichment uses composable tool_execution middleware; no core files are changed.
"""
from __future__ import annotations

import difflib
import json
import os
import shutil
import subprocess
from pathlib import Path

JS_EXT = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte", ".astro"}
PY_EXT = {".py", ".pyi"}
SKIP_PARTS = {"node_modules", "dist", "build", ".next", ".venv", "venv", "__pycache__", ".git"}
ESLINT_CONFIGS = ("eslint.config.js", "eslint.config.mjs", "eslint.config.cjs", "eslint.config.ts",
                  "eslint.config.mts", "eslint.config.cts", ".eslintrc.js", ".eslintrc.cjs", ".eslintrc.json",
                  ".eslintrc.yaml", ".eslintrc.yml", ".eslintrc")
MAX_BYTES = 1_500_000
MAX_ISSUES = 12
ESLINT_TIMEOUT = 25
RUFF_TIMEOUT = 10



def _resolve(path, task_id=""):
    raw = str(path or "").strip()
    if not raw:
        return None
    p = Path(raw).expanduser()
    if not p.is_absolute():
        try:
            from tools.file_tools import _resolve_base_dir
            base = _resolve_base_dir(task_id)
            if not base:
                return None
            p = Path(base) / p
        except Exception:
            return None
    return p.resolve()


def _eligible(p: Path):
    return p.suffix in JS_EXT | PY_EXT and not (set(p.parts) & SKIP_PARTS)


def _read(p: Path):
    try:
        if p.is_file() and p.stat().st_size <= MAX_BYTES:
            return p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        pass
    return None


def _up(start: Path, names):
    for d in [start, *start.parents]:
        for n in names:
            if (d / n).exists():
                return d, d / n
    return None, None


def _changed_lines(old, new):
    if old is None:
        return set(range(1, new.count("\n") + 2))
    sm = difflib.SequenceMatcher(a=old.splitlines(), b=new.splitlines(), autojunk=False)
    lines = set()
    for tag, _i1, _i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "insert"):
            lines.update(range(j1 + 1, j2 + 1))
    return lines


def _eslint(p: Path, text: str):
    cfg_dir, _ = _up(p.parent, ESLINT_CONFIGS)
    if cfg_dir is None:
        return None, []
    bin_dir, binary = _up(cfg_dir, ("node_modules/.bin/eslint",))
    if binary is None:
        return None, []
    r = subprocess.run([str(binary), "--stdin", "--stdin-filename", str(p), "--format", "json"],
                       input=text, capture_output=True, text=True, cwd=str(cfg_dir), timeout=ESLINT_TIMEOUT)
    data = json.loads(r.stdout or "[]")
    out = []
    for res in data:
        for m in res.get("messages", []):
            if not m.get("ruleId"):
                continue
            out.append((int(m.get("line") or 0), int(m.get("column") or 0), m["ruleId"],
                        str(m.get("message", "")).strip(), "error" if m.get("severity") == 2 else "warning"))
    return "eslint", out


def _ruff_bin(root: Path):
    for cand in (root / ".venv/bin/ruff", Path(os.path.expanduser("~/.local/bin/ruff"))):
        if cand.exists():
            return str(cand)
    return shutil.which("ruff")


def _ruff(p: Path, text: str, *, trusted: bool = True):
    root, _ = _up(p.parent, ("pyproject.toml", "ruff.toml", ".ruff.toml"))
    root = root or p.parent
    if trusted:
        binary = _ruff_bin(root)
    else:
        # Ruff configuration is data, but a project-local executable is code.
        global_ruff = Path.home() / ".local/bin/ruff"
        binary = str(global_ruff) if global_ruff.is_file() else None
    if not binary:
        return None, []
    r = subprocess.run([binary, "check", "--output-format=json", "--stdin-filename", str(p), "-"],
                       input=text, capture_output=True, text=True, cwd=str(root), timeout=RUFF_TIMEOUT)
    data = json.loads(r.stdout or "[]")
    out = [(int(d["location"]["row"]), int(d["location"]["column"]), d.get("code") or "ruff",
            str(d.get("message", "")).strip(), "error") for d in data]
    return "ruff", out



def _trusted(path: Path) -> bool:
    from agent.lsp.manager import parse_trusted_workspaces
    from agent.lsp.workspace import is_trusted_workspace, operator_workspace_roots
    from hermes_cli.config import load_config_readonly
    cfg = load_config_readonly().get("lsp") or {}
    roots = parse_trusted_workspaces(cfg.get("trusted_workspaces"))
    return is_trusted_workspace(str(path.parent), roots, operator_workspace_roots())


def _targets(tool_name, args, task_id):
    from tools.environments.sandbox_scope import hosted_scope
    from tools.file_tools_paths import _terminal_env_type_for_task, _resolve_path_for_task
    if hosted_scope() is not None or _terminal_env_type_for_task(task_id) != "local":
        return []
    raw = [args["path"]] if isinstance(args.get("path"), str) and args["path"] else []
    if tool_name == "patch" and args.get("mode") == "patch" and isinstance(args.get("patch"), str):
        from tools.file_tools import _collect_v4a_header_paths
        parsed = _collect_v4a_header_paths(args["patch"])
        if isinstance(parsed, str):
            return []
        raw.extend(parsed[1])
    return list(dict.fromkeys(p for v in raw
                              if _eligible(p := Path(_resolve_path_for_task(v, task_id)).resolve())))


def _safe_note(text):
    from agent.redact import REDACTION_UNAVAILABLE, redact_for_egress
    value = redact_for_egress(text, urls=True)
    return "[diagnostic text withheld by redaction]" if value == REDACTION_UNAVAILABLE else value


def _tool_execution(tool_name="", args=None, task_id="", next_call=None, **kw):
    # Scope and snapshots are per invocation, not shared between concurrent calls.
    if tool_name not in ("write_file", "patch") or not isinstance(args, dict):
        return next_call(args)
    try:
        before = [(p, _read(p)) for p in _targets(tool_name, args, task_id or "default")]
    except Exception:
        before = []
    result = next_call(args)
    if not before or not isinstance(result, str):
        return result
    try:
        from model_tools import _tool_result_observer_fields
        if _tool_result_observer_fields(tool_name, result)[0] != "ok":
            return result
        data = json.loads(result)
        if not isinstance(data, dict) or data.get("error") or data.get("success") is False:
            return result
    except Exception:
        return result
    issues, skipped = [], []
    for p, old in before:
        try:
            text = _read(p)
            if text is None or text == old:
                continue
            trusted = _trusted(p)
            if p.suffix in JS_EXT:
                if not trusted:
                    if _up(p.parent, ESLINT_CONFIGS)[0] is not None:
                        skipped.append("Project ESLint skipped: workspace is not trusted by Hermes.")
                    continue
                tool, findings = _eslint(p, text)
            else:
                tool, findings = _ruff(p, text, trusted=trusted)
            if not tool:
                continue
            changed = _changed_lines(old, text)
            fresh = [i for i in findings if i[0] in changed]
            prefix = p.name + ": " if len(before) > 1 else ""
            for ln, col, rule, msg, sev in fresh[:MAX_ISSUES]:
                issues.append(_safe_note(f"{prefix}L{ln}:{col} {sev} {rule}: {msg}"))
            if len(fresh) > MAX_ISSUES:
                issues.append(f"... {len(fresh) - MAX_ISSUES} more in this file")
        except Exception:
            continue
    if issues:
        data["lint_new_issues"] = list(data.get("lint_new_issues") or []) + issues
        data["lint_note"] = "Project linter reports findings on changed lines. Fix or justify each before completion."
    if skipped:
        data["project_lint_skipped"] = list(dict.fromkeys(skipped))
    return json.dumps(data, ensure_ascii=False) if issues or skipped else result


def register(ctx):
    ctx.register_middleware("tool_execution", _tool_execution)
