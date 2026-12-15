# NixSeason

An astronomically themed Hyprland desktop for NixOS.

NixSeason brings the changing seasons and the daily cycle of sunlight into the desktop environment. Its animated wallpaper, application colours, cursors and window animations adapt to the time of year and local daylight conditions. NixOS and Home Manager provide the declarative foundation.

## Features

- **Astronomical themes:** sixteen palettes covering spring, summer, autumn and winter, each with dawn, day, dusk and night variants.
- **Living wallpaper:** animated landscapes, local weather, sun and moon positions, a seasonal calendar and optional Readwise quotations.
- **Adaptive desktop:** coordinated Hyprland borders, terminal colours, Waybar, launcher, notifications, cursors and native window animations.
- **Visibility-aware rendering:** animations pause on locked or powered-off displays and behind confirmed opaque fullscreen windows. Visible wallpaper retains its original animation cadence, including through transparent windows.
- **Consistent authentication screens:** seasonal Hyprlock styling and a minimal Plymouth disk-unlock screen.
- **Declarative setup:** integrated Home Manager, pinned flake dependencies and an optional Framework 13 Pro hardware profile.

## Installation

### Requirements

- NixOS 26.11 on x86-64.
- A minimal installation without an existing desktop environment or flake configuration.
- Standard `/etc/nixos/configuration.nix` and `hardware-configuration.nix` files.
- A normal user account with sudo access and an internet connection.
- Passphrase-protected LUKS storage for automatic login.

The installer preserves the original NixOS configuration. It does not partition disks, enable encryption or change passwords.

> [!IMPORTANT]
> NixSeason is under active development. Individual desktop features have been tested in a virtual machine; a complete clean installation and the Framework hardware profile have not yet been fully validated. Back up your system and retain a working boot generation.

### Standard installation

Run as your normal user:

```bash
nix --extra-experimental-features "nix-command flakes" \
    run github:Itrekr/NixSeason -- install
```

Reboot once installation succeeds.

### Framework Laptop 13 Pro

For the Intel Core Ultra Series 3 model:

```bash
nix --extra-experimental-features "nix-command flakes" \
    run github:Itrekr/NixSeason -- install --framework-13-pro
```

