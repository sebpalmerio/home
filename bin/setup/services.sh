#!/bin/bash
# Sync service configs from ~/.services to system locations.
# Linux: systemd units plus optional Caddy config.
# macOS: user LaunchAgents.

set -eu

SERVICES_DIR="$HOME/.services"
changed=false

marker_comment() {
  local style="$1"
  case "$style" in
    hash) echo "# Managed by ~/.services" ;;
    xml) echo "<!-- Managed by ~/.services -->" ;;
  esac
}

has_marker() {
  local file="$1" style="$2"
  head -1 "$file" | grep -q "$(marker_comment "$style")"
}

sync_systemd() {
  local src_dir="$SERVICES_DIR/systemd"
  local dest_dir="/etc/systemd/system"
  local marker
  marker=$(marker_comment hash)
  declare -a managed_services=()

  for src in "$src_dir"/*.service; do
    [[ -f "$src" ]] || continue
    local name dest content
    name=$(basename "$src")
    managed_services+=("$name")
    dest="$dest_dir/$name"
    content="$marker"$'\n'"$(cat "$src")"

    if [[ -f "$dest" ]] && [[ "$(cat "$dest")" == "$content" ]]; then
      echo "$name: unchanged"
    else
      echo "$name: updating"
      echo "$content" | sudo tee "$dest" > /dev/null
      changed=true
    fi
  done

  for dest in "$dest_dir"/*.service; do
    [[ -f "$dest" ]] || continue
    local name
    name=$(basename "$dest")
    has_marker "$dest" hash || continue
    [[ ${#managed_services[@]} -gt 0 ]] && printf '%s\n' "${managed_services[@]}" | grep -qx "$name" && continue
    echo "$name: removing (orphaned)"
    sudo systemctl stop "$name" 2>/dev/null || true
    sudo systemctl disable "$name" 2>/dev/null || true
    sudo rm "$dest"
    changed=true
  done

  local caddy_src="$src_dir/caddy"
  local caddy_dest="/etc/caddy"

  if [[ -d "$caddy_src" && -f "$caddy_src/Caddyfile" ]]; then
    local content
    content="$marker"$'\n'"$(cat "$caddy_src/Caddyfile")"
    if [[ -f "$caddy_dest/Caddyfile" ]] && [[ "$(cat "$caddy_dest/Caddyfile")" == "$content" ]]; then
      echo "Caddyfile: unchanged"
    else
      echo "Caddyfile: updating"
      echo "$content" | sudo tee "$caddy_dest/Caddyfile" > /dev/null
      changed=true
    fi
  fi

  [[ ${#managed_services[@]} -eq 0 ]] && return

  if [[ "$changed" == "true" ]]; then
    echo ""
    echo "Reloading systemd..."
    sudo systemctl daemon-reload
  fi

  for name in "${managed_services[@]}"; do
    if ! systemctl is-enabled "$name" &>/dev/null; then
      echo "Enabling $name"
      sudo systemctl enable "$name"
    fi

    if [[ "$changed" == "true" ]]; then
      echo "Restarting $name"
      sudo systemctl restart "$name"
    elif ! systemctl is-active "$name" &>/dev/null; then
      echo "Starting $name"
      sudo systemctl start "$name"
    fi
  done
}

sync_launchd() {
  local src_dir="$SERVICES_DIR/launchd"
  local dest_dir="$HOME/Library/LaunchAgents"
  local marker uid
  marker=$(marker_comment xml)
  uid=$(id -u)
  mkdir -p "$dest_dir"
  declare -a managed_plists=()

  for src in "$src_dir"/*.plist; do
    [[ -f "$src" ]] || continue
    local name dest label content
    name=$(basename "$src")
    managed_plists+=("$name")
    dest="$dest_dir/$name"
    label="${name%.plist}"
    content="$marker"$'\n'"$(cat "$src")"

    if [[ -f "$dest" ]] && [[ "$(cat "$dest")" == "$content" ]]; then
      echo "$label: unchanged"
    else
      echo "$label: updating"
      echo "$content" > "$dest"
      changed=true
      launchctl bootout "gui/$uid/$label" 2>/dev/null || true
      launchctl bootstrap "gui/$uid" "$dest"
    fi
  done

  for dest in "$dest_dir"/*.plist; do
    [[ -f "$dest" ]] || continue
    local name label
    name=$(basename "$dest")
    has_marker "$dest" xml || continue
    [[ ${#managed_plists[@]} -gt 0 ]] && printf '%s\n' "${managed_plists[@]}" | grep -qx "$name" && continue
    label="${name%.plist}"
    echo "$label: removing (orphaned)"
    launchctl bootout "gui/$uid/$label" 2>/dev/null || true
    rm "$dest"
    changed=true
  done

  for name in "${managed_plists[@]}"; do
    local label dest
    label="${name%.plist}"
    dest="$dest_dir/$name"
    if ! launchctl print "gui/$uid/$label" &>/dev/null; then
      echo "$label: loading"
      launchctl bootstrap "gui/$uid" "$dest"
    fi
  done
}

case "$(uname -s)" in
  Darwin) sync_launchd ;;
  Linux) sync_systemd ;;
  *) echo "Unsupported OS: $(uname -s)" >&2; exit 1 ;;
esac
