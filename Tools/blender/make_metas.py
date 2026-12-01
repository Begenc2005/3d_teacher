"""Assets/ altındaki yeni dosya ve klasörlere Unity .meta dosyası yazar (yalnızca eksik olanlara).

python3 Tools/blender/make_metas.py

GUID, dosyanın Assets'e göre yolundan türetilir (yeniden üretimde aynı kalır). İçe aktarıcı
ayarlarının geri kalanını Unity ilk içe aktarmada doldurur; öğretmen modelleri ve dokuları için
asıl ayarları TeacherModelPostprocessor koyar.
"""
import hashlib
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ASSETS = os.path.join(ROOT, "Assets")

TEMPLATES = {
    "folder": "fileFormatVersion: 2\nguid: {guid}\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {{}}\n"
              "  userData: \n  assetBundleName: \n  assetBundleVariant: \n",
    ".cs": "fileFormatVersion: 2\nguid: {guid}\nMonoImporter:\n  externalObjects: {{}}\n  serializedVersion: 2\n"
           "  defaultReferences: []\n  executionOrder: 0\n  icon: {{instanceID: 0}}\n  userData: \n"
           "  assetBundleName: \n  assetBundleVariant: \n",
    "default": "fileFormatVersion: 2\nguid: {guid}\n",
}


def guid_for(rel):
    return hashlib.md5(("umman-mekdep/" + rel).encode("utf-8")).hexdigest()


def write_meta(path, kind):
    meta = path + ".meta"
    if os.path.exists(meta):
        return False
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    with open(meta, "w", newline="\n") as f:
        f.write(TEMPLATES[kind].format(guid=guid_for(rel)))
    print("meta:", rel)
    return True


def main(paths):
    for top in paths:
        top = os.path.abspath(top)
        # üst klasörler
        p = os.path.dirname(top)
        while p.startswith(ASSETS) and p != ASSETS:
            write_meta(p, "folder")
            p = os.path.dirname(p)
        if os.path.isdir(top):
            write_meta(top, "folder")
            for d, dirs, files in os.walk(top):
                for x in dirs:
                    write_meta(os.path.join(d, x), "folder")
                for x in files:
                    if x.endswith(".meta"):
                        continue
                    ext = os.path.splitext(x)[1].lower()
                    write_meta(os.path.join(d, x), ".cs" if ext == ".cs" else "default")
        elif os.path.isfile(top):
            ext = os.path.splitext(top)[1].lower()
            write_meta(top, ".cs" if ext == ".cs" else "default")


if __name__ == "__main__":
    main(sys.argv[1:] or [os.path.join(ASSETS, "Characters")])
