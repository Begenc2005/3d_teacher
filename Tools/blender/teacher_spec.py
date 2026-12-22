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
    # "u": dudaklar öne çıkıp büzülür, açıklık küçük ve yuvarlak; çene neredeyse kapalı (diş görünmez)
    "viseme_ou": {"jawOpen": 0.05, "mouthPucker": 1.35, "mouthFunnel": 0.22},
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
REST_FACE = {"mouthSmileLeft": 0.2, "mouthSmileRight": 0.2, "eyeSquintLeft": 0.08, "eyeSquintRight": 0.08,
             "browInnerUp": 0.06}
# Faz 4: nötr yüze pişirilen ifade (C3; bütün şekil anahtarlarına aynı kayma eklenir, şekil farkları korunur).
# Kadın: Unity'de kaşların iç uçları alçak ve kapaklar ağır görünüyordu (sert bakış). İç ve dış kaş hafif
# yukarı, dinlenme kısıklığı (Unity'deki restSquint) kadında sıfırlanır.
# Faz 4b (kadın, "sıcak, güler yüzlü öğretmen"): kaşların iç ucu belirgin yukarı, dinlenmede kapalı ağızlı
# gülümseme (mouthSmile tarifi yanağı da kaldırır: cheekSquint + hafif eyeSquint); Unity'deki dinlenme
# gülümsemesi (0,2) bunun üstüne eklenir.
# Faz 6: kadın kullanıcının seçtiği görünüme (docs/previews/final, 5f1202c "Kadın 3") döndü; pişirme yok.
NEUTRAL_BAKE = {}
# Faz 4d (kadın): 0,55 pişmiş gülümseme + Unity dinlenme gülümsemesi (0,2) yarım profilde uzak ağız köşesini fazla
# kaldırıyor, sırıtma gibi görünüyordu: 0,40. Şekiller ayna simetrik (L = R).
# Faz 4d (C2): dudak bölgesinin pürüzsüzlük artışı (ıslak dudak); kadında azaltıldı, yoksa 0,18
LIP_GLOSS = {}   # Faz 6: kadında da varsayılan (5f1202c)
# Faz 4d (C2; kadın): yan dişler gölgede (textures.teeth_shade). inner/outer: ağız ortasından yanal uzaklık (m),
# dark: en yanda koyulaşma oranı. Ön kesiciler (konuşmada görünen) aynı kalır.
TEETH_SHADE = {}   # Faz 6: kadında kapalı (5f1202c)
# Faz 4c (C2; erkek): saç kabuğunun açık kenarlarında (tepe/arka pul kartlar, ense) alfa bu kadar piksel (2048'lik
# saç dokusunda) boyunca yumuşakça sıfıra iner: yakın planda siluet köşeli görünmesin (textures.feather_open_borders)
HAIR_EDGE_FEATHER_PX = {"male": 22}
# Faz 4d (C2; erkek): alın saç çizgisi (textures._symmetric_hairline). Önceki 14 mm geçiş + piksel gürültüsü Unity
# yakın planında yırtık/tırtıklı kenar gibi görünüyordu. width: yumuşak geçiş (m), wave: geniş ölçekli dalga
# genliği (m), tip/tip_deg: saç çizgisine dik tel uçlarının genliği (m) ve aralığı (derece). Unity'de alfa >= 0,85
# opak çekirdek olduğundan tel uçları çekirdek kenarını testere dişi yapar: 0.
HAIRLINE_SOFT = {"male": {"width": 0.020, "wave": 0.0012, "tip": 0.0, "tip_deg": 0.8},
                 # Faz 4e (C2; kadın, başörtüsü altındaki açık ön saç kabuğu, textures.haircap_part): eskiden
                 # alfa ikiliydi (tel gürültüsüyle 0,5-3 mm oynayan kenar) ve çizginin altına alfa kesimli kısa
                 # teller iniyordu: önden yakın planda testere dişi. Şimdi alfa saç çizgisinden geriye uzaklığın
                 # düzgün bir fonksiyonu; center: alfa 0,5 noktası (m, geriye), width: geçiş (m), wave: geniş
                 # ölçekli dalga genliği (m, ~3 cm periyot); kısa teller yalnız opak bölgede renk olarak kalır.
                 "female": {"width": 0.012, "wave": 0.0008, "center": -0.005}}
