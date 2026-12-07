"""MPFB servislerine erişim (Blender eklenti paket adı bilinmediği için dinamik içe aktarma)."""
import importlib
import sys


def _imp(absolute_package_str, key):
    for amod in list(sys.modules):
        if amod.endswith(absolute_package_str):
            mod = importlib.import_module(amod)
            return getattr(mod, key)
    raise ValueError("MPFB modülü bulunamadı: " + absolute_package_str)


HumanService = _imp("mpfb.services.humanservice", "HumanService")
TargetService = _imp("mpfb.services.targetservice", "TargetService")
AssetService = _imp("mpfb.services.assetservice", "AssetService")
ObjectService = _imp("mpfb.services.objectservice", "ObjectService")
RigService = _imp("mpfb.services.rigservice", "RigService")
LocationService = _imp("mpfb.services.locationservice", "LocationService")
HumanObjectProperties = _imp("mpfb.entities.objectproperties", "HumanObjectProperties")
Mhclo = _imp("mpfb.entities.clothes.mhclo", "Mhclo")
