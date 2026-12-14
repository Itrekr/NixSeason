{ pkgs, ... }:
let
  host = pkgs.writeShellScriptBin "seasonal-web-theme-host" ''
    exec ${pkgs.python3}/bin/python3 ${./seasonal-web-theme.py} ${../packages/seasonal-wallpaper/upstream/themes} ${./seasonal-omafox.py} "$@"
  '';
  manifest = builtins.toJSON {
    name = "com.omarchy.web_theme";
    description = "Read-only seasonal palette for Omarchy Web Theme";
    path = "${host}/bin/seasonal-web-theme-host";
    type = "stdio";
    allowed_extensions = [ "omarchy-web-theme@omarchy.dev" ];
  };
in {
  home.packages = [ host ];
  home.file.".mozilla/native-messaging-hosts/com.omarchy.web_theme.json".text = manifest;
  xdg.configFile."mozilla/native-messaging-hosts/com.omarchy.web_theme.json".text = manifest;
}
