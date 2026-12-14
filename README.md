# Seasonal NixOS — 0.5.2 release candidate

Seasonal Hyprland desktop: astronomical wallpaper, weather, optional Readwise, sixteen palettes, live terminal colouring, Waybar, seasonal cursors, native animations and optional Hyprimate. Firefox extensions remain separately installed.

## Clean installation (x86_64 NixOS 26.11)

From the reviewed checkout:

```sh
nix --extra-experimental-features 'nix-command flakes' run path:. -- install --build-only
```

After a successful build, use the activation command printed by the installer. To build and activate in one operation, omit `--build-only`. After publication, replace `path:.` with `github:Itrekr/NixSeason/<reviewed-tag-or-commit>`. The repository does not yet exist merely because this export has been created.

The installer is intentionally limited to a conventional minimal non-flake NixOS installation with standard `configuration.nix` and `hardware-configuration.nix`. Existing flake installations, other desktop setups and nonstandard imports should use the module directly. Review the local configuration for secrets before using the installer: the two copied Nix files will be evaluated by Nix, and the Nix store is not a secrets vault. The installer uses a conservative heuristic guard rather than a full Nix parser. It preserves those original files and writes a local candidate to `/etc/nixos/seasonal-managed`; it never partitions disks, changes LUKS or sets a password. The installer enables greetd automatic login and launches Hyprland after the normal LUKS unlock and boot. It requires a configured initrd LUKS device when autologin is enabled; this is a configuration check, not proof that the root filesystem is encrypted or that a human entered a passphrase. Confirm both before using autologin. Use `--no-autologin` for unencrypted systems, TPM-only unattended boot, or if you prefer a password greeter. Both modes start Hyprland; neither changes disk unlock or sudo authentication. After logout or compositor exit, greetd presents a password prompt rather than automatically logging in again. Automatic login skips account authentication at boot and may leave an independent keyring locked. The candidate contains a local hardware configuration: **never publish it**.

Rebuild with `sudo nixos-rebuild switch --flake path:/etc/nixos/seasonal-managed#seasonal`. For rollback use the previous NixOS boot generation or `sudo nixos-rebuild switch --rollback`. An existing candidate is never overwritten; inspect it after a failed build.

## Module integration

Add this repository as a flake input `seasonal`. In an existing NixOS configuration import `seasonal.nixosModules.default` and set `seasonal.desktop.enable = true; seasonal.desktop.user = "YOUR_USER";`. Use the same pinned nixpkgs as this release for the first test. The module integrates Home Manager and starts Hyprland through greetd (password login by default for module users; explicitly set `seasonal.desktop.autologin = true;` for the encrypted personal machine); resolve conflicts with any existing HM/desktop configuration before activating.

For Home Manager alone, import `seasonal.homeManagerModules.default`, set your existing home username, directory and state version, and supply Hyprland 0.57.2, graphics, portals, PAM, fonts and other system dependencies separately. The desktop module takes ownership of its named configuration files. Existing Home Manager users should build first and inspect activation conflicts; this is not a universal merge tool.

Hyprimate is not built by default. To include it set `seasonal.desktop.hyprimate = true;` (or `seasonal.hyprimate.enable = true;` in Home Manager). Rebuild, then explicitly enable effects using `seasonal-effects on`. Its rendering crashed in the development VM; native animations remain the supported default.

## Local setup

- `seasonal-location set "City"` configures location locally using the upstream Open-Meteo geocoder. Until configured, the upstream example location is Utrecht; this is an explicit demo default, not automatic geolocation.
- `seasonal-readwise` prompts for a private token (never pass the token on the command line). The token and cached quotes stay in user state.
- Install signed Omafox and Omarchy Web Theme separately from Firefox Add-ons. No unsigned extension or signing bypass is needed.

## Release verification

Build and activate in a disposable fresh VM. Reboot, unlock LUKS and confirm automatic login starts Hyprland. Log out and confirm greetd prompts for a password. Test Ctrl+Alt+F2 as a recovery TTY, then test manual-login mode with `seasonal.desktop.autologin = false;`. Confirm sudo and screen locking still require authentication. Check `hyprctl -i 0 configerrors`, `seasonal-status`, `systemctl --user status seasonal-palette.timer`, `seasonal-motion`, both native hosts with `--print`, and live application colours. Test location and use a test account or synthetic quote data before supplying personal credentials. Reboot and repeat; test a rollback. Test on a second non-Oscar username. Test the Framework only with its freshly generated hardware configuration. See PUBLICATION-REVIEW.md before uploading anything.

## Seasonal lock and disk unlock

Hyprlock uses the active cached astronomical palette whenever it is launched through the normal lock paths. It uses bundled static gradients, not a screenshot or personal data. Test all lock routes and suspend before relying on them. `seasonal-lock seasonal-winter-night` tests an explicit palette by actually locking the session.

The installer enables the seasonal Plymouth theme unless `--no-boot-splash` is supplied. Plymouth requires systemd in the initrd. Its season is fixed in the boot generation (not a live astronomical calculation); the installer chooses an approximate northern hemisphere season or accepts `--boot-season winter` (spring/summer/autumn also supported). Change `seasonal.boot.season` in local/host.nix and rebuild when desired. No disk encryption settings or passwords are changed. Press Esc to switch to the normal boot text view; if necessary select the preceding NixOS generation at boot. Test in an encrypted VM before production deployment.

### Minimal disk unlock screen (v0.5.3)

The boot theme uses only the NixOS logo, seasonal colours and masked passphrase input, with system messages and recovery questions retained. The encrypted personal installation starts Hyprland through greetd after disk unlock; logout returns to the password greeter.

## Visibility-aware wallpaper rendering

NixSeason keeps the original animation cadence while the wallpaper is visible. The renderer watches Hyprland's read-only IPC per output. It pauses CSS animation clocks, lightning and page data updates while the session is locked, an output is off, or Hyprland confirms an opaque output-sized fullscreen surface. It resumes the existing WebView rather than restarting it. The backend, astronomical palette timer and Readwise integration continue independently. Normal windows with gaps or transparency do not cause a pause. Arbitrary window unions are intentionally not inferred: if visibility is uncertain, animation remains enabled. Hyprland event wakeups are backed by a 500 ms polling interval; no fixed frame-rate cap is introduced. Inspect transitions with `journalctl --user -u seasonal-renderer -f`. The implementation targets the pinned Hyprland 0.57.2 JSON interface; unknown IPC responses fail open. No changes are made to authentication, screen brightness or power profiles.

Test: expose the desktop; enter genuine opaque fullscreen; exit fullscreen; open a transparent terminal; lock/unlock; turn the display off/on; and repeat on two outputs. The expected log is `paused` only for confirmed hidden outputs, `running` on reveal. VM and native GPU power measurements remain separate acceptance tests.

## Framework 13 Pro (Intel Core Ultra Series 3)

On a clean encrypted NixOS 26.11 installation, use `nix --extra-experimental-features 'nix-command flakes' run path:. -- install --framework-13-pro --build-only`. This selects the upstream nixos-hardware profile and basic laptop power and graphics tools. The public flake URL can replace `path:.` after publication. Review the build and activate with the printed command. Generic installations omit the flag. Existing flake users can import `seasonal.nixosModules.framework13Pro` in addition to the desktop module. Keep Secure Boot enrolment, firmware updates, battery charge limits and personal keys local. Hyprimate remains disabled until verified on native hardware.

The installer does not partition or encrypt disks. The Framework profile is not yet hardware-tested. Check `hyprctl monitors all` before choosing a display refresh rate or scale.
