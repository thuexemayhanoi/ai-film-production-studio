"""Enable the MPFB2 extension inside the bpy module and expose its services.

MPFB2 (GPL-3.0 code, CC0 assets) is NOT vendored in this repo; tools/install_upgrade.sh fetches it
into ~/.cine3d/upgrade and links it as the Blender user extension `bl_ext.user_default.mpfb`.
"""
import importlib, sys, addon_utils

_PKG = "bl_ext.user_default.mpfb"


def boot():
    if _PKG not in sys.modules:
        addon_utils.enable(_PKG, default_set=True, persistent=True)
    return {n: getattr(importlib.import_module(f"{_PKG}.services.{m}"), n) for m, n in [
        ("humanservice", "HumanService"), ("assetservice", "AssetService"), ("targetservice", "TargetService"),
        ("faceservice", "FaceService"), ("objectservice", "ObjectService"), ("locationservice", "LocationService"),
    ]}
