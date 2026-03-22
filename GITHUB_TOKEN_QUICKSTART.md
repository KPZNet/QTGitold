# Quick Start Guide — GitHub Token in QTGit

## Getting a GitHub Token

1. Go to GitHub.com → Settings → Developer settings → Personal access tokens → Tokens (classic)
2. Click "Generate new token (classic)"
3. Name: "QTGit"
4. Scopes: Check ✅ **repo** (Full control of private repositories)
5. Click "Generate token"
6. **Copy the token** (you won't see it again!)

**Alternative:** Use fine-grained personal access tokens with just "Contents: Read and Write" scope on specific repos.

## Using the Token in QTGit

1. **Launch QTGit**
2. Click **Settings** button in the toolbar
3. **Paste the token** into the "Token:" field
4. *(Optional)* Click **Test Connection** to verify it works
5. Click **Save**
6. The token is now stored in your system Keychain and will be used automatically

## What Happens Next

- ✅ All `git fetch` operations use your token (during scans)
- ✅ All `git pull` operations use your token (Pull All)
- ✅ All `git push` operations use your token (when you click Push on a branch)
- ✅ Checking out remote branches uses your token
- ✅ Private repositories now work seamlessly

## Clearing the Token

1. Click **Settings**
2. Click **Clear**
3. Click **Save**

The token will be removed from your Keychain and future git operations will use your local SSH keys or global git credentials.

## Troubleshooting

### "Test Connection" fails
- **Verify the token is valid** — go to GitHub Settings and make sure it hasn't expired
- **Check network** — make sure you can reach github.com
- **Check scopes** — token must have "repo" scope

### Push fails with authentication error
- **Re-verify your token** — click Settings → Test Connection
- **Check remote URL** — make sure the repository is set up with an HTTPS remote (not SSH)
  - Run in terminal: `cd /path/to/repo && git remote -v`
  - Should show `https://github.com/...`

### "No GitHub token configured" warning in Push dialog
- You haven't set a token yet, or cleared it. Click the Settings link in the warning or the Settings button to configure one.
- Push will still work if you have SSH keys set up or local git credentials.

## Security

- ✅ Tokens stored in **macOS Keychain** — encrypted and secure
- ✅ Never written to disk in plaintext
- ✅ Automatically cleared when the app exits
- ✅ Each git operation uses a fresh injection of the token via git's credential system

