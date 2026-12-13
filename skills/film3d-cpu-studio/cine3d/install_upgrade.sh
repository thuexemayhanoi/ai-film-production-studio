#!/bin/sh
# Cine3D 3D upgrade (CPU only): Blender bpy + MPFB2 + MakeHuman CC0 assets + visemes/face units + Rhubarb + Poly Haven.
# Idempotent: every step is skipped when its result already exists. Nothing is written inside the repo.
#   sh cine3d/blender/install_upgrade.sh            # everything
#   sh cine3d/blender/install_upgrade.sh check      # only verify
# Needs network to: github.com, pypi.org, files.makehumancommunity.org, api.polyhaven.com, dl.polyhaven.org
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=${CINE3D_HOME:-$HOME/.cine3d}
UP=$ROOT/upgrade; VENV=$ROOT/blender-venv; PY=$VENV/bin/python
BV=5.3                                  # Blender/bpy series
EXT=$HOME/.config/blender/$BV/extensions/user_default
DATA=$HOME/.config/blender/$BV/extensions/.user/user_default/mpfb/data
MPFB_REV=3dd4b202ab5c2f1ac47e391d89302e0258ca3803      # MPFB2 2.0.18 (GPL-3.0 code; output is yours)
XT_REV=7eaba3453134385bb5ea9811ef0b33b85b4b556d        # extra-targets (CC0): visemes + ARKit face units
RHUBARB=1.14.0                                          # MIT
mkdir -p "$UP"

check() {
  "$PY" -c "import bpy; print('bpy', bpy.app.version_string)" &&
  "$PY" -c "import sys; sys.path.insert(0, '$HERE'); import bpy; from mpfb_boot import boot; boot(); print('mpfb OK')" &&
  "$UP/Rhubarb-Lip-Sync-$RHUBARB-Linux/rhubarb" --version &&
  ls "$DATA/targets/visemes" "$DATA/targets/faceunits" >/dev/null && echo "targets OK" &&
  ls "$DATA/skins" "$DATA/hair" "$DATA/clothes" >/dev/null && echo "system assets OK"
}
[ "${1:-}" = check ] && { check; exit $?; }

# 1. Blender as a Python module (shared with opus3d install.sh if it already made the venv)
[ -x "$PY" ] || { python3.13 -m venv "$VENV" 2>/dev/null || python3 -m venv "$VENV"; "$VENV/bin/pip" install -q bpy==5.3.1 numpy pillow; }

# 2. MPFB2 as a Blender user extension (symlink; import as bl_ext.user_default.mpfb)
[ -d "$UP/mpfb2/.git" ] || git clone -q https://github.com/makehumancommunity/mpfb2.git "$UP/mpfb2"
git -C "$UP/mpfb2" checkout -q "$MPFB_REV"
mkdir -p "$EXT"; [ -e "$EXT/mpfb" ] || ln -s "$UP/mpfb2/src/mpfb" "$EXT/mpfb"

# 3. MakeHuman system assets, CC0 (skins, hair, eyebrows, eyelashes, eyes, teeth, tongue, clothes, proxies)
mkdir -p "$DATA"
if [ ! -d "$DATA/skins" ]; then
  Z=$UP/mh_system_assets_cc0.zip
  [ -s "$Z" ] || curl -fsSL -o "$Z" https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip
  rm -rf "$UP/mhassets"; mkdir -p "$UP/mhassets"; (cd "$UP/mhassets" && unzip -q "$Z")
  cp -rn "$UP/mhassets/." "$DATA/"
fi

# 4. Visemes (22 Microsoft + 15 Meta) and 52 ARKit face units, CC0
if [ ! -d "$DATA/targets/visemes" ]; then
  [ -d "$UP/extra-targets/.git" ] || git clone -q https://github.com/makehumancommunity/extra-targets.git "$UP/extra-targets"
  git -C "$UP/extra-targets" checkout -q "$XT_REV"
  mkdir -p "$DATA/targets"
  for a in "$UP"/extra-targets/assets/*/; do cp -rn "$a"targets/. "$DATA/targets/"; [ -d "$a"packs ] && mkdir -p "$DATA/packs" && cp -rn "$a"packs/. "$DATA/packs/"; done
fi

# 5. Rhubarb Lip Sync (static Linux build)
if [ ! -x "$UP/Rhubarb-Lip-Sync-$RHUBARB-Linux/rhubarb" ]; then
  curl -fsSL -o "$UP/rhubarb.zip" "https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v$RHUBARB/Rhubarb-Lip-Sync-$RHUBARB-Linux.zip"
  (cd "$UP" && unzip -qo rhubarb.zip)
fi

# 6. Poly Haven assets for the bundled sets (CC0, MD5-checked, manifest written next to them)
for s in "$HERE"/sets/*.assets.json; do "$PY" "$HERE/fetch_polyhaven.py" "$s"; done

check