# Faz 4b (C3; kadın): kaş kartlarının iç ucu doğrudan kaldırılır (m). browInnerUp şekli kaş kartlarını çok az
# oynatıyor; Unity yakın planında iç uçlar burna doğru inip "V" (sert bakış) çiziyordu. Kaldırma iç uçta tam,
# kaşın dış üçte birinde sıfır; bütün şekil anahtarlarına aynı kayma eklenir.
BROW_INNER_LIFT = {}   # Faz 6: kadında kapalı (5f1202c)
# Faz 6: kadının görünümü. "ref": 5f1202c (docs/previews/final, kullanıcının seçtiği "C orta Kadın 3") vücudu,
# yüzü ve elbisesi; Faz 4/5a/5b/5c'nin kadın vücut/elbise değişiklikleri (dökümlü bol kesim drape.loosen, Faz 5b
# omuz şekli shoulder.py, elbise dokusunda kıvrım/dikiş/ezik kadife) uygulanmaz. Etek uzatması (drape.extend_skirt)
# kalır: model Faz 4'ten beri kalçanın altından kesilir (dinlenmede eller önde). İskelet, dinlenme pozu, kol
# yardımcı kemikleri ve klipler aynı.
FEMALE_LOOK = "ref"
# Faz 4 (C3; erkek): ceket kolunun altında kalan gömlek yüzleri silinir (pozda ceketin dışına taşıp kolda
# beyaz üçgen görünüyordu); kol ucuna `margin` (m) kadar yakın olanlar ve manşet kalır.
COVERED_SHIRT = {"male": {"margin": 0.012}}
# Başörtüsü çakışma pozları (önizleme + check_scarf.py): (ad, [(kemik, dünya ekseni, derece)], kamera yaw, uzaklık)
_B = "mixamorig:"
SCARF_POSES = [
    ("turn_left_30", [(_B + "Neck", 'Z', 12), (_B + "Head", 'Z', 18)], 145, 0.9),
    ("turn_right_30", [(_B + "Neck", 'Z', -12), (_B + "Head", 'Z', -18)], -145, 0.9),
    ("nod_down_20", [(_B + "Neck", 'X', 8), (_B + "Head", 'X', 12)], 120, 0.9),
    ("tilt_back_15", [(_B + "Neck", 'X', -6), (_B + "Head", 'X', -9)], 120, 0.9),
    ("lean_fwd_turn", [(_B + "Spine1", 'X', 8), (_B + "Spine2", 'X', 6), (_B + "Neck", 'X', 6),
                       (_B + "Neck", 'Z', 10), (_B + "Head", 'Z', 15)], 140, 1.1),
    # sağ el havada (söz isteme / tahtanın üstünü gösterme)
    ("arm_raise", [(_B + "RightArm", 'Y', -110), (_B + "RightForeArm", 'Y', -20)], -150, 1.4),
    # point_board benzeri: sağ kol öne-yukarı, gövde ve baş tahtaya (izleyiciye göre sol) döner
    ("arm_point_turn", [(_B + "RightArm", 'Y', -55), (_B + "RightArm", 'X', -35),
                        (_B + "Spine2", 'Z', -10), (_B + "Neck", 'Z', -10), (_B + "Head", 'Z', -15)], -150, 1.3),
    # greet benzeri: sağ el göğse, baş hafif öne eğik
    ("hand_chest_nod", [(_B + "RightArm", 'Y', -60), (_B + "RightForeArm", 'Z', -95),
                        (_B + "Neck", 'X', 6), (_B + "Head", 'X', 8)], 160, 1.3),
]
# Faz 4: yeniden bağlama pozu (b2_rest_pose.py). Dereceler; kollar aşağı yönden ölçülür.
REST_POSE = {
    "arm_abduct": 8.0,        # üst kol dikeyden yana (omuzdan ~5–8°)
    "arm_forward": 3.0,       # üst kol hafif önde
    "elbow_bend": 14.0,       # dirsek hafif bükük (kilitli değil)
    "forearm_inward": 4.0,    # ön kol gövdeye doğru
    "wrist_inward": 2.0,
    "wrist_back": 4.0,
    "palm_in": 1.0,           # avuç normali: içe (uyluğa) ...
    "palm_back": 0.35,        # ... ve hafif geriye (başparmak önde)
    "clavicle_down": 3.0,     # omuz ucu aşağı
    "clavicle_back": 3.0,     # omuz ucu geri (göğüs açık)
    "smooth_iterations": 12,
    "smooth_factor": 0.5,
}
# Faz 4: model kalçanın bu kadar altından kesilir (telefon penceresinin alt kenarı z≈0,84'te: gövde ve dinlenmede
# önde birleşen eller pencerenin içinde, kesit pencerenin altında kalır).
CUT_BELOW_HIPS = 0.13
# Faz 6: B2'de kol A-pozundan indirilirken omuz başı kol yardımcısıyla (arm_helpers, yarım açı) değerlendirilir;
# kubbe/şişkin omuz gövde şekli değiştirilmeden giderilir. pad: eklemin üstündeki köşelerin köprücüğe dönen payı.
REST_ARM_HELPER = {"female": {"pad": 0.75}}
# Faz 8a: kadın gövdesi (body_shape.py, aşama A). u: leğen eklemi (0) ile göğüs omuru spine-2 (1) arası oran; top
# (göğüs altı) ve üstü sabit. side: yanlardan daralma oranı; front/back: ön/arka hattın içe çekilmesi (m).
BODY_SHAPE = {"female": {
    "top": 0.91,
    "side": [(-0.8, 0.06), (-0.3, 0.06), (0.15, 0.06), (0.45, 0.075), (0.78, 0.085)],
    "front": [(-0.8, 0.003), (-0.3, 0.006), (0.15, 0.016), (0.45, 0.022), (0.65, 0.016), (0.78, 0.011)],
    "back": [(-0.8, 0.005), (-0.3, 0.009), (-0.05, 0.010), (0.3, 0.003), (0.78, 0.004)],
}}
# Faz 7: omuz başı ağırlıklarının uzayda yumuşatılması (shoulder_weights.py; son .blend'e uygulanır, FBX yeniden
# yazılır). Kol ekleminden r_in içinde tam, r_out'ta sıfır; sigma: Gauss yarıçapı (m). Dinlenme şekli değişmez.
SHOULDER_SMOOTH = {"female": {"r_in": 0.08, "r_out": 0.17, "sigma": 0.045},
                   "male": {"r_in": 0.08, "r_out": 0.17, "sigma": 0.045}}
