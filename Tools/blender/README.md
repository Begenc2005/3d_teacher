# Öğretmen karakterleri — Blender boru hattı

İki öğretmen (`TeacherMale`, `TeacherFemale`) tamamen betikle, başsız Blender'da üretilir.
Tasarımcı aracı gerekmez; tüm varlıklar CC0 (bkz. [`docs/CREDITS.md`](../../docs/CREDITS.md)).

## Kurulum (Linux, bir kez)

```bash
curl -LO https://download.blender.org/release/Blender4.2/blender-4.2.9-linux-x64.tar.xz
```

```bash
tar xf blender-4.2.9-linux-x64.tar.xz -C /opt && ln -s /opt/blender-4.2.9-linux-x64/blender /usr/local/bin/blender
```

```bash
git clone --depth 1 https://github.com/makehumancommunity/mpfb2.git && (cd mpfb2/src && zip -qr /tmp/mpfb.zip mpfb -x '*__pycache__*')
```

```bash
blender -b --command extension install-file -r user_default -e /tmp/mpfb.zip
```

MakeHuman asset pack'lerini (<https://static.makehumancommunity.org/assets/assetpacks.html>)
MPFB kullanıcı veri klasörüne açın: `makehuman_system_assets_cc0`, `visemes02`, `faceunits01`,
`skins01_cc0`, `skins02_cc0`, `suits01_cc0`, `shirts01_cc0`.

```bash
D=~/.config/blender/4.2/extensions/.user/user_default/mpfb/data; mkdir -p $D && for z in *.zip; do unzip -qo "$z" -d $D; done
```

```bash
pip install numpy pillow
```

## Üretim

```bash
Tools/blender/build_all.sh            # iki karakter; WORK=/tmp/teacher_build ara dosyalar
```

| Aşama | Betik | Ne yapar |
|---|---|---|
| A | `build_a_assemble.py` | MPFB taban mesh (makrolar), `mixamo_unity` rig, cilt/göz/kaş/kirpik/diş/dil, saç, kıyafet. 15 vizem + 13 mimik hedefi şekil anahtarı olarak; vizemler simetrikleştirilir. Diş, dil, kaş, kirpik her şekil için MHCLO formülüyle yeniden oturtulur (ağız içi şekille hareket eder). |
| B | `build_b_geometry.py` | Yardımcı geometri ve kıyafet altındaki deri silinir; belden düzlemle kesilir, kesit kapatılır; başörtüsü ve küpeler (`headscarf.py`); baş mesh'i ayrılır (şekiller yalnızca `Head`'de); ağız içi/kaş/kirpik başa katılır; gözler ayrı küre, göz kemiğine %100 bağlı ve kemik başı göz merkezinde; 8 kemik çıkarılır, 5 başörtüsü kemiği eklenir; köşe başına ≤4 ağırlık. |
| C1 | `c1_export_tris.py` | Doku üretimi için üçgen verisi (UV, 3B konum). |
| C2 | `textures.py` | Atlas dokular (BaseColor, Normal, MetallicSmoothness) ve prosedürel Türkmen motifleri. |
| C3 | `c3_finalize.py` | Atlas UV + materyaller, LOD1 (şekiller LOD0'dan aktarılır), FBX ve kaynak `.blend`. |
| Önizleme | `previews.py`, `compose_previews.py` | `docs/previews/*.png` |

Ayarlar ve adlar tek yerde: `teacher_spec.py` (adlar `Assets/Scripts/Teacher/TeacherNames.cs` ile birebir).
Yeni Unity dosyalarına `.meta`: `python3 Tools/blender/make_metas.py`.

## Çıktılar

- `Assets/Characters/<Ad>/<Ad>_LOD0.fbx`, `<Ad>_LOD1.fbx` — iki dosyada aynı nesne adları:
  `Armature`, `Head`, `Body`, `Eyes`, `Outfit`, `Hair` (erkek) / `Headscarf` + `Earrings` (kadın).
- `Assets/Characters/<Ad>/Textures/<Ad>_<LOD>_<Materyal>_{BaseColor,Normal,MetallicSmoothness}.png`
- `Art/Characters/<Ad>/<Ad>.blend` — kaynak (iki LOD koleksiyonu, iskelet, şekiller), `<Ad>_report.json`.

FBX: 1 birim = 1 m, Y yukarı, karakter +Z'ye bakar, A-pozu. Unity içe aktarma ayarlarını
`Assets/Scripts/Editor/TeacherModelPostprocessor.cs` koyar; kılavuz uyumunu
`Assets/Tests/EditMode/TeacherModelTests.cs` denetler.
