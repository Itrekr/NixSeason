{ pkgs, ... }:
let
  python = pkgs.python3;
  location = pkgs.writeShellScriptBin "seasonal-location" ''
    export SSL_CERT_FILE="${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt"
    ${python}/bin/python3 ${../packages/seasonal-wallpaper/upstream/runtime/location.py} "$@" || exit $?
    if [ "''${1:-}" = set ]; then
      systemctl --user try-restart seasonal-backend.service
      systemctl --user start seasonal-palette.service
    fi
  '';
  readwise = pkgs.writeShellScriptBin "seasonal-readwise" ''
    set -eu
    [ -t 0 ] || { echo "Use an interactive terminal." >&2; exit 1; }
    state="''${XDG_STATE_HOME:-$HOME/.local/state}/omarchy-seasonal"
    umask 077
    mkdir -p "$state"; chmod 700 "$state"
    read -rsp "Readwise API token: " token; echo
    [ "''${#token}" -ge 12 ] || { echo "No token saved." >&2; exit 1; }
    tmp=$(mktemp "$state/.readwise.XXXXXX")
    trap 'rm -f "$tmp"' EXIT
    printf '%s\n' "$token" > "$tmp"
    unset token
    mv -T "$tmp" "$state/readwise.token"
    systemctl --user try-restart seasonal-backend.service
  '';
in { home.packages = [ location readwise ]; }