# Faz 6a: kadın elbisesinde yüzey pürüzsüzleştirme (surface_smooth.py, C3). Göğüs tepesindeki sivri uç ve gövdedeki
# tümsekler; hacim/siluet değişmez. torso_lo/hi: Hips+Spine* ağırlık toplamından bölge ağırlığı; edge_rings: kenardan
# (yaka, etek ucu, kol ağzı) bu kadar halka sabit; lambda/mu: Taubin; normal_*: yumuşak özel normaller.
SURFACE_SMOOTH = {"female": {"objects": ("Outfit",), "torso_lo": 0.80, "torso_hi": 0.98, "edge_rings": 1,
                             "hip_fade": (-0.02, 0.04), "iterations": 4, "iterations_lod1": 3, "lambda": 0.5, "mu": -0.53,
                             "apex_radius": 0.09, "apex_iterations": 10,
                             "normal_iterations": 3, "normal_blend": 1.0, "crease_deg": 60.0,
                             "normal_max_deg": 20.0}}
# Faz 8a1: belin altında kalça/etek silueti: elbise C3'te (iki LOD; hip_fair.py ızgara düzeltmesi + sil_fair.py
# siluet açı sınırlayıcı). Kalça derisi son ağda yok (B'de elbisenin altı silinir); A'da deriyi düzeltmek elbiseyi
# bele kadar değiştirdiği için (bel -%0,7) uygulanmaz. z: yerden (m); z_lock (bel, göbeğin 3,5 cm üstü) ve üstü
# değişmez; lock_taper boyunca kilidin altı özgüne yaklaşır. z_infl: yan ve arkada etek ucundan buraya kadar tek
# dışbükey yay; front_free_deg: önden bu açı içinde (karın/uyluk) yalnız yumuşatma. vol_band'da kesit alanı korunur
# (vol_gain: dışbükey zarfın küçülttüğü çevreyi dengeler). sil_*: 5 mm'lik siluet parçaları arası açı değişimi
# sil_L derece üstü cezalı; sil_sign: hattın bükülme yüksekliği (altı dışbükey, üstü içbükey); bel bandında (kilidin bel_band altı) kaydırma ±bel_tol.
HIP_FAIR = {"female": {
    "dtheta": 2.5, "dz": 0.0025, "z_lock": 1.153, "z_infl": 1.12, "lock_taper": 0.03,
    "sigma": 0.006, "smooth_len": 0.05, "front_free_deg": (35.0, 65.0),
    "waist_fit": 0.02, "waist_zone": (1.02, 1.10), "back_deg": (40.0, 70.0),
    "skirt_hold": (0.83, 0.86), "skirt_weight": 50.0,
    "vol_band": (0.87, 0.95), "vol_fade": 0.03, "vol_gain": 0.015,
    "hem_len": 0.035, "hem_round": 1.0, "hem_in": 0.005,
    "sil_L": 6.5, "sil_kappa": 1.0, "sil_margin": 0.006, "sil_rounds": 3, "sil_deg": (40.0, 70.0),
    "sil_sign": {"xl": 1.04, "xr": 1.04, "back": 1.05, "front": 0.90},
    "bel_band": 0.03, "bel_tol": 0.0003,
}}
# Faz 8a2: kalça inceltme (hip_slim.py; C3'te hip_fair'den sonra, iki LOD aynı alanla). Belin (z_lock) üstü
# değişmez. sx: z_full ve altında x'in (önden en) küçülme oranı; etek ucunda (z_hem) sx_hem (kalçadan aşağı düz ve
# hafif bol düşsün); sb: Hips kemiğinin arkasında kalan derinliğin küçülme oranı (popo), back_soft: arka rampanın
# yumuşak başlangıcı (m). z_full -> z_lock smoothstep ile sıfıra iner.
HIP_SLIM = {"female": {
    "z_lock": 1.153, "z_full": 0.90, "z_hem": 0.8286,
    "sx": 0.056, "sx_hem": 0.045, "sb": 0.085, "back_soft": 0.04,
}}
# Kadın elbisesi (drape.py): etek ve döküm (m, derece)
DRESS = {
    "ring_step": 0.035,      # etek halkaları arası
    # Faz 8a: etek kalçadan aşağı düz ve hafif bol düşer (çadır gibi açılmaz): A kesimi yok, bolluk ve kıvrım az,
    # her açıda yukarıdaki en geniş deri izlenir (skirt_straight). Eski: flare 0.03, kıvrım 0.008, bolluk 0.022.
    "flare": 0.0,            # etek A kesimi: 1 m inişte yarıçap artışı
    "hem_smooth": 6,         # alt kenar/etek birleşiminde düzleştirme adımı
    "skirt_folds": 9,        # etek kıvrım sayısı (çevrede)
    "skirt_fold": 0.004,     # kıvrım derinliği (m, etek altında)
    "skirt_ease": 0.012,     # kalça/uyluk derisinden en az bu kadar dışarıda
    "skirt_straight": True,
    "front_deg": 60.0,       # önde tam gergin döküm bölgesi (merkezden ±)
    "back_deg": 115.0,       # bunun ötesi arka
    "side_hang": 0.15,       # yanlarda gergin döküm payı (kollar gövdeye yakın)
    "back_hang": 0.85,
    "drape_fill": 0.8,       # gergin zarfa doğru dolgu oranı (1 = tam; bel ve göğüs altında hafif çizgi kalır)
    "drape_low": 0.0,        # gergin döküm zarfı kalça kemiğinin bu kadar üstünde biter
    "pit_drop": 0.07,        # yanlarda döküm omuz ekleminin bu kadar altından başlar (koltuk altı)
    "vertical_smooth": 0.035, # döküm hedefinin dikey Gauss yuvarlatması (m, sigma)
    "ease": 0.013,           # her yere bolluk (Faz 4b: göğüs/gövde daha bol, 6 -> 13 mm)
    # Faz 5a kol: deriden bolluk (omuzda -> bilekte), dirsekten yukarı genişleme eğimi, kesitin
    # yuvarlaklığı (0 = deriyi izler, 1 = tam yuvarlak), deriye en az boşluk
    "sleeve_ease_upper": 0.012,
    "sleeve_ease_lower": 0.010,
    "sleeve_taper": 0.03,
    "sleeve_round": 0.6,
    "sleeve_min_gap": 0.006,
    "collar_keep": 0.05,     # boyun kemiğinin bu kadar altına kadar yaka değişmez
    "relax_iters": 6,
}
# Faz 5b: kadın elbisesinde omuz hattı (shoulder.py, dinlenme pozunda; m, derece)
SHOULDER = {
    "slope_deg": 19.0,       # boyun dibinden omuz ucuna trapez hattı eğimi (önden)
    "corner_r": 0.03,       # akromiyon köşesinin yarıçapı (yumuşak ama belirgin)
    "arm_tilt": 0.14,        # köşeden aşağı yan çizgi: kolun dinlenme açısı (tan 8°)
    "neck_dx": 0.065,        # trapez hattının başı: omuz ekleminin bu kadar içi (yaka dışı)
    "side_ref_dz": 0.13,     # yan çizginin referansı: omuz ekleminin bu kadar altındaki kol dış yüzü
    "centre_dx": -0.01,      # eşleme merkezi (omuz eklemine göre)
    "centre_dz": -0.02,
    "radius": 0.16,          # etki bölgesi (merkezden)
    "inner": 0.075,
    "fade_deg": 20.0,        # açı aralığının uçlarında yumuşak geçiş
    "min_ratio": 0.8,
    "max_ratio": 1.3,
    "relax_iters": 3,        # eşlemeden sonra bölgede hafif Laplace (seyrek ağda faset kalmasın)
}
CORNEA_BULGE = 0.0014  # iris üzerindeki kornea kubbesi (m)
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

