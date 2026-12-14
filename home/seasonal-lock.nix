{ pkgs, lib, ... }:
let
  themes = ../packages/seasonal-wallpaper/upstream/themes;
  configs = pkgs.runCommand "seasonal-lock-configs" { nativeBuildInputs = [ pkgs.python3 ]; } ''
    python ${./seasonal-lock-configs.py} ${themes} "$out"
  '';
  locker = pkgs.writeShellScriptBin "seasonal-lock" ''
    state="''${XDG_STATE_HOME:-$HOME/.local/state}/seasonal-nixos/current-theme.json"
    theme=$(${pkgs.jq}/bin/jq -er '.theme' "$state" 2>/dev/null) || theme=seasonal-winter-night
    # Optional explicit palette for a real lock-screen test; no authentication bypass.
    if [ "$#" -gt 1 ]; then echo "Usage: seasonal-lock [seasonal-SEASON-PHASE]" >&2; exit 2; fi
    if [ "$#" -eq 1 ]; then theme="$1"; fi
    case "$theme" in
      seasonal-spring-dawn|seasonal-spring-day|seasonal-spring-dusk|seasonal-spring-night|seasonal-summer-dawn|seasonal-summer-day|seasonal-summer-dusk|seasonal-summer-night|seasonal-autumn-dawn|seasonal-autumn-day|seasonal-autumn-dusk|seasonal-autumn-night|seasonal-winter-dawn|seasonal-winter-day|seasonal-winter-dusk|seasonal-winter-night) ;;
      *) theme=seasonal-winter-night ;;
    esac
    # Keep Hyprlock's real authentication/session-lock protocol. No screenshot,
    # network requests, secret reads, grace period, or external password input.
    exec ${pkgs.hyprlock}/bin/hyprlock --no-fade-in --config "${configs}/$theme.conf"
  '';
in {
  home.packages = [ locker ];
  # A direct invocation of hyprlock still has a safe, immutable fallback.
  xdg.configFile."hypr/hyprlock.conf".source = lib.mkForce "${configs}/seasonal-winter-night.conf";
}
