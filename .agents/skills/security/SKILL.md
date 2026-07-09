---
name: security
description: Security scan for secrets, config, auth, Go vulnerabilities, AWS best practices, and local environment safety. Use for home/dev-machine repos, dotfiles, install scripts, agent config, shell config, Go code, AWS/Kubernetes/GitHub/npm auth surfaces, IAM policies, or any change touching credentials, permissions, network access, user input, or execution paths.
---

# Security

Find practical security risks before handoff. Focus on leaks and unsafe local
machine setup, not broad theoretical threat modeling.

## Scope

Scan the changed files first. For home, dotfiles, bootstrap, agent, or
dev-machine repos, scan the whole repo because configuration files are the
product.

Include:
- secrets and tokens
- auth and credential lookup
- Go code that handles input, files, commands, network calls, auth, crypto, SQL,
  templates, concurrency, or AWS SDK clients
- shell startup files and install scripts
- AWS, IAM, Kubernetes, GitHub, npm, SSH, git, editor, and agent config
- PATH, aliases, functions, hooks, curl pipes, sudo use, and executable bits
- generated or copied config that may persist on a new machine

Exclude dependency caches, build output, vendor trees, and unrelated generated
artifacts unless the change modifies how they are produced.

## Rules

- Never print secret values. Report the file, key name or pattern, risk, and
  remediation.
- Treat private keys, session tokens, API keys, cookies, kubeconfigs, npm
  tokens, AWS credentials, Slack/Linear/Notion tokens, and encoded credentials
  as findings even if they appear in examples.
- Examples must be obviously fake: placeholders like `<token>` or
  `example.invalid`, not realistic-looking credentials.
- Prefer re-authentication, environment variables, OS keychains, credential
  helpers, or documented manual setup over copying secrets into the repo.
- For AWS, prefer IAM Identity Center, federation, IAM roles, and temporary
  credentials over long-term access keys.
- Do not add new security tooling unless the repo already uses it or the user
  asks for it.

## Scan

1. Identify sensitive surfaces:
   - `rg --hidden -n "token|secret|password|passwd|credential|private key|BEGIN .*PRIVATE|AKIA|ASIA|xox[baprs]-|npm_"`
   - `rg --hidden -n "aws|kube|kubectl|gh auth|npmrc|ssh|known_hosts|git-credential|keychain|sudo|curl .*\\|"`
   - `find . -type f \\( -name ".env*" -o -name "*.pem" -o -name "*.key" -o -name "*.kubeconfig" -o -name ".npmrc" \\) -print`
2. Inspect each hit before calling it a finding. Ignore false positives only
   when the value is clearly fake, redacted, or documentation-only.
3. If Go code exists, run available native checks from the module root:
   - `go test ./...`
   - `go test -race ./...` when concurrency changed or races would be security
     relevant
   - `go vet ./...`
   - `govulncheck ./...` when installed; if missing, report that it was not run
4. Review Go code for common vulnerability patterns:
   - SQL or command strings built with untrusted input instead of parameters or
     structured arguments
   - `exec.Command`, shell `-c`, scripts, or PATH lookup using user-controlled
     values
   - path traversal through archive extraction, upload/download paths, symlinks,
     `..`, absolute paths, or joins not constrained to an expected root
   - SSRF or unsafe callbacks from `http.Get`, `http.Client.Do`, webhooks, or
     AWS endpoints built from user input without an allowlist and timeout
   - authn/authz checks that trust caller-supplied headers, IDs, roles, account
     IDs, namespaces, or AWS account/profile context
   - secret leakage through errors, logs, panic output, telemetry, test
     fixtures, golden files, or CLI output
   - weak security crypto: `math/rand` for secrets, MD5/SHA-1 for integrity or
     signatures, custom crypto, or `tls.Config{InsecureSkipVerify: true}`
   - HTML generated with `text/template` or string concatenation instead of
     context-aware escaping
   - unbounded request bodies, archive sizes, goroutines, retries, or memory
     growth reachable from external input
   - file permissions that make credentials, kubeconfigs, SSH keys, or generated
     config group/world-readable
5. Check AWS-specific surfaces:
   - no committed `~/.aws/credentials`, static access keys, session tokens, SSO
     cache, credential-process output, or copied machine credentials
   - local setup uses re-authentication, IAM Identity Center, federation, roles,
     instance profiles, or other temporary credential paths
   - AWS SDK for Go uses `config.LoadDefaultConfig` or the standard provider
     chain instead of hardcoded/static credential providers
   - profiles, accounts, and regions are explicit for destructive or
     production-impacting commands
   - IAM policies avoid broad `Action: "*"`, `Resource: "*"`, wildcard
     `iam:PassRole`, public/cross-account trust, and default
     `AdministratorAccess` unless the file documents a narrow reason
   - secrets are stored in a secrets manager or external credential system, not
     plaintext config, env files, shell history, or install scripts
   - logging and diagnostics do not emit AWS credentials, account-sensitive
     resource identifiers, signed URLs, request bodies, or authorization headers
6. Check install and shell code for unsafe execution:
   - unpinned network install scripts
   - `curl | sh` without explanation and trusted source
   - PATH entries that put writable directories before system tools
   - aliases or functions that weaken auth, TLS, confirmation prompts, or
     namespace/profile safety
7. Check config portability:
   - no user-specific secret paths
   - no copied machine credentials
   - macOS and Linux paths are handled explicitly when both are supported
8. Check auth boundaries:
   - commands use explicit AWS profiles, kube contexts, or namespace guards
     where ambiguity can cause damage
   - setup docs ask the user to re-authenticate instead of restoring secret
     files from the repo

## Output

Report:
- required findings first, with file and line when possible
- false-positive notes only when they explain a risky-looking pattern
- commands run
- residual risk, especially files that could not be inspected or generated
  credentials that must be checked outside the repo

If no findings are found, say that explicitly and include the scan scope.