_B_EXTRA = [*_lr("eye-scale-incr", 0.8), ("nose-scale-horiz-decr", 0.35),
            ("nose-scale-vert-decr", 0.35), ("nose-scale-depth-decr", 0.35),
            ("nose-volume-decr", 0.35), ("nose-nostrils-width-decr", 0.3),
            ("head-scale-vert-incr", 0.18), ("head-scale-horiz-incr", 0.18),
            ("head-scale-depth-incr", 0.14), *_lr("cheek-bones-decr", 0.4),
            ("chin-bones-decr", 0.2), ("mouth-scale-horiz-decr", 0.1)]

STYLES = {
    "realistic": {"code": "A", "label": "gerçekçi-yumuşak", "targets": _SOFT, "skin_simplify": 0.0,
                  "iris_scale": 1.12, "eye_region_scale": 1.0},
    "stylized": {"code": "B", "label": "yarı stilize", "skin_simplify": 0.6, "iris_scale": 1.25,
                 "eye_region_scale": 1.18,
                 # A'ya ek: gözler ~%20 büyük, burun küçük ve sade, baş gövdeye göre hafif büyük
                 "targets": _SOFT + _B_EXTRA},
}


def target_weights(targets):
    """[(ad, w)] -> {ad: toplam w}. MPFB aynı adlı hedefi ikinci kez yüklerse ayrı anahtar ekler,
    etkisi toplanır; karışım bu toplamlar üzerinden yapılır."""
    out = {}
    for name, w in targets:
        out[name] = out.get(name, 0.0) + w
    return out


