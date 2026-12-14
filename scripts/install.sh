#!/usr/bin/env bash
# Called by the public flake app. Never writes to a partition or overwrites the original config.
set -euo pipefail
release=${1:?Missing release path}; shift
mode=${1:-help}
case "$mode" in
  help|--help|-h) echo 'Usage: nix run <release-flake> -- install [--build-only] [--no-autologin] [--framework-13-pro] [--boot-season SEASON] [--no-boot-splash]'; exit 0;;
  install) shift;;
  *) echo 'Expected install [--build-only] [--no-autologin] [--framework-13-pro] [--boot-season SEASON] [--no-boot-splash]' >&2; exit 2;;
esac
build_only=false
framework13pro=false
autologin=true
boot_splash=true
# Approximate astronomical season for a new northern hemisphere installation.
# The exact boot theme is explicitly pinned in local/host.nix after installation.
boot_season=$(python3 -c 'from datetime import date; m,d=date.today().month,date.today().day; x=(m,d); print("spring" if (3,20)<=x<(6,21) else "summer" if (6,21)<=x<(9,22) else "autumn" if (9,22)<=x<(12,21) else "winter")')
while (( $# )); do
  case "$1" in
    --build-only) build_only=true;;
    --framework-13-pro) framework13pro=true;;
    --no-autologin) autologin=false;;
    --no-boot-splash) boot_splash=false;;
    --boot-season)
      shift
      case "${1:-}" in spring|summer|autumn|winter) boot_season=$1;; *) echo 'Invalid boot season' >&2; exit 2;; esac;;
    *) echo "Unexpected argument: $1" >&2; exit 2;;
  esac
  shift
done
[[ $EUID != 0 && $(uname -m) == x86_64 ]] || { echo 'Run as your normal desktop user on x86_64 NixOS.' >&2; exit 1; }
. /etc/os-release
[[ $ID == nixos && $VERSION_ID == 26.11 ]] || { echo 'This release candidate targets NixOS 26.11 only.' >&2; exit 1; }
user=$(id -un)
[[ $user =~ ^[a-z_][a-z0-9_-]*$ ]] || { echo 'Unsupported user name' >&2; exit 1; }
base=/etc/nixos
candidate=$base/seasonal-managed
[[ ! -e $candidate && ! -L $candidate ]] || { echo "Candidate already exists: $candidate. Inspect it; refusing to overwrite." >&2; exit 1; }
[[ ! -e $base/flake.nix ]] || { echo 'Existing flake installation: import the module manually; no changes made.' >&2; exit 1; }
for f in configuration.nix hardware-configuration.nix; do
  [[ -f $base/$f && ! -L $base/$f ]] || { echo "Expected regular file $base/$f" >&2; exit 1; }
done
# Fail closed on non-standard imports or other sensitive settings. This guard
# is intentionally conservative, not a general Nix parser or secret scanner.
python3 - "$base" <<'PY'
import re,sys
from pathlib import Path
base=Path(sys.argv[1])
for name in ('configuration.nix','hardware-configuration.nix'):
    s='\n'.join(line for line in (base/name).read_text().splitlines() if not line.lstrip().startswith('#'))
    if re.search(r'(?im)^\s*(?!#).*\b(?:hashedPassword|initialHashedPassword|initialPassword|password|privateKey|accessToken|apiKey|clientSecret)\s*=',s):
        sys.exit(f'{name}: possible plaintext credential; use manual integration.')
    if re.search(r'(?m)^\s*(?!#).*\b(?:home-manager\.|programs\.hyprland\.enable\s*=\s*true|services\.xserver\.enable\s*=\s*true|services\.desktopManager\.|services\.displayManager\.|services\.greetd\.|services\.getty\.autologinUser)',s):
        sys.exit(f'{name}: existing desktop/Home Manager configuration; use manual integration.')
    if re.search(r'(?m)^\s*(?!#).*<[^>]+>',s.replace('<nixpkgs/nixos/modules/installer/scan/not-detected.nix>','')):
        sys.exit(f'{name}: non-standard channel import; use manual integration.')
    # Standard generated hardware file references modulesPath; root config
    # may only use ./hardware-configuration.nix. Other local files need review.
    for match in re.findall(r'(?<![\w/])\./[A-Za-z0-9_./-]+',s):
        if match != './hardware-configuration.nix':
            sys.exit(f'{name}: extra local dependency {match}; use manual integration.')
PY
printf 'Installing seasonal desktop for %s. Original configuration stays at %s.\n' "$user" "$base"
printf 'Candidate: %s\n' "$candidate"
if $autologin; then
  printf '%s\n' 'Boot autologin enabled: confirm your root storage really requires a passphrase or other authenticated unlock.' 'A configured initrd LUKS device is required by the Nix module; that check does not prove root encryption or a manual unlock.'
else
  printf '%s\n' 'Password-protected greetd login enabled; Hyprland starts after login.'
fi
# Private staging is local only. It is not the public checkout. Hardware
# identifiers are necessarily evaluated by Nix as in a normal flake install.
sudo install -d -m 0700 "$candidate" "$candidate/local"
# Copy only release source files needed for evaluation; never copy local/ from release.
for item in flake.nix flake.lock home packages scripts; do
  sudo cp -a "$release/$item" "$candidate/"
done
sudo chmod -R u+rwX "$candidate/home" "$candidate/packages" "$candidate/scripts"
sudo chmod u+rw "$candidate/flake.nix" "$candidate/flake.lock"
for f in configuration.nix hardware-configuration.nix; do
  sudo install -m 0600 "$base/$f" "$candidate/local/$f"
done
printf '{ ... }: { seasonal.desktop = { enable = true; user = "%s"; hyprimate = false; autologin = %s; }; seasonal.boot = { enable = %s; season = "%s"; }; }\n' "$user" "$autologin" "$boot_splash" "$boot_season" | sudo tee "$candidate/local/host.nix" >/dev/null
sudo chmod 600 "$candidate/local/host.nix"
if $framework13pro; then
  sudo install -m 0600 /dev/null "$candidate/local/framework-13-pro"
fi
# Explicit path: flake, so Git staging cannot silently omit generated local files.
flake="path:$candidate#seasonal"
# Store the same original pin; don't rewrite or update the lock.
sudo env NIX_CONFIG="experimental-features = nix-command flakes" nixos-rebuild build --flake "$flake" --no-write-lock-file
if $build_only; then
  printf "Build succeeded. Activate with: sudo env NIX_CONFIG='experimental-features = nix-command flakes' nixos-rebuild switch --flake %q\n" "$flake"
else
  sudo env NIX_CONFIG="experimental-features = nix-command flakes" nixos-rebuild switch --flake "$flake" --no-write-lock-file
  printf '\nActivated. Save work and reboot when ready to test the new greetd session.\n'
  printf 'Future rebuild: sudo nixos-rebuild switch --flake %q\n' "$flake"
fi
printf 'Optional: seasonal-location set "Your city"; seasonal-readwise\n'
printf 'If activation fails: inspect the logs; the original config remains untouched.\n'
