{ config, pkgs, ... }:

{
  imports = [ ./desktop ./seasonal.nix ./seasonal-palette.nix ./seasonal-web-theme.nix ./seasonal-lock.nix ];
  
  
  

  programs.home-manager.enable = true;

  home.sessionVariables = {
    EDITOR = "vim";
    VISUAL = "vim";
  };

  programs.bash = {
    enable = true;

    shellAliases = {
      ll = "ls -lah";
      
      
      
    };
  };

  programs.foot = {
    enable = true;

    settings = {
      main = {
        font = "JetBrainsMono Nerd Font:size=11";
        pad = "12x12";
      };

      scrollback.lines = 10000;
    };
  };

  programs.fuzzel = {
    enable = true;

    settings.main = {
      font = "JetBrainsMono Nerd Font:size=11";
      width = 40;
      lines = 10;
    };
  };

  xdg.enable = true;
}