def mix_styles(a, b, k):
    """A ile B arasında tek katsayılı karışım (k=0 -> A, k=1 -> B). Sayısal değerler ve hedef
    ağırlıkları doğrusal karışır."""
    ta, tb = target_weights(STYLES[a]["targets"]), target_weights(STYLES[b]["targets"])
    targets = [(n, ta.get(n, 0.0) + k * (tb.get(n, 0.0) - ta.get(n, 0.0))) for n in sorted(set(ta) | set(tb))]
    out = {"targets": [(n, w) for n, w in targets if abs(w) > 1e-6]}
    for key in ("skin_simplify", "iris_scale", "eye_region_scale"):
        out[key] = STYLES[a][key] + k * (STYLES[b][key] - STYLES[a][key])
    return out


# C "orta": A ile B'nin karışımı. Tek katsayı: STYLE_MIX (0 = A, 1 = B; TEACHER_STYLE_MIX ile ince ayar).
# 0,5'te: göz bölgesi x1,09 (göz küresi ~%9 büyük), iris x1,185, burun B küçültmesinin yarısı,
# baş +%7–9, cilt ince ayrıntısı %30 yumuşatılmış.
STYLE_MIX = float(os.environ.get("TEACHER_STYLE_MIX", "0.5"))
STYLES["mid"] = dict(mix_styles("realistic", "stylized", STYLE_MIX), code="C", label="orta")

