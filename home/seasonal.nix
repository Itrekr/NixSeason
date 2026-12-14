{ pkgs, ... }:

let
  seasonal = import ../packages/seasonal-wallpaper {
    inherit pkgs;
  };

  start = pkgs.writeShellScriptBin "seasonal-start" ''
    if [ -z "$WAYLAND_DISPLAY" ]; then
      echo "Run seasonal-start inside your graphical session."
      exit 1
    fi

    systemctl --user import-environment WAYLAND_DISPLAY
    systemctl --user start seasonal-backend.service
    systemctl --user restart seasonal-renderer.service
  '';

  stop = pkgs.writeShellScriptBin "seasonal-stop" ''
    systemctl --user stop \
      seasonal-renderer.service \
      seasonal-backend.service
  '';

  status = pkgs.writeShellScriptBin "seasonal-status" ''
    systemctl --user status \
      seasonal-backend.service \
      seasonal-renderer.service --no-pager

    echo
    echo "=== ASTRONOMY ==="

    ${pkgs.curl}/bin/curl -fsS \
      http://127.0.0.1:8767/api/ambient |
      ${pkgs.jq}/bin/jq

    echo
    echo "=== WEATHER ==="

    ${pkgs.curl}/bin/curl -fsS \
      http://127.0.0.1:8767/api/weather |
      ${pkgs.jq}/bin/jq
  '';

  waitForBackend = pkgs.writeShellScript "seasonal-wait" ''
    for ((i=0; i<30; i++)); do
      if ${pkgs.curl}/bin/curl -fsS --max-time 2 \
        http://127.0.0.1:8767/api/version |
        ${pkgs.jq}/bin/jq -e \
          '.version == "2026.11.12.3"' >/dev/null; then
        exit 0
      fi

      sleep 1
    done

    echo "Seasonal backend did not become available."
    exit 1
  '';
in
{
  home.packages = [
    seasonal
    start
    stop
    status
  ];

  systemd.user.services.seasonal-backend = {
    Unit.Description = "Seasonal weather and astronomy backend";

    Service = {
      ExecStart = "${seasonal}/bin/seasonal-backend";
      Restart = "on-failure";
      RestartSec = 5;
      UMask = "0077";
    };
  };

  systemd.user.services.seasonal-renderer = {
    Unit = {
      Description = "Seasonal animated Wayland wallpaper";
      After = [ "seasonal-backend.service" ];
      Requires = [ "seasonal-backend.service" ];
    };

    Service = {
      ExecStartPre = "${waitForBackend}";
      ExecStart = "${seasonal}/bin/seasonal-renderer";
      Restart = "no";
      UMask = "0077";
    };
  };
}
