{
  description = "Seasonal NixOS desktop";
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";
    home-manager = {
      url = "github:nix-community/home-manager/release-26.11";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    nixos-hardware = {
      url = "github:NixOS/nixos-hardware";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    hyprimateSrc = {
      url = "github:JustinBacher/hyprimate/fd07b6e2d9e66a2d4aff7caec4fee1e2984114c9";
      flake = false;
    };
  };
  outputs = { self, nixpkgs, home-manager, hyprimateSrc, nixos-hardware, ... }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};
      installer = pkgs.writeShellApplication {
        name = "seasonal-install";
        runtimeInputs = [ pkgs.coreutils pkgs.gnugrep pkgs.python3 pkgs.nix pkgs.nixos-rebuild ];
        text = ''
          exec ${pkgs.bash}/bin/bash ${self}/scripts/install.sh ${self} "$@"
        '';
      };
    in {
      homeManagerModules.default = { lib, ... }: {
        imports = [ ./home/default.nix ./home/local-tools.nix ];
        options.seasonal.hyprimate.enable = lib.mkEnableOption "experimental Hyprimate plugin build";
        config._module.args.hyprimateSrc = hyprimateSrc;
      };
      nixosModules.default = { config, lib, pkgs, ... }:
        let cfg = config.seasonal.desktop; in {
          imports = [ home-manager.nixosModules.home-manager ./packages/seasonal-boot ];
          options.seasonal.desktop = {
            enable = lib.mkEnableOption "seasonal desktop";
            user = lib.mkOption { type = lib.types.str; default = ""; };
            hyprimate = lib.mkEnableOption "experimental Hyprimate plugin build";
            autologin = lib.mkEnableOption "automatic login at boot after unlocking LUKS";
          };
          config = lib.mkIf cfg.enable {
            assertions = [
              {
                assertion = cfg.user != "" && builtins.hasAttr cfg.user config.users.users;
                message = "Set seasonal.desktop.user to an existing local user.";
              }
              {
                assertion = !cfg.autologin || config.boot.initrd.luks.devices != {};
                message = "Seasonal autologin requires a configured initrd LUKS device. Set seasonal.desktop.autologin = false for an unencrypted system or review your storage configuration.";
              }
            ];
            nix.settings.experimental-features = [ "nix-command" "flakes" ];
            programs.hyprland = { enable = true; xwayland.enable = lib.mkDefault true; };
            seasonal.boot.enable = lib.mkDefault (config.boot.initrd.luks.devices != {});
            # A real PAM/logind graphical session, not a shell login hook.
            # initial_session runs once; logout returns to the password greeter.
            # The normal initrd LUKS configuration is never changed here.
            services.greetd = {
              enable = true;
              useTextGreeter = true;
              restart = !cfg.autologin;
              settings = {
                default_session = {
                  command = "${pkgs.tuigreet}/bin/tuigreet --time --cmd ${config.programs.hyprland.package}/bin/start-hyprland";
                  user = "greeter";
                };
              } // lib.optionalAttrs cfg.autologin {
                initial_session = {
                  command = "${config.programs.hyprland.package}/bin/start-hyprland";
                  user = cfg.user;
                };
              };
            };
            # The user configuration must be activated before the first session.
            systemd.services.greetd.after = [ "home-manager-${cfg.user}.service" ];
            programs.dconf.enable = true;
            hardware.graphics.enable = lib.mkDefault true;
            security.polkit.enable = true;
            security.rtkit.enable = lib.mkDefault true;
            security.pam.services.hyprlock = {};
            services.pipewire = { enable = lib.mkDefault true; alsa.enable = lib.mkDefault true; pulse.enable = lib.mkDefault true; wireplumber.enable = lib.mkDefault true; };
            environment.systemPackages = with pkgs; [ firefox foot kitty waybar fuzzel hyprlock hypridle hyprpaper hyprsunset mako wl-clipboard grim slurp brightnessctl playerctl libnotify git curl jq ripgrep ];
            fonts.packages = with pkgs; [ dejavu_fonts noto-fonts nerd-fonts.jetbrains-mono ];
            home-manager.useGlobalPkgs = true;
            home-manager.useUserPackages = true;
            home-manager.users.${cfg.user} = {
              imports = [ self.homeManagerModules.default ];
              home.username = cfg.user;
              home.homeDirectory = config.users.users.${cfg.user}.home;
              home.stateVersion = lib.mkDefault "26.11";
              seasonal.hyprimate.enable = cfg.hyprimate;
            };
          };
        };
      # Only imported by the explicit laptop profile, never by the generic desktop.
      nixosModules.framework13Pro = { lib, pkgs, ... }: {
        imports = [ nixos-hardware.nixosModules.framework-intel-core-ultra-series3 ];
        services.fwupd.enable = true;
        services.power-profiles-daemon.enable = lib.mkDefault true;
        services.upower.enable = lib.mkDefault true;
        services.thermald.enable = lib.mkDefault true;
        hardware.bluetooth.enable = lib.mkDefault true;
        zramSwap.enable = lib.mkDefault true;
        hardware.graphics.enable = true;
        hardware.graphics.extraPackages = [ pkgs.intel-media-driver ];
        environment.systemPackages = with pkgs; [ powertop libva-utils vulkan-tools pciutils ];
      };
      apps.${system}.default = { type = "app"; program = "${installer}/bin/seasonal-install"; };
      packages.${system}.default = installer;
      nixosConfigurations = if builtins.pathExists ./local/host.nix then {
        seasonal = nixpkgs.lib.nixosSystem {
          inherit system;
          modules = [ self.nixosModules.default (./. + "/local/configuration.nix") (./. + "/local/host.nix") ]
            ++ nixpkgs.lib.optional (builtins.pathExists ./local/framework-13-pro) self.nixosModules.framework13Pro;
        };
      } else {};
    };
}