STYLE = os.environ.get("TEACHER_STYLE", "realistic")
if STYLE not in STYLES:
    raise ValueError("TEACHER_STYLE realistic|stylized|mid olmalı: " + STYLE)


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
        # Faz 4: kesim kalçanın altında (ceket daha uzun) -> kıyafet ve eller biraz daha seyrek (LOD0 ≤ 25.000)
        "budget": {"outfit": 0.5, "hands": 0.37},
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

# ---------------------------------------------------------------- yüz varyasyonları (Tools/blender/faces/*.json)
# TEACHER_FACE=male_2 gibi bir ad verilirse o dosya ilgili karakterin ayarlarının üzerine yazılır:
#   macro (yaş, etnik karışım ...), targets (stil hedeflerinin üzerine ada göre yazılır; 0 = kapat),
#   skin (kaynak doku + hedef ten), hair/eyebrows/eyelashes, iris rengi, sakal gölgesi vb.
FACES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "faces")
FACE_ID = os.environ.get("TEACHER_FACE", "") or None


def load_face(face_id):
    import json
    with open(os.path.join(FACES_DIR, face_id + ".json"), encoding="utf-8") as f:
        face = json.load(f)
    if face.get("id") != face_id:
        raise ValueError("yüz dosyasında id uyuşmuyor: %s" % face_id)
    if face["character"] not in CHARACTERS:
        raise ValueError("bilinmeyen karakter: %s" % face["character"])
    return face


