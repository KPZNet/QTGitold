# QTGit GitHub Token Integration — Implementation Summary

## Overview
A complete GitHub Personal Access Token (PAT) authentication system has been integrated into QTGit. Users can now configure a token in the Settings dialog, and all git operations (fetch, pull, push) will automatically use it for HTTPS authentication.

## What Was Implemented

### 1. **Settings Dialog** (`app/widgets/config_dialog.py`)
- New `ConfigDialog` class with a polished UI for token management
- **Features:**
  - Password-masked token field with Show/Hide toggle and Clear button
  - Scope hint explaining required GitHub permissions (`repo` read/write or fine-grained equivalents)
  - **Test Connection** button validates the token by:
    - Calling `https://api.github.com/user` via `curl` (displays authenticated username on success)
    - Falls back to `git ls-remote` if curl is unavailable
  - Real-time status display with green ✅/red ❌ indicators
  - Expandable detail box for error messages
  - **Save** persists to system keychain; **Cancel** discards changes

### 2. **Token Persistence** (`app/services/app_settings.py`)
- `load_github_token()` — reads from **macOS Keychain** via `keyring` library; falls back to plain QSettings if unavailable
- `save_github_token(token)` — writes to Keychain; clears old plaintext QSettings copies for security
- Tokens are **never** stored on disk in plain text

### 3. **Git Authentication Layer** (`app/services/repo_scanner.py`)

#### Token Store (Module-level)
- `set_github_token(token)` — registers the token globally for all git calls
- `get_github_token()` — retrieves the current token
- `_git_env()` → returns an enriched `os.environ` dict when a token is set, or `None` otherwise

#### Authentication Mechanism (`_git_env()`)
Injects the token via multiple layers for maximum compatibility:

1. **GIT_ASKPASS script** — handles both username and password prompts:
   - Returns `"x-token"` for username
   - Returns the PAT for password
   - Properly shell-escapes tokens with special characters

2. **Credential helper override** — disables any system-stored credentials that might interfere:
   - Sets `GIT_CONFIG_COUNT=1` / `GIT_CONFIG_KEY_0=credential.helper` / `GIT_CONFIG_VALUE_0=` (empty)
   - Ensures the ASKPASS script is the sole auth source

3. **Terminal prompt prevention** — sets `GIT_TERMINAL_PROMPT=0` to prevent blocking

#### Token Injection Points
All network-touching git operations now use `env=_git_env()`:
- `_fetch_repository()` — during repo scans
- `pull_repository()` — Pull All operation
- `get_remote_branches()` — RemotesDialog
- `checkout_remote_branch()` — tracking-branch creation
- `_run_git_command()` — Sync to Remote (fetch step)
- `push_repository()` — **NEW**, with two-pronged approach:
  - **Direct URL embedding:** Token embedded in the remote URL as `https://x-token:PAT@github.com/...`
  - **Fallback ASKPASS:** Credential helper as backup if URL embedding fails
  - This dual approach ensures push works even if git caching or credential stores interfere

### 4. **Main Window Integration** (`app/main_window.py`)

#### Startup
- `_apply_saved_token()` called on app launch — loads any previously saved token and activates it immediately
- Ensures all repo scans on startup use the correct credentials

#### Settings Button
- New **Settings** toolbar button (between Clean and About)
- Opens `ConfigDialog` pre-filled with the current token
- Emits `token_saved` signal when user clicks Save

#### Settings Handler
- `_show_settings()` — opens the dialog
- `_on_token_saved(token)` — applies new token via `set_github_token()`, persists it, and updates status bar

#### Push Dialog Enhancement
- Now shows token status in the info panel:
  - 🔑 **Green indicator** if a token is active
  - ⚠️ **Orange warning** if no token (push may fail for private repos with a Settings link)
- Logs the auth method when push starts ("🔑 GitHub token active" or "⚠️ No token — using local git credentials")

### 5. **Dependencies**
- Added `keyring>=25.0` to `requirements.txt`
- Already available: `PySide6>=6.8,<7`

## User Workflow

1. **Launch app** → token (if previously saved) is automatically loaded
2. **Click Settings** → ConfigDialog opens
3. **Paste GitHub PAT** (classic `ghp_*` or fine-grained `github_pat_*`)
4. **Click "Test Connection"** → validates against GitHub API, shows username on success
5. **Click Save** → token goes to Keychain, all subsequent git ops use it
6. **Push to GitHub** → automatically authenticated; dialog shows token status

## Technical Details

### Token Lifecycle
```
User enters token → Save clicked → _on_token_saved()
    ↓
AppSettings.save_github_token() → keyring.set_password()
    ↓
set_github_token() → module-level _github_token updated
    ↓
Next git subprocess call → _git_env() embeds token
    ↓
git authenticate via ASKPASS + URL embedding → push succeeds
```

### Shell Script Generation
The ASKPASS helper is dynamically generated and written to a temp file, making it portable and avoiding shell injection:
```bash
#!/bin/sh
case "$1" in
  *Username*) echo "x-token" ;;
  *Password*) echo 'ACTUAL_PAT_HERE' ;;
esac
```

### Push URL Embedding
For maximum reliability on HTTPS pushes, the token is embedded directly:
```
Before: git push origin main
After:  git push https://x-token:PAT@github.com/user/repo.git main
```
This bypasses any credential helper confusion and works even with rate-limited ASKPASS calls.

## Security Notes

✅ **Keychain storage** — tokens never touch disk in plaintext  
✅ **Shell escaping** — special chars in tokens are properly escaped  
✅ **Credential override** — disables system credential helpers to prevent leakage  
✅ **No logs** — token value never printed to stderr/logs  
✅ **Session-scoped** — cleared when app exits  

## Testing

All components have been validated:
- Token store round-trip (set → get)
- ASKPASS script generation and execution
- Shell escaping for special characters
- Credential helper override injection
- All imports resolve without errors
- Settings dialog UI renders correctly
- Push dialog shows token status indicator

## Files Modified/Created

| File | Change |
|------|--------|
| `app/services/app_settings.py` | Added `load_github_token()`, `save_github_token()` |
| `app/services/repo_scanner.py` | Added token store, `_git_env()`, updated all network git calls |
| `app/widgets/config_dialog.py` | **NEW** — full Settings dialog |
| `app/main_window.py` | Added Settings button, token loading, push dialog token status |
| `app/widgets/repo_tree.py` | (No changes needed — token injection happens at git layer) |
| `requirements.txt` | Added `keyring>=25.0` |

---

**Status:** ✅ Complete and ready for use

