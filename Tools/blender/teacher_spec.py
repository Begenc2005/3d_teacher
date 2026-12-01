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

# visemes02 paketindeki dosya adı farklı olanlar (Meta "I/O/U" -> kılavuz "ih/oh/ou")
_VISEME_SOURCE = {"viseme_ih": "viseme_I", "viseme_oh": "viseme_O", "viseme_ou": "viseme_U"}


def face_shape_sources():
    """şekil adı -> (hedef klasörü, kaynak dosya adı)"""
    out = {}
    for v in VISEMES:
        out[v] = ("visemes", _VISEME_SOURCE.get(v, v))
    for e in EXPRESSIONS:
        out[e] = ("faceunits", e)
    return out


def mpfb_data():
    return os.path.expanduser("~/.config/blender/4.2/extensions/.user/user_default/mpfb/data")


# Vizem simetrisi için kaynak taraf (MPFB symmetrize_shape_key)
SYMMETRIZE_LEFT_TO_RIGHT = True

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
        "macro": {"gender": 1.0, "age": 0.56, "muscle": 0.55, "weight": 0.45, "height": 0.55,
                  "proportions": 0.6, "race": {"asian": 0.4, "caucasian": 0.58, "african": 0.02}},
        "skin": "toigo_light_skin_male_bronze.mhmat",
        "assets": dict(_COMMON_ASSETS, **{
            "hair": ("hair", "short04.mhclo"),
            "suit": ("clothes", "toigo_male_suit_3.mhclo"),
        }),
    },
    "female": {
        "unity_name": "TeacherFemale",
        "macro": {"gender": 0.0, "age": 0.56, "muscle": 0.45, "weight": 0.5,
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
                      ("short", "hair"), ("suit", "suit"), ("sweater", "dress")):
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


def texture_dir(who):
    return os.path.join(repo_root(), "Assets", "Characters", CHARACTERS[who]["unity_name"], "Textures")


def model_dir(who):
    return os.path.join(repo_root(), "Assets", "Characters", CHARACTERS[who]["unity_name"])


def repo_root():
    return os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def material_name(who, lod, mat):
    """Unity'deki materyal adı = doku ön eki, ör. TeacherMale_LOD0_Skin."""
    return "%s_%s_%s" % (CHARACTERS[who]["unity_name"], lod, mat)