FACE = load_face(FACE_ID) if FACE_ID else None
LOOK = {}   # yüz dosyasından gelen görünüm ayarları (doku aşaması kullanır)
if FACE:
    _cfg = CHARACTERS[FACE["character"]]
    _m = dict(_cfg["macro"])
    _m.update({k: v for k, v in FACE.get("macro", {}).items() if k != "race"})
    if "race" in FACE.get("macro", {}):
        _r = FACE["macro"]["race"]
        _t = sum(_r.values())
        _m["race"] = {k: v / _t for k, v in _r.items()}
    _cfg["macro"] = _m
    _cfg["assets"] = dict(_cfg["assets"])
    for _role in ("hair", "eyebrows", "eyelashes"):
        if _role in FACE:
            _cfg["assets"][_role] = (_role, FACE[_role])
    if "skin" in FACE:
        _cfg["skin"] = FACE["skin"]["source"]
    LOOK = FACE.get("look", {})


# ---------------------------------------------------------------- başörtüsü stilleri (Tools/blender/scarves/*.json)
# TEACHER_SCARF=s1|s2|s3 (build_all.sh --scarf). Her dosya bir stilin tüm parametreleridir (bkz. headscarf.py
# ve scarves/README.md).
SCARVES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scarves")
DEFAULT_SCARF = "s1"
SCARF_ID = os.environ.get("TEACHER_SCARF", "") or DEFAULT_SCARF


def load_scarf(scarf_id):
    import json
    with open(os.path.join(SCARVES_DIR, scarf_id + ".json"), encoding="utf-8") as f:
        cfg = json.load(f)
    if cfg.get("id") != scarf_id:
        raise ValueError("başörtüsü dosyasında id uyuşmuyor: %s" % scarf_id)
    return cfg


SCARF = load_scarf(SCARF_ID)


def style_targets():
    """Stil hedefleri + yüz dosyasının hedefleri (aynı ad: yüz dosyası kazanır)."""
    t = target_weights(STYLES[STYLE]["targets"])
    if FACE:
        for name, w in FACE.get("targets", {}).items():
            t[name] = w
    return [(n, w) for n, w in sorted(t.items()) if abs(w) > 1e-6]


# ---------------------------------------------------------------- materyaller ve atlas düzeni
# Kaynak parça: MPFB materyal adından (veya nesne adından) türetilir.
def part_of(material_name, object_name):
    m = (material_name or "").lower()
    if object_name == "Headscarf":
        return "scarf"
    if m == "haircap":
        return "haircap"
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
        "Cloth": {"suit": (0, 0, 1, 1), "dress": (0, 0, 1, 0.5), "scarf": (0, 0.5, 1, 1)},
        "Cards": {"hair": (0, 0.25, 1, 1), "haircap": (0, 0.25, 1, 1), "eyebrows": (0, 0, 0.5, 0.25),
                  "eyelashes": (0.5, 0, 1, 0.25)},
        "Misc": {"eyes": (0, 0.5, 0.5, 1), "teeth": (0.5, 0.5, 1, 1), "tongue": (0, 0, 0.5, 0.5),
                 "silver": (0.5, 0, 1, 0.5)},
    },
    "LOD1": {
        "SkinMisc": {"skin": (0, 0, 0.75, 1), "eyes": (0.75, 0.75, 1, 1), "teeth": (0.75, 0.5, 1, 0.75),
                     "tongue": (0.75, 0.25, 1, 0.5), "silver": (0.75, 0, 1, 0.25)},
        "Cloth": {"suit": (0, 0, 1, 1), "dress": (0, 0, 1, 0.5), "scarf": (0, 0.5, 1, 1)},
        "Cards": {"hair": (0, 0.25, 1, 1), "haircap": (0, 0.25, 1, 1), "eyebrows": (0, 0, 0.5, 0.25),
                  "eyelashes": (0.5, 0, 1, 0.25)},
    },
}
# Başörtüsü UV düzeni (parçanın kendi 0..1 alanında; atlasta Cloth'un üst yarısı, 2:1 piksel):
#   v >= band_v0: yüz kenarı şeridi (u = kenar boyunca, v 1 -> band_v0 kenardan içe ~BAND m)
#   v <  band_v0: geri kalan kumaş, açı korumalı (conformal) açılım, gerçek ölçek: 1 m = u_per_m / v_per_m
#   (2:1 alanda kare piksel: 0.85 * 2048 = 1.70 * 1024 = 1741 piksel/m).
# Şerit genişliği stile göre (SCARF["band_m"]); şeridin v payı genişlikle orantılı (1,6 cm -> 0,05).
SCARF_UV = {"band_v0": round(1.0 - 0.05 * SCARF["band_m"] / 0.016, 4), "band_m": SCARF["band_m"],
            "u_per_m": 0.85, "v_per_m": 1.70}
