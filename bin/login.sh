#!/bin/bash
set -uo pipefail

COOKIE_FILE="$HOME/.midway/cookie"
SSH_CERT="$HOME/.ssh/id_ecdsa-cert.pub"
MIDWAY_URL="${MIDWAY_URL:-https://midway-auth.amazon.com/}"
HOST="${DEV_DESKTOP_HOST:-}"

cookie_valid() {
  [[ -f "$COOKIE_FILE" ]] || return 1
  local code
  code="$(curl -s -o /dev/null -w '%{http_code}' --connect-timeout 2 --max-time 5 --cookie "$COOKIE_FILE" "$MIDWAY_URL" 2>/dev/null)"
  case "$code" in
    200) return 0 ;;
    000) printf 'Cannot reach midway-auth; check network/VPN.\n' >&2; return 1 ;;
    *) return 1 ;;
  esac
}

ssh_cert_valid() {
  [[ -f "$SSH_CERT" ]] || return 1
  local end exp_epoch now_epoch
  end="$(ssh-keygen -L -f "$SSH_CERT" 2>/dev/null | sed -n 's/.*Valid:.*to \(.*\)/\1/p')"
  [[ -n "$end" ]] || return 1

  if [[ "$(uname -s)" == "Darwin" ]]; then
    exp_epoch="$(date -j -f "%Y-%m-%dT%H:%M:%S" "$end" +%s 2>/dev/null)"
  else
    exp_epoch="$(date -d "$end" +%s 2>/dev/null)"
  fi
  now_epoch="$(date +%s)"
  [[ -n "$exp_epoch" && "$exp_epoch" =~ ^[0-9]+$ && "$now_epoch" -lt "$exp_epoch" ]]
}

sync_credentials() {
  [[ -n "$HOST" ]] || return 0
  local status=0
  local file dest
  for file in "$COOKIE_FILE" "$SSH_CERT"; do
    [[ -f "$file" ]] || continue
    dest="~/${file#"$HOME"/}"
    if scp -q -o ConnectTimeout=5 "$file" "$HOST:$dest" 2>/dev/null; then
      printf 'Synced %s to %s\n' "$(basename "$file")" "$HOST"
    else
      printf 'Failed to sync %s to %s\n' "$(basename "$file")" "$HOST" >&2
      status=1
    fi
  done
  return "$status"
}

do_refresh() {
  if ! command -v mwinit >/dev/null 2>&1; then
    printf 'login.sh: mwinit is not in PATH\n' >&2
    return 1
  fi

  printf 'Refreshing mwinit...\n'
  if ! mwinit -f; then
    printf 'mwinit failed; removing cookie so the next attempt starts clean.\n' >&2
    rm -f "$COOKIE_FILE"
    return 1
  fi
  sync_credentials
}

if [[ "${1:-}" == "--check" ]]; then
  if ! cookie_valid || ! ssh_cert_valid; then
    if [[ -t 0 ]]; then
      do_refresh
    else
      cookie_valid || printf 'Midway cookie is invalid or missing. Run login.sh to refresh.\n' >&2
      ssh_cert_valid || printf 'SSH certificate is expired or missing. Run login.sh to refresh.\n' >&2
    fi
  fi
else
  do_refresh || exit 1
fi
