"""Öğretmen karakterlerinin tek yapılandırma kaynağı (Blender boru hattı için).

Adlar Assets/Scripts/Teacher/TeacherNames.cs ile birebir aynıdır; sınırlar docs/kilavuz.md bölüm 3'ten.
"""
import os

# ---------------------------------------------------------------- adlar (TeacherNames.cs)
VISEMES = [
    "viseme_sil", "viseme_PP", "viseme_FF", "viseme_TH", "viseme_DD", "viseme_kk", "viseme_CH",
    "viseme_SS", "viseme_nn", "viseme_RR", "viseme_aa", "viseme_E", "viseme_ih", "viseme_oh", "viseme_ou",
]
EXPRESSIONS = [
    "eyeBlinkLeft", "eyeBlinkRight", "eyeSquintLeft", "eyeSquintRight", "browInnerUp",
    "browOuterUpLeft", "browOuterUpRight", "browDownLeft", "browDownRight",
    "mouthSmileLeft", "mouthSmileRight", "mouthPressLeft", "mouthPressRight",
]
FACE_SHAPES = VISEMES + EXPRESSIONS

# ---------------------------------------------------------------- yüz şekli tarifleri
# Vizemler ve mimikler faceunits01'deki ARKit birimlerinin ayarlı karışımlarıdır; her biri tek bir
# şekil anahtarına pişirilir. "tongueUp" faceunits'te yok: dil yardımcı geometrisi kökü etrafında
# döndürülerek üretilir (bkz. build_a_assemble.tongue_up_delta). L/R çiftlerinde "*" = iki taraf.
# Ölçek: jawOpen 1.0 ≈ 38 mm çene açılması; konuşmada 0.1–0.45 doğal aralık.
# Referans: Meta/Oculus Lipsync "Viseme Reference" (sil, PP, FF, TH, DD, kk, CH, SS, nn, RR, aa, E, I, O, U).
VISEME_RECIPES = {
    "viseme_sil": {},
    "viseme_PP": {"mouthPress*": 0.35, "mouthRollLower": 0.25, "mouthRollUpper": 0.2},
    "viseme_FF": {"mouthRollLower": 0.6, "mouthUpperUp*": 0.15, "jawOpen": 0.08},
    "viseme_TH": {"jawOpen": 0.22, "tongueOut": 0.38, "tongueUp": 0.2, "mouthUpperUp*": 0.05},
    "viseme_DD": {"mouthUpperUp*": 0.12, "jawOpen": 0.25, "tongueUp": 0.9, "mouthLowerDown*": 0.08, "mouthStretch*": 0.05},
    "viseme_kk": {"mouthUpperUp*": 0.14, "jawOpen": 0.32, "mouthLowerDown*": 0.06, "mouthStretch*": 0.08},
    "viseme_CH": {"mouthFunnel": 0.6, "mouthPucker": 0.25, "jawOpen": 0.1, "mouthUpperUp*": 0.12,
                  "mouthLowerDown*": 0.1},
    "viseme_SS": {"jawOpen": 0.07, "mouthStretch*": 0.25, "mouthUpperUp*": 0.14, "mouthLowerDown*": 0.1,
                  "mouthSmile*": 0.05},
    "viseme_nn": {"mouthUpperUp*": 0.1, "jawOpen": 0.22, "tongueUp": 1.0, "mouthStretch*": 0.05},
    "viseme_RR": {"mouthFunnel": 0.35, "mouthPucker": 0.4, "jawOpen": 0.15},
    "viseme_aa": {"mouthUpperUp*": 0.15, "jawOpen": 0.7, "mouthLowerDown*": 0.05, "mouthFunnel": 0.1},
    "viseme_E": {"jawOpen": 0.38, "mouthStretch*": 0.22, "mouthUpperUp*": 0.16, "mouthLowerDown*": 0.08},
    "viseme_ih": {"jawOpen": 0.2, "mouthStretch*": 0.3, "mouthUpperUp*": 0.14, "mouthSmile*": 0.08},
    "viseme_oh": {"jawOpen": 0.45, "mouthFunnel": 0.6, "mouthPucker": 0.2, "mouthUpperUp*": 0.05},
    "viseme_ou": {"jawOpen": 0.15, "mouthPucker": 1.0, "mouthFunnel": 0.45},
}
# Mimikler: yalnızca "Left" tarifleri; "Right" = Left'in aynası (eşit güç, simetrik çift).
EXPRESSION_RECIPES = {
    "eyeBlinkLeft": {"eyeBlinkLeft": 1.0},
    "eyeSquintLeft": {"eyeSquintLeft": 0.75, "cheekSquintLeft": 0.3},
    "browInnerUp": {"browInnerUp": 0.75},
    "browOuterUpLeft": {"browOuterUpLeft": 0.75},
    "browDownLeft": {"browDownLeft": 0.55},
    # sıcak gülümseme: köşeler yukarı, yanak kalkık, göz çok hafif kısık; üst dudak kalkmaz (sırıtma yok)
    "mouthSmileLeft": {"mouthSmileLeft": 0.72, "cheekSquintLeft": 0.45, "eyeSquintLeft": 0.15,
                       "mouthDimpleLeft": 0.08},
    "mouthPressLeft": {"mouthPressLeft": 0.6},
}
TONGUE_UP_DEGREES = 28.0
# Dinlenme yüzü (FaceMoodController varsayılanları ile aynı): hafif sıcak gülümseme
REST_FACE = {"mouthSmileLeft": 0.18, "mouthSmileRight": 0.18, "eyeSquintLeft": 0.07, "eyeSquintRight": 0.07}
CORNEA_BULGE = 0.0014   # iris üzerindeki kornea kubbesi (m)
# MPFB brown_eye.png'de iris merkezleri (UV, v yukarı) ve yarıçapı (ölçüldü)
IRIS_UV = ((0.2886, 0.2906), (0.7046, 0.7027))
IRIS_R = 0.110
# Alt diş sırası MH'de yüksek: konuşurken fazla görünmesin diye aşağı/geri kaydırılır (m; +Y = geri)
LOWER_TEETH_OFFSET = (0.0, 0.001, -0.002)


