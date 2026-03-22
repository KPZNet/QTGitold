# Multi-Token GitHub Authentication — User Guide

## Overview

QTGit now supports **multiple GitHub tokens**. You can store different tokens for different accounts (work, personal, GitHub bot accounts, etc.) and easily switch between them.

## Quick Start

### Adding Your First Token

1. **Click the Settings button** in the toolbar
2. **Enter a token name** (e.g., "work", "personal", "my-bot")
3. **Go to github.com/settings/tokens** and create a Personal Access Token
   - Select scopes: **repo** (read & write)
   - Or use fine-grained token with **Contents: Read and Write**
4. **Paste the token** into the Token field
5. **Click "Add Token"**
   - Token is saved to your Keychain
   - Automatically set as active
6. **Click Save** to close the dialog

### Adding More Tokens

1. **Click Settings**
2. **Repeat the steps above** with a different name
3. Multiple tokens can coexist
4. **Click Save**

### Switching Active Token

1. **Click Settings**
2. **Select a token** from the list
3. **Click "Set Active"** (green indicator shows which is active)
4. **Click Save**
5. All git operations now use the new token

### Testing a Token

1. **Click Settings**
2. **Select a token** from the list
3. **Click "Test Selected"**
4. Shows the GitHub account associated with the token
   - ✅ Green = valid token
   - ❌ Red = invalid or expired

### Deleting a Token

1. **Click Settings**
2. **Select a token** from the list
3. **Click Delete**
4. **Click Save** to confirm

## What the Token is Used For

When you have an active token, it's automatically used for:
- ✅ Scanning repositories (fetching remote info)
- ✅ Pulling from private repositories
- ✅ Pushing commits to GitHub
- ✅ Checking out remote branches
- ✅ All other git HTTPS operations

## Understanding the UI

### Token List
```
🔑 work: ghp_xxxxxx••••••••xxxxxx     ← Active (green badge)
   personal: ghp_yyyyyy••••••••yyyyyy
   github-bot: ghp_zzzzzz••••••••zzzzzz
```

- **🔑 icon** = currently active token
- **Name** = your custom label
- **Masked value** = first 4 + last 4 chars for security

### Status Messages
- ✅ Green = successful action
- ⚠️ Orange = warning (e.g., missing input)
- ❌ Red = error (invalid token, network problem, etc.)

## Common Scenarios

### Scenario 1: Work and Personal Accounts

```
Token 1: "work" (your-work-account)
Token 2: "personal" (your-personal-account)

Morning: Set "work" as active → push to work repos
Evening: Set "personal" as active → push to personal repos
```

### Scenario 2: Using a GitHub Bot Account

```
Token 1: "personal" (your account)
Token 2: "bot" (GitHub Actions bot token)

Testing: Use "personal"
CI/CD automation: Set "bot" as active
```

### Scenario 3: Multiple Team Accounts

```
Token 1: "team-a" (Team A org)
Token 2: "team-b" (Team B org)
Token 3: "personal" (personal account)

Switch between tokens as needed for different projects
```

## Push Dialog

When you push commits, the dialog shows which token will be used:

```
Repository: my-project
Branch: main
Remote: origin/main
🔑 Token active: work                    ← Shows active token name

Commit message: [your message here]
```

If no token is set, you'll see a warning:
```
⚠️ No GitHub token — push may fail for private repos.
   Configure in Settings.
```

## Token Requirements

**Required scopes:**
- `repo` — full control of private repositories (classic token)

**Or fine-grained token with:**
- `Contents: Read and Write` — minimum required
- Apply to specific repositories or all repositories

**Optional but useful:**
- `workflow` — if managing GitHub Actions
- `admin:org_hook` — if managing webhooks

## Security & Privacy

✅ **Tokens are encrypted** in your system Keychain  
✅ **Never displayed in plain text** in the UI (masked)  
✅ **Never logged** to files or console  
✅ **Never sent** anywhere except to GitHub  
✅ **Automatically cleared** when QTGit exits  
✅ **Show/Hide toggle** gives you control over visibility  

## Troubleshooting

### "Test Connection" fails

**Problem:** Red error message when testing a token

**Solutions:**
1. Verify the token is still valid at github.com/settings/tokens
2. Check your internet connection
3. Token may have expired — create a new one
4. Verify required scopes are set on the token

### Push fails with authentication error

**Problem:** Push shows authentication failure

**Solutions:**
1. Test the active token with "Test Selected"
2. Verify the repository uses HTTPS (not SSH)
   - Run: `cd /path/to/repo && git remote -v`
   - Should show `https://github.com/...`
3. Try a different token (may have fewer permissions)

### Token disappeared after restart

**Problem:** Saved tokens are gone

**Solutions:**
1. Tokens are stored in Keychain — check Keychain app
   - Open Keychain Access
   - Search for "QTGit"
   - Should show entries like "github_token_work"
2. If using older QTGit version, tokens may need migration
3. Clear cookies/cache and restart

### Switching tokens doesn't work

**Problem:** Changed active token but old one still used

**Solutions:**
1. Click "Set Active" (not just selecting the token)
2. Click "Save" to confirm changes
3. For git push specifically: the dialog shows which token will be used
4. Restart QTGit to reload tokens from Keychain

## Tips & Tricks

### Tip 1: Token Names
Use descriptive names that match your workflow:
- `github.com-john` — personal account
- `acme-corp` — work account
- `open-source` — for public projects
- `ci-bot` — automated CI/CD token

### Tip 2: Token Rotation
Regularly rotate tokens for security:
1. Create a new token with a new name
2. Set it as active
3. Test it works
4. Delete the old token

### Tip 3: Different Scopes per Token
Create tokens with minimal required scopes:
- Push-only token: just `repo`
- Read-only token: use fine-grained "Read-only" permission
- CI/CD token: only necessary scopes for automation

### Tip 4: Saving Multiple Org Tokens
If you work across multiple GitHub organizations:
```
token-org-a (Enterprise Org A account)
token-org-b (Enterprise Org B account)
token-personal (Personal account)
```

## Getting Help

### Where to Find Token Settings
- GitHub.com → Settings → Developer settings → Personal access tokens

### How to Check Current Active Token
1. Click Settings
2. Look for the 🔑 icon — that's the active token

### How to Verify a Token Works
1. Click Settings
2. Select the token
3. Click "Test Selected"
4. Shows the GitHub login associated with the token

## Advanced: Command Line Testing

If you want to manually test a token:

```bash
# Test with curl
curl -H "Authorization: Bearer YOUR_TOKEN" \
     https://api.github.com/user

# Test with git
GIT_TERMINAL_PROMPT=0 git ls-remote https://github.com/github/gitignore.git HEAD
```

---

**Need more help?** Check the GitHub Tokens documentation at github.com/settings/tokens