This includes the corresponding [nixos-hardware](https://github.com/NixOS/nixos-hardware/tree/master/framework/13-inch/intel-core-ultra-series3) module, firmware update support, thermal and power management, Bluetooth, compressed swap and Intel video acceleration. Display scaling and refresh rates remain configurable; brightness and wallpaper frame rates are not restricted by the profile.

### Installer options

| Option | Description |
| --- | --- |
| `--framework-13-pro` | Enable the Intel Series 3 Framework hardware profile. |
| `--build-only` | Build the system without activating it. The installer prints the activation command. |
| `--no-autologin` | Require password authentication before starting Hyprland. |
| `--boot-season winter` | Select the Plymouth palette: spring, summer, autumn or winter. |
| `--no-boot-splash` | Disable the seasonal Plymouth theme. |

Options can be combined. For example, to test the installation without activating it, append `--build-only`. The installer will not overwrite an existing managed configuration.

## Getting started

Set your location to determine the local weather and astronomical cycle:

```bash
seasonal-location set "Amsterdam"
```

The location is stored locally. Until configured, NixSeason uses Utrecht as an example location, rather than automatically detecting your location.

### Readwise (optional)

```bash
seasonal-readwise
```

Enter your Readwise API token at the interactive prompt. Tokens and cached quotations are kept in private user state, outside the declarative configuration.

### Firefox (optional)

NixSeason includes native messaging integrations for synchronising Firefox with the desktop palette. Install either or both signed extensions from Firefox Add-ons:

- [Omafox](https://addons.mozilla.org/en-US/firefox/addon/omafox/) — browser chrome.
- [Omarchy Web Theme](https://addons.mozilla.org/en-US/firefox/addon/omarchy-web-theme/) — webpage colours.

### Keybindings

`Super` refers to the Windows or Command key.

| Shortcut | Action |
| --- | --- |
| Super + Enter | Open terminal |
| Super + B | Open Firefox |
| Super + D | Application launcher |
| Super + Shift + D | Session menu |
| Super + Escape | Lock screen |
| Super + Q | Close window |
| Super + V | Toggle floating window |
| Super + F | Toggle fullscreen |
| Super + H / J / K / L | Focus a window |
| Super + Shift + H / J / K / L | Move a window |
| Super + 1–0, −, = | Switch between twelve workspaces |
| Super + Shift + workspace key | Move window to workspace |

## Configuration

The standalone installer places its managed configuration in `/etc/nixos/seasonal-managed/`:

```text
seasonal-managed/
├── flake.nix
├── flake.lock
├── home/                  # Home Manager and desktop settings
├── packages/              # Wallpaper and boot theme
├── scripts/               # Installer
└── local/
    ├── configuration.nix
    ├── hardware-configuration.nix
    └── host.nix            # Local installation options
```

NixOS manages system services, hardware and the graphical session; Home Manager manages the user-level desktop. Changes to the active seasonal palette happen at runtime, without a system rebuild.

### Installing applications

Add packages to `home.packages` inside `/etc/nixos/seasonal-managed/home/default.nix`:

```nix
home.packages = with pkgs; [
  keepassxc
  vlc
  libreoffice
];
```

Apply configuration changes with:

```bash
sudo nixos-rebuild switch \
    --flake path:/etc/nixos/seasonal-managed#seasonal
```

The installed configuration is a local copy of the release, not an automatically updated Git checkout. Keep local modifications when upgrading manually.

### Boot and lock screens

The lock screen follows the current desktop palette. The Plymouth theme instead uses a season embedded in the boot generation, since it is displayed before the encrypted root filesystem is unlocked. To change it, edit `local/host.nix`:

```nix
seasonal.boot = {
  enable = true;
  season = "winter";
};
```

Rebuild to apply the boot theme. Press Escape at the Plymouth screen to switch to the text prompt.

> [!WARNING]
> The installer enables automatic login by default. Use this only when booting requires an authenticated disk unlock. A configured LUKS device alone does not establish that the root filesystem is encrypted or that unlocking requires user authentication. Use `--no-autologin` on unencrypted systems or systems with unattended TPM-only unlocking. Automatic login does not remove sudo or screen-lock authentication.

### Experimental window effects

Native seasonal animations are enabled by default. The optional [Hyprimate](https://github.com/JustinBacher/hyprimate) plugin is experimental and may cause rendering crashes. To try it, set `seasonal.desktop.hyprimate = true;` in the local NixOS configuration, rebuild and run `seasonal-effects on`. Use `seasonal-effects off` to return to the native animations.

## Integrating with an existing configuration

NixSeason also provides reusable flake modules. Existing flake-based NixOS installations should use these instead of the standalone installer.

Add the input to your flake:

```nix
inputs.seasonal.url = "github:Itrekr/NixSeason";
```

Include the desktop module in your NixOS module list:

```nix
seasonal.nixosModules.default
```

Enable it in your system configuration, using your existing local username:

```nix
seasonal.desktop = {
  enable = true;
  user = "your-username";
  autologin = false;
  hyprimate = false;
};
```

Framework 13 Pro users can additionally import `seasonal.nixosModules.framework13Pro`.

For standalone Home Manager, import `seasonal.homeManagerModules.default` instead. Provide the appropriate Hyprland version, system dependencies, fonts, PAM configuration and graphics support separately.

Use the project's pinned Nixpkgs revision for initial integration. Resolve conflicts with any existing desktop, display manager or Home Manager configuration before activation.

## Troubleshooting

| Command | Purpose |
| --- | --- |
| `seasonal-status` | Inspect wallpaper services and backend status. |
| `hyprctl configerrors` | Check Hyprland configuration errors. |
| `journalctl --user -u seasonal-renderer -f` | Follow renderer and visibility events. |
| `systemctl --user status seasonal-palette.timer` | Check automatic palette updates. |
| `seasonal-motion auto` | Restore automatic seasonal motion selection. |

If a system update fails, select a previous generation in the NixOS boot menu or use `sudo nixos-rebuild switch --rollback`. A failed initial installation may leave the managed directory in place; inspect it before attempting another installation.

Never publish the installed `local/` directory, credentials or runtime state. Secrets must not be embedded in Nix expressions or copied into the Nix store.

## Project status and contributing

Bug reports and contributions are welcome. When reporting an issue, include the NixSeason commit, NixOS and Hyprland versions, relevant hardware and redacted logs. In particular, testing on different graphics hardware, multiple monitors and Framework laptops is useful.

## Credits and licensing

NixSeason builds on [NixOS](https://nixos.org/), [Home Manager](https://github.com/nix-community/home-manager), [Hyprland](https://hypr.land/), [Omarchy](https://omarchy.org/), [Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/) and [Open-Meteo](https://open-meteo.com/).

A repository-wide licence has not yet been specified. Third-party components remain subject to their respective licences.