def faceunit_names():
    names = set()
    for r in list(VISEME_RECIPES.values()) + list(EXPRESSION_RECIPES.values()):
        for k in r:
            if k == "tongueUp":
                continue
            if k.endswith("*"):
                names.update({k[:-1] + "Left", k[:-1] + "Right"})
            else:
                names.add(k)
    return sorted(names)


# ---------------------------------------------------------------- görünüm varyantları
# A "gerçekçi-yumuşak", B "yarı stilize". build_all.sh --style realistic|stylized -> TEACHER_STYLE.
def _lr(name, w):
    return [("l-" + name, w), ("r-" + name, w)]


_SOFT = [("head-round", 0.25), ("head-fat-incr", 0.05),
         *_lr("cheek-volume-incr", 0.35), *_lr("cheek-bones-decr", 0.2),
         ("chin-prominent-decr", 0.2), ("chin-bones-decr", 0.25),
         ("mouth-upperlip-volume-incr", 0.45), ("mouth-lowerlip-volume-incr", 0.35), ("mouth-angles-up", 0.55),
         ("eyebrows-trans-up", 0.55), ("eyebrows-angle-up", 0.35),
         *_lr("eye-scale-incr", 0.2), *_lr("eye-height1-incr", 0.12), *_lr("eye-height2-incr", 0.2),
         *_lr("eye-height3-incr", 0.12), *_lr("eye-eyefold-up", 0.15), *_lr("eye-bag-decr", 0.5),
         ("nose-scale-horiz-decr", 0.1), ("nose-point-width-decr", 0.2)]

