{ pkgs }:

let
  python = pkgs.python3.withPackages (ps: with ps; [
    pygobject3
    astral
    ephem
  ]);
in

pkgs.stdenvNoCC.mkDerivation {
  pname = "seasonal-nixos";
  version = "0.4.0";

  src = ./upstream;

  nativeBuildInputs = with pkgs; [
    gobject-introspection
    wrapGAppsHook4
  ];

  buildInputs = with pkgs; [
    gtk4
    gtk4-layer-shell
    webkitgtk_6_0
    glib
    gsettings-desktop-schemas
  ];

  dontBuild = true;

  postPatch = ''
    # Replace Omarchy-specific wallpaper activation.
    cat > runtime/eligibility.py <<'PYTHON'
def enabled(*args, **kwargs):
    return True
PYTHON

    layerlib=$(find ${pkgs.lib.getLib pkgs.gtk4-layer-shell}/lib \
      -maxdepth 1 -name 'libgtk4-layer-shell.so*' \
      | sort | head -n 1)

    test -n "$layerlib"

    substituteInPlace runtime/wallpaper.py \
      --replace-fail "CDLL('libgtk4-layer-shell.so')" \
      "CDLL('$layerlib')"
  '';

  installPhase = ''
    runHook preInstall

    mkdir -p "$out/share/seasonal" "$out/bin"

    cp -r runtime static themes VERSION "$out/share/seasonal/"

    cat > "$out/bin/seasonal-backend" <<SCRIPT
#!${pkgs.runtimeShell}
export TZDIR="${pkgs.tzdata}/share/zoneinfo"
export SSL_CERT_FILE="${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt"
exec ${python}/bin/python "$out/share/seasonal/runtime/server.py"
SCRIPT

    cat > "$out/bin/seasonal-renderer" <<SCRIPT
#!${pkgs.runtimeShell}
export GDK_BACKEND=wayland
exec ${python}/bin/python "$out/share/seasonal/runtime/wallpaper.py"
SCRIPT

    chmod +x "$out/bin/"*

    runHook postInstall
  '';
}
