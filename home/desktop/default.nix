{ config, pkgs, ... }:

let
  wallpaper = pkgs.runCommand "winter-wallpaper.png" {
    nativeBuildInputs = [ pkgs.imagemagick ];
  } ''
    magick -size 2560x1600 \
      gradient:'#101923-#526c7c' \
      PNG:$out
  '';

  sessionMenu = pkgs.writeShellScriptBin "session-menu" ''
    choice=$(printf '%s\n' \
      "Lock" "Logout" "Suspend" "Reboot" "Shutdown" \
      | seasonal-fuzzel --dmenu)

    case "$choice" in
      Lock) seasonal-lock ;;
      Logout) hyprctl dispatch 'hl.dsp.exit()' ;;
      Suspend) systemctl suspend ;;
      Reboot) systemctl reboot ;;
      Shutdown) systemctl poweroff ;;
    esac
  '';
in
{
  home.packages = [
    sessionMenu
    pkgs.libnotify
    pkgs.pamixer
  ];

  xdg.configFile."hypr/hyprland.lua".source = ./hyprland.lua;

  xdg.configFile."hypr/hyprpaper.conf".text = ''
    wallpaper {
      monitor =
      path = ${wallpaper}
      fit_mode = cover
    }
  '';

  xdg.configFile."hypr/hyprlock.conf".text = ''
    general {
      hide_cursor = true
    }

    background {
      monitor =
      path = ${wallpaper}
      blur_passes = 2
    }

    label {
      monitor =
      text = $TIME
      font_size = 72
      font_family = JetBrains Mono
      color = rgba(224, 233, 239, 1.0)
      position = 0, 130
      halign = center
      valign = center
    }

    input-field {
      monitor =
      size = 280, 50
      outline_thickness = 2
      outer_color = rgb(91, 126, 145)
      inner_color = rgb(16, 25, 35)
      font_color = rgb(224, 233, 239)
      fade_on_empty = false
      position = 0, -30
      halign = center
      valign = center
    }
  '';

  xdg.configFile."hypr/hypridle.conf".text = ''
    general {
      inhibit_sleep = 3
      lock_cmd = pidof hyprlock || seasonal-lock
      before_sleep_cmd = loginctl lock-session
    }

    listener {
      timeout = 300
      on-timeout = loginctl lock-session
    }
  '';

  programs.waybar = {
    enable = true;

    settings.mainBar = {
      layer = "top";
      position = "top";
      height = 32;
      spacing = 8;

      modules-left = [
        "custom/launcher"
        "hyprland/workspaces"
      ];

      modules-center = [
        "clock"
      ];

      modules-right = [
        "tray"
        "network"
        "pulseaudio"
        "battery"
        "custom/power"
      ];

      "custom/launcher" = {
        format = "";
        on-click = "seasonal-fuzzel";
        tooltip = false;
      };

      "hyprland/workspaces" = {
        format = "{id}";
      };

      clock = {
        format = "{:%A %H:%M}";
        format-alt = "{:%d %B W%V %Y}";
        tooltip-format = "{:%A, %d %B %Y}";
      };

      network = {
        format-wifi = "󰖩 {signalStrength}%";
        format-ethernet = "󰈀";
        format-disconnected = "󰖪";
      };

      tray = { spacing = 8; icon-size = 16; show-passive-items = true; };

      pulseaudio = {
        format = "󰕾 {volume}%";
        format-muted = "󰖁";
        on-click = "wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle";
      };

      battery = {
        format = "󰁹 {capacity}%";
        format-charging = "󰂄 {capacity}%";
      };

      "custom/power" = {
        format = "⏻";
        on-click = "session-menu";
        tooltip = false;
      };
    };

    style = ''
      * {
        font-family: "JetBrainsMono Nerd Font";
        font-size: 12px;
        min-height: 0;
        border: none;
      }

      window#waybar {
        background: transparent;
        color: #e0e9ef;
      }

      #workspaces button {
        padding: 0 8px;
        color: #8299aa;
        background: transparent;
      }

      #workspaces button.active {
        color: #e0e9ef;
        background: rgba(126, 167, 191, 0.28);
        border-radius: 6px;
      }

      #workspaces button.urgent {
        color: #e89999;
      }

      #clock,
      #network,
      #pulseaudio,
      #battery,
      #custom-launcher,
      #custom-power {
        padding: 0 10px;
      }
    '';
  };

  programs.foot.settings.colors = {
    alpha = "0.76";
    alpha-mode = "matching";
    blur = "yes";
    foreground = "e0e9ef";
    background = "101923";
    regular0 = "101923";
    regular1 = "d08787";
    regular2 = "a3b8a2";
    regular3 = "d3bb91";
    regular4 = "7ea7bf";
    regular5 = "b3a0c9";
    regular6 = "8fbdc4";
    regular7 = "e0e9ef";
  };

  programs.fuzzel.settings.colors = {
    background = "101923ee";
    text = "e0e9efff";
    match = "7ea7bfff";
    selection = "304657ff";
    selection-text = "ffffffff";
    border = "7ea7bfff";
  };

  xdg.configFile."mako/config".text = ''
    font=JetBrainsMono Nerd Font 11
    background-color=#101923ee
    text-color=#e0e9ef
    border-color=#7ea7bf
    border-size=2
    border-radius=10
    default-timeout=5000
    padding=12
  '';
}