# Saç kabuğu (kadın, açık ön saç): v = HAIR_V_OFF + saç çizgisinden geriye uzaklık (m) * HAIR_V_PER_M
# (saç çizgisinin 12 mm altına kadar: yumuşak geçiş bölgesi)
HAIR_V_PER_M = 6.0
HAIR_V_OFF = 0.08
# Ön saç tutam kartları (alfa kesimli): parçanın v >= HAIR_CARD_V0 bölgesinde HAIR_CARD_TILES karo
# (kabuk v < HAIR_CARD_V0). Taranma yönü: |azimut| (derece) -> ayrımdan uzağa sapma açısı (derece; 0 = dik geriye)
HAIR_CARD_V0 = 0.5
HAIR_CARD_TILES = 6
HAIR_FLOW = [(0, 8.0), (15, 18.0), (30, 34.0), (40, 55.0), (48, 72.0), (60, 85.0)]
# Kartlar (saç/kaş/kirpik) alfa kesimli; diğerleri opak
ALPHA_CLIP_MATERIALS = {"Cards"}


def material_for(lod, part):
    for mat, parts in ATLAS[lod].items():
        if part in parts:
            return mat
    raise KeyError((lod, part))


# Başörtüsü stili açıkça verildiyse (TEACHER_SCARF, build_all.sh --scarf) kadın çıktıları stile göre ayrılır:
# Art/Variants/C/<yüz>/<stil>/TeacherFemale/, docs/previews/C/basortusu/<stil>/
SCARF_EXPLICIT = bool(os.environ.get("TEACHER_SCARF"))


def variant_dir(who):
    """Varyant çıktıları: Art/Variants/<A|B>/<Ad>/ ya da yüz varyasyonunda Art/Variants/C/<yüz>/[<stil>/]<Ad>/."""
    parts = [repo_root(), "Art", "Variants", STYLES[STYLE]["code"]]
    if FACE:
        parts.append(FACE_ID)
        if SCARF_EXPLICIT and who == "female":
            parts.append(SCARF_ID)
    return os.path.join(*parts, CHARACTERS[who]["unity_name"])


def texture_dir(who):
    return os.path.join(variant_dir(who), "Textures")


def model_dir(who):
    return variant_dir(who)


def previews_dir():
    """Önizleme/video klasörü. TEACHER_PREVIEWS_DIR verilirse oraya (ör. docs/previews/final: son karakterler)."""
    if os.environ.get("TEACHER_PREVIEWS_DIR"):
        return os.path.abspath(os.environ["TEACHER_PREVIEWS_DIR"])
    parts = [repo_root(), "docs", "previews", STYLES[STYLE]["code"]]
    if FACE and SCARF_EXPLICIT and FACE["character"] == "female":
        parts += ["basortusu", SCARF_ID]
    elif FACE:
        parts.append(FACE_ID)
    return os.path.join(*parts)


def repo_root():
    return os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def material_name(who, lod, mat):
    """Unity'deki materyal adı = doku ön eki, ör. TeacherMale_LOD0_Skin."""
    return "%s_%s_%s" % (CHARACTERS[who]["unity_name"], lod, mat)
