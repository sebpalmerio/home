#!/bin/bash
set -euo pipefail

REPO_URL="${HOME_REPO_URL:-https://github.com/sebpalmerio/home.git}"
REPO_BRANCH="${HOME_REPO_BRANCH:-main}"
REPO_DIR="${HOME_REPO_DIR:-$HOME/workplace/home}"
BACKUP="${HOME_INSTALL_BACKUP:-1}"
OS_NAME="$(uname -s)"

log() {
  printf '==> %s\n' "$*"
}

warn() {
  printf 'warning: %s\n' "$*" >&2
}

have() {
  command -v "$1" >/dev/null 2>&1
}

as_root() {
  if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
    "$@"
  elif have sudo; then
    sudo "$@"
  else
    printf 'Need root privileges for: %s\n' "$*" >&2
    exit 1
  fi
}

brew_shellenv() {
  if [[ -x /opt/homebrew/bin/brew ]]; then
    /opt/homebrew/bin/brew shellenv
  elif [[ -x /usr/local/bin/brew ]]; then
    /usr/local/bin/brew shellenv
  elif have brew; then
    brew shellenv
  fi
}

install_homebrew() {
  local env
  env="$(brew_shellenv || true)"
  if [[ -n "$env" ]]; then
    eval "$env"
  fi

  if have brew; then
    return
  fi

  log "Installing Homebrew"
  NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  eval "$(brew_shellenv)"
}

install_apt_packages() {
  log "Installing Linux packages with apt"
  as_root apt-get update
  as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y \
    bash build-essential ca-certificates curl git gzip jq less nodejs npm openssh-client \
    pkg-config python3 python3-pip python3-venv tar tmux unzip zsh golang-go
}

install_dnf_packages() {
  log "Installing Linux packages with dnf"
  as_root dnf install -y \
    bash ca-certificates curl gcc gcc-c++ git gzip jq less make \
    openssh-clients pkgconf-pkg-config python3 python3-pip tar tmux unzip zsh golang
  as_root dnf install -y nodejs22 nodejs22-npm || as_root dnf install -y nodejs npm || warn "Failed to install Node.js/npm with dnf"
}

install_yum_packages() {
  log "Installing Linux packages with yum"
  as_root yum install -y \
    bash ca-certificates curl gcc gcc-c++ git gzip jq less make nodejs npm \
    openssh-clients pkgconfig python3 python3-pip tar tmux unzip zsh golang
}

install_macos_prereqs() {
  install_homebrew
  if ! have git; then
    log "Installing git"
    brew install git
  fi
}

install_linux_prereqs() {
  if have apt-get; then
    install_apt_packages
  elif have dnf; then
    install_dnf_packages
  elif have yum; then
    install_yum_packages
  else
    printf 'Unsupported Linux package manager. Install git, curl, zsh, tmux, node/npm, Go, Python, jq, unzip, and rerun.\n' >&2
    exit 1
  fi
}

install_platform_prereqs() {
  case "$OS_NAME" in
    Darwin) install_macos_prereqs ;;
    Linux) install_linux_prereqs ;;
    *) printf 'Unsupported OS: %s\n' "$OS_NAME" >&2; exit 1 ;;
  esac
}

resolve_repo_dir() {
  local script_path="${BASH_SOURCE[0]:-}"
  if [[ -n "$script_path" && -f "$script_path" ]]; then
    local candidate
    candidate="$(cd "$(dirname "$script_path")/.." && pwd)"
    if [[ -f "$candidate/Brewfile" && -f "$candidate/README.md" ]]; then
      REPO_DIR="$candidate"
      return
    fi
  fi

  if [[ -d "$REPO_DIR/.git" ]]; then
    log "Updating $REPO_DIR"
    git -C "$REPO_DIR" fetch origin "$REPO_BRANCH"
    git -C "$REPO_DIR" checkout "$REPO_BRANCH"
    git -C "$REPO_DIR" pull --ff-only origin "$REPO_BRANCH"
    return
  fi

  if [[ -e "$REPO_DIR" ]]; then
    if [[ -n "$(find "$REPO_DIR" -mindepth 1 -maxdepth 1 2>/dev/null)" ]]; then
      printf 'Refusing to clone into non-empty directory: %s\n' "$REPO_DIR" >&2
      printf 'Set HOME_REPO_DIR to another path or clear that directory.\n' >&2
      exit 1
    fi
  fi

  log "Cloning $REPO_URL into $REPO_DIR"
  mkdir -p "$(dirname "$REPO_DIR")"
  git clone --branch "$REPO_BRANCH" "$REPO_URL" "$REPO_DIR"
}

