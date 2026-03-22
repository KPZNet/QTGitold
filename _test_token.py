import os, stat, subprocess
from app.services.repo_scanner import set_github_token, _git_env

# No token → None
set_github_token("")
assert _git_env() is None, "Expected None with no token"

# Token set → proper env
set_github_token("ghp_TESTTOKEN123abc")
env = _git_env()
assert env is not None
assert env["GIT_TERMINAL_PROMPT"] == "0"
askpass = env["GIT_ASKPASS"]
assert os.path.exists(askpass), "askpass script missing"
assert bool(os.stat(askpass).st_mode & stat.S_IXUSR), "askpass not executable"

# askpass must answer username and password prompts correctly
r1 = subprocess.run([askpass, "Username for https://github.com:"], capture_output=True, text=True)
r2 = subprocess.run([askpass, "Password for https://x-token@github.com:"], capture_output=True, text=True)
assert r1.stdout.strip() == "x-token", f"username: {r1.stdout.strip()!r}"
assert r2.stdout.strip() == "ghp_TESTTOKEN123abc", f"password: {r2.stdout.strip()!r}"

# credential.helper override
assert env["GIT_CONFIG_COUNT"] == "1"
assert env["GIT_CONFIG_KEY_0"] == "credential.helper"
assert env["GIT_CONFIG_VALUE_0"] == ""

# Clearing token → None again
set_github_token("")
assert _git_env() is None

print("ALL TOKEN INJECTION TESTS PASSED")

