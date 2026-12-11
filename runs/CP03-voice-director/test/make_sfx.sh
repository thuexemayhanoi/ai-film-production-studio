#!/usr/bin/env sh
# Procedural SFX for the CP03 test (earshot 1.0.0, no model, seeded) → ../renders/sfx (not in Git)
set -e
E=${EARSHOT:-/root/.cine3d/earshot-venv/bin/earshot}
mkdir -p ../renders/sfx
for s in bicycle_bell/ring motorcycle/pass drink/pour coin/cup cash_register/open; do
  "$E" make --sound "$s" --seed 7 --mono -o "../renders/sfx/$(echo $s | tr / _).wav"
done
