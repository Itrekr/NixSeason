{ pkgs, lib, config, hyprimateSrc, ... }:
let
  hyprimateRecipe = import "${hyprimateSrc}/flake.nix";
  hyprimate = (hyprimateRecipe.outputs {
    hyprland.packages.x86_64-linux.hyprland = pkgs.hyprland;
    nixpkgs = pkgs.path;
  }).packages.x86_64-linux.hyprimate;
  python = pkgs.python3.withPackages (ps: with ps; [ astral ephem ]);
  palette = pkgs.writeShellApplication {
    name = "seasonal-palette";
    runtimeInputs = [ pkgs.hyprland pkgs.procps pkgs.mako pkgs.dconf ];
    text = ''
      export TZDIR="${pkgs.tzdata}/share/zoneinfo"
      ${lib.optionalString config.seasonal.hyprimate.enable ''export SEASONAL_HYPRIMATE="${hyprimate}/lib/hyprimate.so"''}
      export SEASONAL_MOTION_SOURCE="${./seasonal-motion}"
      export SEASONAL_CURSOR_SOURCE="${pkgs.adwaita-icon-theme}/share/icons/Adwaita/cursors"
      exec ${python}/bin/python ${./seasonal-palette.py} ${../packages/seasonal-wallpaper/upstream/runtime} ${../packages/seasonal-wallpaper/upstream/themes} "''${1:-apply}"
    '';
  };
  motionCommand = pkgs.writeShellScriptBin "seasonal-motion" ''
    if [ "$#" -eq 0 ]; then
      base="''${XDG_STATE_HOME:-$HOME/.local/state}/seasonal-nixos"
      printf 'Active: '; cat "$base/motion-profile" 2>/dev/null || true
      printf 'Override: '; cat "$base/motion-override" 2>/dev/null || echo auto
      exit 0
    fi
    case "$1" in
      spring|summer|autumn|winter|neutral|off|auto) ;;
      *) echo 'Usage: seasonal-motion [spring|summer|autumn|winter|neutral|off|auto]' >&2; exit 2 ;;
    esac
    ${palette}/bin/seasonal-palette "motion-$1" || exit 1
    systemctl --user start seasonal-palette.service
  '';
  omafoxHost = pkgs.writeShellScriptBin "seasonal-omafox-host" ''
    exec ${pkgs.python3}/bin/python3 ${./seasonal-omafox.py} ${../packages/seasonal-wallpaper/upstream/themes} "$@"
  '';
  omafoxManifest = builtins.toJSON {
    name = "org.omarchy.omafox";
    description = "Local seasonal NixOS palette for the signed Omafox extension";
    path = "${omafoxHost}/bin/seasonal-omafox-host";
    type = "stdio";
    allowed_extensions = [ "@omafox" ];
  };
  effectsCommand = pkgs.writeShellScriptBin "seasonal-effects" ''
    base="''${XDG_STATE_HOME:-$HOME/.local/state}/seasonal-nixos"
    case "''${1:-status}" in
      status)
        if [ -f "$base/effects-enabled" ]; then echo "Requested: Hyprimate"; else echo "Requested: native"; fi
        printf 'Applied: '; cat "$base/effects-status" 2>/dev/null || echo not-yet-applied
        if [ -f "$base/effects-load-pending" ]; then echo "A prior plugin load failed or was interrupted. Run seasonal-effects on to retry."; fi
        ${pkgs.hyprland}/bin/hyprctl -i 0 plugin list || true
        ;;
      on|off|refresh)
        if [ "$1" = on ] && [ "${if config.seasonal.hyprimate.enable then "yes" else "no"}" = no ]; then
          echo "Hyprimate was not built. Enable seasonal.hyprimate.enable in Home Manager first." >&2
          exit 1
        fi
        ${palette}/bin/seasonal-palette "effects-$1" || exit 1
        systemctl --user start --no-block seasonal-palette.service
        ;;
      *) echo 'Usage: seasonal-effects [status|on|off|refresh]' >&2; exit 2 ;;
    esac
  '';
  wrap = name: bin: arg: file: pkgs.writeShellScriptBin name ''
    ${palette}/bin/seasonal-palette prepare || exit 1
    exec ${bin} ${arg} "''${XDG_STATE_HOME:-$HOME/.local/state}/seasonal-nixos/${file}" "$@"
  '';
  start = pkgs.writeShellScriptBin "seasonal-session-start" ''
    systemctl --user import-environment WAYLAND_DISPLAY HYPRLAND_INSTANCE_SIGNATURE
    systemctl --user restart seasonal-palette.timer
    seasonal-start
  '';
in {
  # Install an explicit XCursor and icon theme, not the compositor fallback.
  home.pointerCursor = {
    enable = true;
    package = pkgs.adwaita-icon-theme;
    name = "Adwaita";
    size = 24;
    x11.enable = true;
  };
  # The application launcher must start the same wrapper as SUPER+Return.
  xdg.desktopEntries.foot = {
    name = "Foot";
    genericName = "Terminal";
    exec = "seasonal-foot";
    icon = "foot";
    terminal = false;
    categories = [ "System" "TerminalEmulator" ];
  };
  # Firefox may look in either the legacy or the XDG native-host directory.
  home.file.".mozilla/native-messaging-hosts/org.omarchy.omafox.json".text = omafoxManifest;
  xdg.configFile."mozilla/native-messaging-hosts/org.omarchy.omafox.json".text = omafoxManifest;
  xdg.configFile."hypr/seasonal-motion".source = ./seasonal-motion;
  home.packages = [
    effectsCommand
    motionCommand
    omafoxHost
    pkgs.adwaita-icon-theme
    pkgs.gnome-themes-extra
    pkgs.dconf
    palette start
    (wrap "seasonal-waybar" "${pkgs.waybar}/bin/waybar" "-s" "waybar.css")
    (wrap "seasonal-foot" "${pkgs.foot}/bin/foot" "-c" "foot.ini")
    (wrap "seasonal-fuzzel" "${pkgs.fuzzel}/bin/fuzzel" "--config" "fuzzel.ini")
    (wrap "seasonal-mako" "${pkgs.mako}/bin/mako" "-c" "mako.conf")
  ];
  systemd.user.services.seasonal-palette = {
    Unit.Description = "Apply original astronomical seasonal palette";
    Service = {
      Type = "oneshot";
      ExecStart = "${palette}/bin/seasonal-palette apply";
    };
  };
  systemd.user.timers.seasonal-palette = {
    Unit.Description = "Check seasonal palette every minute";
    Timer = {
      OnActiveSec = "2s";
      OnUnitActiveSec = "60s";
      AccuracySec = "1s";
    };
  };
}