STYLES = {
    "realistic": {"code": "A", "label": "gerçekçi-yumuşak", "targets": _SOFT, "skin_simplify": 0.0,
                  "iris_scale": 1.12},
    "stylized": {"code": "B", "label": "yarı stilize", "skin_simplify": 0.6, "iris_scale": 1.25,
                 "eye_region_scale": 1.18,
                 # A'ya ek: gözler ~%20 büyük, burun küçük ve sade, baş gövdeye göre hafif büyük
                 "targets": _SOFT + [*_lr("eye-scale-incr", 0.8), ("nose-scale-horiz-decr", 0.35),
                                     ("nose-scale-vert-decr", 0.35), ("nose-scale-depth-decr", 0.35),
                                     ("nose-volume-decr", 0.35), ("nose-nostrils-width-decr", 0.3),
                                     ("head-scale-vert-incr", 0.18), ("head-scale-horiz-incr", 0.18),
                                     ("head-scale-depth-incr", 0.14), *_lr("cheek-bones-decr", 0.4),
                                     ("chin-bones-decr", 0.2), ("mouth-scale-horiz-decr", 0.1)]},
}
STYLE = os.environ.get("TEACHER_STYLE", "realistic")
if STYLE not in STYLES:
    raise ValueError("TEACHER_STYLE realistic|stylized olmalı: " + STYLE)


def mpfb_data():
    return os.path.expanduser("~/.config/blender/4.2/extensions/.user/user_default/mpfb/data")


# Şekillerle birlikte hareket etmesi gereken MHCLO varlıkları (ağız içi, kaş, kirpik)
SHAPE_FOLLOWERS = ["teeth", "tongue", "eyebrows", "eyelashes"]

# ---------------------------------------------------------------- iskelet
BONE_PREFIX = "mixamorig:"
# mixamo_unity rig'inden çıkarılan kemikler: ağırlıkları ebeveynine aktarılır
REMOVE_BONES = {
    "mixamorig:LeftBreast": "mixamorig:Spine2", "mixamorig:RightBreast": "mixamorig:Spine2",
    "mixamorig:LeftButtock": "mixamorig:Hips", "mixamorig:RightButtock": "mixamorig:Hips",
    "mixamorig:LeftOrbicularisTop": "mixamorig:Head", "mixamorig:RightOrbicularisTop": "mixamorig:Head",
    "mixamorig:LeftOrbicularisBottom": "mixamorig:Head", "mixamorig:RightOrbicularisBottom": "mixamorig:Head",
}
# Başörtüsü kemikleri: iki karakterde de aynı iskelet olsun diye ikisine de eklenir
# (erkekte ağırlıksız). Düğüm + her uca 2 kemik.
SCARF_BONES = ["Scarf_Knot", "Scarf_TailL1", "Scarf_TailL2", "Scarf_TailR1", "Scarf_TailR2"]
MAX_BONES = 70
MAX_WEIGHTS = 4

# ---------------------------------------------------------------- bütçeler
LODS = {
    "LOD0": {"tris": 25000, "tex": 2048, "materials": 4},
    "LOD1": {"tris": 10000, "tex": 1024, "materials": 3},
}

# ---------------------------------------------------------------- karakterler
_COMMON_ASSETS = {
    "eyes": ("eyes", "high-poly.mhclo"),
    "eyebrows": ("eyebrows", "eyebrow001.mhclo"),
    "eyelashes": ("eyelashes", "eyelashes01.mhclo"),
    "teeth": ("teeth", "teeth_base.mhclo"),
    "tongue": ("tongue", "tongue01.mhclo"),
}

CHARACTERS = {
    "male": {
        "unity_name": "TeacherMale",
        "macro": {"gender": 1.0, "age": 0.66, "muscle": 0.5, "weight": 0.5, "height": 0.55,
                  "proportions": 0.6, "race": {"asian": 0.4, "caucasian": 0.58, "african": 0.02}},
        "skin": "toigo_light_skin_male_bronze.mhmat",
        "assets": dict(_COMMON_ASSETS, **{
            "hair": ("hair", "culturalibre_hair_02.mhclo"),
            "suit": ("clothes", "toigo_male_suit_3.mhclo"),
        }),
    },
    "female": {
        "unity_name": "TeacherFemale",
        "macro": {"gender": 0.0, "age": 0.6, "muscle": 0.45, "weight": 0.5,
                  "height": 0.65, "proportions": 0.6, "cupsize": 0.45, "firmness": 0.5,
                  "race": {"asian": 0.4, "caucasian": 0.58, "african": 0.02}},
        "skin": "toigo_light_skin_female_bronze.mhmat",
        "assets": dict(_COMMON_ASSETS, **{
            "eyebrows": ("eyebrows", "eyebrow010.mhclo"),
            "eyelashes": ("eyelashes", "eyelashes02.mhclo"),
            "dress": ("clothes", "toigo_fisherman_sweater.mhclo"),
        }),
    },
}

