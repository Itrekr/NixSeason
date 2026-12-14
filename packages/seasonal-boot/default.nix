{ config, lib, pkgs, ... }:
let
  cfg = config.seasonal.boot;
  name = "seasonal-unlock";
  themes = ../seasonal-wallpaper/upstream/themes;
  palette = themes + "/seasonal-${cfg.season}-night";
  themePackage = pkgs.runCommand "seasonal-plymouth-${cfg.season}" { nativeBuildInputs = [ pkgs.python3 ]; } ''
    dir="$out/share/plymouth/themes/${name}"
    mkdir -p "$dir"
    cp ${palette}/backgrounds/seasonal-gradient.png "$dir/background.png"
    cp ${pkgs.nixos-icons}/share/icons/hicolor/48x48/apps/nix-snowflake-white.png "$dir/logo.png"
    python ${./generate.py} ${palette}/colors.toml ${./unlock.script} "$dir/${name}.script" ${cfg.season}
    cat > "$dir/${name}.plymouth" <<THEME
[Plymouth Theme]
Name=Seasonal unlock
Description=Seasonal NixOS graphical boot and password prompt
ModuleName=script

[script]
ImageDir=$dir
ScriptFile=$dir/${name}.script
THEME
  '';
in {
  options.seasonal.boot = {
    enable = lib.mkEnableOption "seasonal Plymouth boot and disk unlock screen";
    season = lib.mkOption {
      type = lib.types.enum [ "spring" "summer" "autumn" "winter" ];
      default = "winter";
      description = "Season of the night palette embedded in the current boot generation.";
    };
  };
  config = lib.mkIf cfg.enable {
    # systemd-initrd is required for the early graphical password agent.
    # Do not change any luks.devices settings, passphrases, filesystems, or keys.
    boot.plymouth = {
      enable = true;
      theme = name;
      themePackages = [ themePackage ];
    };
  };
}