backup_existing() {
  local dest="$1"
  [[ "$BACKUP" == "1" ]] || return 0
  [[ -e "$dest" || -L "$dest" ]] || return 0

  local stamp backup
  stamp="$(date +%Y%m%d%H%M%S)"
  backup="$dest.bak.$stamp"
  log "Backing up $dest to $backup"
  mv "$dest" "$backup"
}

install_file() {
  local src="$1"
  local dest="$2"
  mkdir -p "$(dirname "$dest")"

  if [[ -f "$dest" ]] && cmp -s "$src" "$dest"; then
    return
  fi

  backup_existing "$dest"
  cp "$src" "$dest"
}

replace_dir_contents() {
  local src_dir="$1"
  local dest_dir="$2"
  if [[ -d "$dest_dir" ]] && diff -qr "$src_dir" "$dest_dir" >/dev/null 2>&1; then
    return
  fi

  backup_existing "$dest_dir"
  mkdir -p "$dest_dir"
  rm -rf "$dest_dir"/*
  rm -rf "$dest_dir"/.[!.]* "$dest_dir"/..?* 2>/dev/null || true
  cp -R "$src_dir"/. "$dest_dir"/
}

install_zsh_plugins() {
  local manifest="$REPO_DIR/.zsh-plugins.txt"
  local plugins_dir="$HOME/.zsh/plugins"
  mkdir -p "$plugins_dir"

  while read -r name url ref; do
    [[ -n "${name:-}" ]] || continue
    [[ "$name" == \#* ]] && continue

    local dest="$plugins_dir/$name"
    if [[ -d "$dest/.git" ]]; then
      log "Updating zsh plugin $name"
      git -C "$dest" fetch --tags origin
    else
      log "Installing zsh plugin $name"
      rm -rf "$dest"
      git clone "$url" "$dest"
      git -C "$dest" fetch --tags origin
    fi

    git -C "$dest" checkout "$ref"
  done < "$manifest"
}

install_vscode_extensions() {
  if ! have code; then
    warn "VS Code CLI 'code' not found; skipping extension install"
    return
  fi

  while read -r extension; do
    [[ -n "${extension:-}" ]] || continue
    [[ "$extension" == \#* ]] && continue
    log "Installing VS Code extension $extension"
    if ! code --install-extension "$extension" --force; then
      warn "Failed to install VS Code extension: $extension"
    fi
  done < "$REPO_DIR/.vscode-extensions.txt"
}

install_macos_bundle() {
  log "Installing Homebrew bundle"
  brew bundle --file "$REPO_DIR/Brewfile"
}

install_starship_linux() {
  if have starship; then
    return
  fi

  log "Installing starship"
  mkdir -p "$HOME/.local/bin"
  curl -fsSL https://starship.rs/install.sh | sh -s -- -y -b "$HOME/.local/bin"
}

install_kubectl_linux() {
  if have kubectl; then
    return
  fi

  log "Installing kubectl"
  mkdir -p "$HOME/.local/bin"
  local arch
  case "$(uname -m)" in
    x86_64|amd64) arch="amd64" ;;
    arm64|aarch64) arch="arm64" ;;
    *) warn "Unsupported kubectl architecture: $(uname -m)"; return ;;
  esac
  local version
  version="$(curl -fsSL https://dl.k8s.io/release/stable.txt)"
  curl -fsSL "https://dl.k8s.io/release/${version}/bin/linux/${arch}/kubectl" -o "$HOME/.local/bin/kubectl"
  chmod +x "$HOME/.local/bin/kubectl"
}

install_gh_linux() {
  if have gh; then
    return
  fi

  log "Installing GitHub CLI"
  mkdir -p "$HOME/.local/bin"
  local arch
  case "$(uname -m)" in
    x86_64|amd64) arch="amd64" ;;
    arm64|aarch64) arch="arm64" ;;
    *) warn "Unsupported gh architecture: $(uname -m)"; return ;;
  esac

  local tag version tmp
  tag="$(curl -fsSL https://api.github.com/repos/cli/cli/releases/latest | jq -r .tag_name)"
  version="${tag#v}"
  tmp="$(mktemp -d)"
  curl -fsSL "https://github.com/cli/cli/releases/download/${tag}/gh_${version}_linux_${arch}.tar.gz" -o "$tmp/gh.tar.gz"
  tar -xzf "$tmp/gh.tar.gz" -C "$tmp"
  cp "$tmp/gh_${version}_linux_${arch}/bin/gh" "$HOME/.local/bin/gh"
  chmod +x "$HOME/.local/bin/gh"
  rm -rf "$tmp"
}

install_awscli_linux() {
  if have aws && aws --version >/dev/null 2>&1; then
    return
  fi

  log "Installing AWS CLI from official zip"
  mkdir -p "$HOME/.local/bin"

  local arch tmp url install_args
  case "$(uname -m)" in
    x86_64|amd64) arch="x86_64" ;;
    arm64|aarch64) arch="aarch64" ;;
    *) warn "Unsupported AWS CLI architecture: $(uname -m)"; return ;;
  esac

  if ! have unzip; then
    warn "unzip not found; skipping AWS CLI zip install"
    return
  fi

  tmp="$(mktemp -d)"
  url="https://awscli.amazonaws.com/awscli-exe-linux-${arch}.zip"
  curl -fsSL "$url" -o "$tmp/awscliv2.zip"
  unzip -q "$tmp/awscliv2.zip" -d "$tmp"

  install_args=(-i "$HOME/.local/aws-cli" -b "$HOME/.local/bin")
  if [[ -x "$HOME/.local/aws-cli/v2/current/bin/aws" || -e "$HOME/.local/bin/aws" ]]; then
    install_args+=(--update)
  fi

  if ! "$tmp/aws/install" "${install_args[@]}"; then
    warn "Failed to install AWS CLI from official zip"
  fi
  rm -rf "$tmp"
}

install_session_manager_plugin_linux() {
  if have session-manager-plugin; then
    return
  fi

  log "Installing AWS Session Manager plugin"
  local arch tmp package url
  case "$(uname -m)" in
    x86_64|amd64) arch="64bit" ;;
    arm64|aarch64) arch="arm64" ;;
    *) warn "Unsupported Session Manager plugin architecture: $(uname -m)"; return ;;
  esac

  tmp="$(mktemp -d)"
  if have dpkg; then
    package="$tmp/session-manager-plugin.deb"
    url="https://s3.amazonaws.com/session-manager-downloads/plugin/latest/ubuntu_${arch}/session-manager-plugin.deb"
    curl -fsSL "$url" -o "$package"
    as_root dpkg -i "$package" || warn "Failed to install Session Manager plugin deb"
  elif have rpm; then
    package="$tmp/session-manager-plugin.rpm"
    url="https://s3.amazonaws.com/session-manager-downloads/plugin/latest/linux_${arch}/session-manager-plugin.rpm"
    curl -fsSL "$url" -o "$package"
    if have dnf; then
      as_root dnf install -y "$package" || warn "Failed to install Session Manager plugin rpm"
    elif have yum; then
      as_root yum install -y "$package" || warn "Failed to install Session Manager plugin rpm"
    else
      as_root rpm -U "$package" || warn "Failed to install Session Manager plugin rpm"
    fi
  else
    warn "No dpkg or rpm found; skipping Session Manager plugin"
  fi
  rm -rf "$tmp"
}

install_awscurl_linux() {
  if have awscurl; then
    return
  fi

  if ! have python3; then
    warn "python3 not found; skipping awscurl"
    return
  fi

  log "Installing awscurl"
  if python3 -m pip install --user --upgrade awscurl; then
    return
  fi

  local venv="$HOME/.local/venvs/awscurl"
  mkdir -p "$HOME/.local/bin" "$(dirname "$venv")"
  if python3 -m venv "$venv" && "$venv/bin/python" -m pip install --upgrade pip awscurl; then
    ln -sf "$venv/bin/awscurl" "$HOME/.local/bin/awscurl"
  else
    warn "Failed to install awscurl with pip or venv"
  fi
}

install_npm_globals() {
  if ! have npm; then
    warn "npm not found; skipping npm global tools"
    return
  fi

  log "Installing npm global tools"
  local npm_prefix="$HOME/.local/npm"
  mkdir -p "$npm_prefix"
  npm config set prefix "$npm_prefix"
  export PATH="$npm_prefix/bin:$PATH"
  if ! npm install -g corepack @anthropic-ai/claude-code; then
    warn "Failed to install one or more npm global tools"
  fi
}

install_go_tools() {
  if ! have go; then
    warn "go not found; skipping Go tools"
    return
  fi

  log "Installing Go tools"
  local tools=(
    github.com/go-delve/delve/cmd/dlv@latest
    github.com/ellistarn/inquisitor@latest
    mvdan.cc/gofumpt@latest
    golang.org/x/tools/cmd/goimports@latest
    github.com/golangci/golangci-lint/v2/cmd/golangci-lint@latest
    github.com/haya14busa/goplay/cmd/goplay@latest
    golang.org/x/tools/gopls@latest
    github.com/cweill/gotests/gotests@latest
    gotest.tools/gotestsum@latest
    golang.org/x/vuln/cmd/govulncheck@latest
    github.com/josharian/impl@latest
    go.uber.org/mock/mockgen@latest
    honnef.co/go/tools/cmd/staticcheck@latest
  )

  local tool
  for tool in "${tools[@]}"; do
    if ! env -u GOROOT GOTOOLCHAIN=auto go install "$tool"; then
      warn "Failed to install Go tool: $tool"
    fi
  done
}

install_linux_cli_tools() {
  install_starship_linux
  install_kubectl_linux
  install_gh_linux
  install_awscli_linux
  install_session_manager_plugin_linux
  install_awscurl_linux
  install_npm_globals
  install_go_tools
}

install_platform_tools_after_clone() {
  case "$OS_NAME" in
    Darwin) install_macos_bundle ;;
    Linux) install_linux_cli_tools ;;
  esac
}

install_configs() {

  log "Installing dotfiles"
  install_file "$REPO_DIR/.zprofile" "$HOME/.zprofile"
  install_file "$REPO_DIR/.zshrc" "$HOME/.zshrc"
  install_file "$REPO_DIR/.gitconfig" "$HOME/.gitconfig"
  install_file "$REPO_DIR/.gitignore.global" "$HOME/.gitignore.global"
  install_file "$REPO_DIR/.tmux.conf" "$HOME/.tmux.conf"
  install_file "$REPO_DIR/.kubectl.aliases" "$HOME/.kubectl.aliases"
  install_file "$REPO_DIR/.amazon.aliases" "$HOME/.amazon.aliases"
  install_file "$REPO_DIR/.amazon.env" "$HOME/.amazon.env"

  mkdir -p "$HOME/bin"
  install_file "$REPO_DIR/bin/install-home.sh" "$HOME/bin/install-home.sh"
  install_file "$REPO_DIR/bin/ada" "$HOME/bin/ada"
  install_file "$REPO_DIR/bin/aws" "$HOME/bin/aws"
  install_file "$REPO_DIR/bin/aws_account" "$HOME/bin/aws_account"
  install_file "$REPO_DIR/bin/assume_role" "$HOME/bin/assume_role"
  install_file "$REPO_DIR/bin/login.sh" "$HOME/bin/login.sh"
  chmod +x "$HOME/bin/install-home.sh" "$HOME/bin/ada" "$HOME/bin/aws" "$HOME/bin/aws_account" "$HOME/bin/assume_role" "$HOME/bin/login.sh"
  replace_dir_contents "$REPO_DIR/bin/setup" "$HOME/bin/setup"

  install_file "$REPO_DIR/.aws/config" "$HOME/.aws/config"
  install_file "$REPO_DIR/.config/starship.toml" "$HOME/.config/starship.toml"
  install_file "$REPO_DIR/.config/ghostty/config" "$HOME/.config/ghostty/config"
  install_file "$REPO_DIR/.config/gh/config.yml" "$HOME/.config/gh/config.yml"

  if [[ "$OS_NAME" == "Darwin" ]]; then
    mkdir -p "$HOME/Library/Application Support/Code/User"
    install_file "$REPO_DIR/.config/Code/User/settings.json" "$HOME/Library/Application Support/Code/User/settings.json"
    install_file "$REPO_DIR/.config/Code/User/keybindings.json" "$HOME/Library/Application Support/Code/User/keybindings.json"
  else
    mkdir -p "$HOME/.config/Code/User"
    install_file "$REPO_DIR/.config/Code/User/settings.json" "$HOME/.config/Code/User/settings.json"
    install_file "$REPO_DIR/.config/Code/User/keybindings.json" "$HOME/.config/Code/User/keybindings.json"
  fi

  install_file "$REPO_DIR/.codex/config.toml" "$HOME/.codex/config.toml"
  install_file "$REPO_DIR/.claude/.mcp.json" "$HOME/.claude/.mcp.json"
  install_file "$REPO_DIR/.claude/CLAUDE.md" "$HOME/.claude/CLAUDE.md"
  install_file "$REPO_DIR/.claude/settings.json" "$HOME/.claude/settings.json"
  install_file "$REPO_DIR/.claude/statusline.sh" "$HOME/.claude/statusline.sh"
  chmod +x "$HOME/.claude/statusline.sh"

  replace_dir_contents "$REPO_DIR/.agents/skills" "$HOME/.agents/skills"
  replace_dir_contents "$REPO_DIR/.agents/skills" "$HOME/.codex/skills"
  replace_dir_contents "$REPO_DIR/.agents/skills" "$HOME/.claude/skills"
}

main() {
  install_platform_prereqs
  resolve_repo_dir
  install_platform_tools_after_clone
  install_configs
  install_zsh_plugins
  install_vscode_extensions

  log "Install complete"
  printf '\nRestart your shell and log in to the tools you use.\n'
}

main "$@"