# ---------------------------------------------------------------- materyaller ve atlas düzeni
# Kaynak parça: MPFB materyal adından (veya nesne adından) türetilir.
def part_of(material_name, object_name):
    m = (material_name or "").lower()
    if object_name == "Headscarf":
        return "scarf"
    if object_name == "Earrings":
        return "silver"
    for key, part in (("body", "skin"), ("eyebrow", "eyebrows"), ("eyelash", "eyelashes"),
                      ("high-poly", "eyes"), ("low-poly", "eyes"), ("teeth", "teeth"), ("tongue", "tongue"),
                      ("short", "hair"), ("hair", "hair"), ("suit", "suit"), ("sweater", "dress")):
        if key in m:
            return part
    raise KeyError("parça bilinmiyor: %s / %s" % (material_name, object_name))


# materyal -> {parça: (u0, v0, u1, v1)} ; UV (0,0) sol alt
ATLAS = {
    "LOD0": {
        "Skin": {"skin": (0, 0, 1, 1)},
        "Cloth": {"suit": (0, 0, 1, 1), "dress": (0, 0, 1, 0.70), "scarf": (0, 0.70, 1, 1)},
        "Cards": {"hair": (0, 0.25, 1, 1), "eyebrows": (0, 0, 0.5, 0.25), "eyelashes": (0.5, 0, 1, 0.25)},
        "Misc": {"eyes": (0, 0.5, 0.5, 1), "teeth": (0.5, 0.5, 1, 1), "tongue": (0, 0, 0.5, 0.5),
                 "silver": (0.5, 0, 1, 0.5)},
    },
    "LOD1": {
        "SkinMisc": {"skin": (0, 0, 0.75, 1), "eyes": (0.75, 0.75, 1, 1), "teeth": (0.75, 0.5, 1, 0.75),
                     "tongue": (0.75, 0.25, 1, 0.5), "silver": (0.75, 0, 1, 0.25)},
        "Cloth": {"suit": (0, 0, 1, 1), "dress": (0, 0, 1, 0.70), "scarf": (0, 0.70, 1, 1)},
        "Cards": {"hair": (0, 0.25, 1, 1), "eyebrows": (0, 0, 0.5, 0.25), "eyelashes": (0.5, 0, 1, 0.25)},
    },
}
# Kartlar (saç/kaş/kirpik) alfa kesimli; diğerleri opak
ALPHA_CLIP_MATERIALS = {"Cards"}


def material_for(lod, part):
    for mat, parts in ATLAS[lod].items():
        if part in parts:
            return mat
    raise KeyError((lod, part))


def variant_dir(who):
    """Varyant çıktıları: Art/Variants/<A|B>/<Ad>/ (FBX, Textures/, .blend, rapor)."""
    return os.path.join(repo_root(), "Art", "Variants", STYLES[STYLE]["code"], CHARACTERS[who]["unity_name"])


def texture_dir(who):
    return os.path.join(variant_dir(who), "Textures")


def model_dir(who):
    return variant_dir(who)


def previews_dir():
    return os.path.join(repo_root(), "docs", "previews", STYLES[STYLE]["code"])


def repo_root():
    return os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def material_name(who, lod, mat):
    """Unity'deki materyal adı = doku ön eki, ör. TeacherMale_LOD0_Skin."""
    return "%s_%s_%s" % (CHARACTERS[who]["unity_name"], lod, mat)
