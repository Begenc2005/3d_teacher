"""12 jest klibinin tarifi (kılavuz bölüm 6). Adlar TeacherNames.cs ile birebir.

Koordinatlar: karakter -Y'ye bakar (Blender), +X karakterin solu = izleyicinin sağı, Z yukarı.
Tahta izleyiciye göre solda = karakterin sağında = -X.
Açılar derece: (eğim/pitch X: + öne, sapma/yaw Z: + karakterin soluna (izleyicinin sağına), yuvarlanma/roll Y).
head_damp: mocap baş/boyun dönüşlerinin ne kadarı kalır (bakışı GazeController yönetir).

mocap  : Rocketbox (MIT) kaynağı; seg = [(baş, son, kare_sayısı)] kaynak karelerinden yeniden örneklenir.
keys   : anahtar pozlar (kare, poz). Kollar IK ile: el bileği yerine avuç merkezi hedeflenir.
  "R"/"L": None = dinlenme kolu (idle), yoksa dict(pos, fwd, palm, pole, fingers, space)
    pos   avuç merkezi; space="chest" ise Spine2 başına göre (göğüsle birlikte hareket eder), "world" dünya
    fwd   parmakların yönü, palm avuç içinin baktığı yön (dünya/göğüs eksenlerinde)
    pole  dirseğin gideceği yön (omuzdan uzak bir nokta, göğüs uzayında)
    fingers 0 = açık el (dinlenme iskeletindeki düz parmaklar), 1 = idle'daki gevşek parmaklar
  "spine"/"neck": (pitch, yaw, roll) toplam; omurgaya 0.3/0.3/0.4, boyun/başa 0.4/0.6 dağıtılır
  "smile": 0..1 mouthSmileLeft/Right (yalnız greet ve praise; kılavuz istisnası)
Her klip idle pozunda başlar ve biter (build_clips.py ilk/son karelerde idle'a kesin olarak bağlar).
"""

FPS = 30
IDLE_SOURCE = ("m_idle_breathe_03", 0, 135)  # idle pozu = bu bölümün ilk karesi

OPEN = 0.15
SOFT = 0.45   # gevşek açık el (parmaklar bitişik, hafif kıvrık)
RELAX = 0.85
# Faz 4d: uzanan/sunan el için Rocketbox rahat el pozu (idle kıvrımının %70'i: parmaklar bitişik, hafif kıvrık,
# başparmak gevşek); 0,15–0,45 gibi yarım açık değerler parmakları "pençe" gibi ayırıyordu. Parmaklar kameraya
# doğru değil öne-dışa bakar (önden bakışta kısalıp yumruk gibi görünmesin), avuç yukarı ve öğrenciye açık.
REACH_FINGERS = 0.7
# Faz 7d (inceleme): encourage'ın davetkâr açık eli eklem açılarıyla (build_clips.hand_pose): parmaklar neredeyse düz
# (MCP 5-15°, PIP 10-20°, DIP 5-10°, işaretten serçeye hafif artan), hafif ayrık (dinlenme açıklığının %60'ı), başparmak
# gevşek ve yana açık. REACH_FINGERS (idle kıvrımının %70'i) avuç yukarı dönünce parmakları pençe gibi kıvırıyordu.
HAND_POSES = {
    "offer": dict(flex={"Index": (8, 12, 6), "Middle": (10, 14, 7), "Ring": (12, 15, 8), "Pinky": (13, 16, 8)},
                  spread=0.6, thumb=0.3),
}

# Faz 4d: boşta kalan kol (diğer el jest yaparken) gövde yanında sarkar (build_clips.side_arm_spec): Rocketbox
# idle kaynağındaki kol, duruş uygulanmış; kıyafetten uzaklık (göğüs uzayı, m: x dışa, y öne, z yukarı) ve parmaklar
SIDE_OFS = (0.02, -0.02, 0.0)
SIDE_FINGERS = 1.0
# Kol anahtarlarında "side" = bu sarkan kol. Tek elli jestlerde diğer el önce yana iner, jest bitince birleşik
# ele döner; tek başına avuç yukarı bel önünde duran el ("garson tepsisi") yok.
SIDE = "side"

# Kalbe el (Türkmen saygı selamı): sağ el göğsün sol tarafına; geçişte el gövdenin önünden gelir.
HEART_R = dict(pos=(0.075, -0.24, 0.17), fwd=(0.75, 0.15, 0.65), palm=(-0.1, 1.0, -0.1), pole=(-0.65, -0.45, -0.4),
               fingers=0.5, space="chest")
HEART_VIA = dict(pos=(-0.08, -0.30, -0.06), fwd=(0.45, -0.45, 0.75), palm=(0.1, 0.9, 0.2), pole=(-0.6, 0.1, -0.5),
                 fingers=0.4, space="chest")
# Düşünme: sağ el avuç yukarı çeneyi altından tutar (parmaklar gevşek), baş hafif yukarı ve yana
CHIN_R = dict(pos=(0.0, -0.215, 0.31), fwd=(0.2, 0.25, 0.95), palm=(0.0, 1.0, -0.27), pole=(-0.3, -0.75, -0.6),
              fingers=3.2, space="chest")   # gevşek yumruk çenenin altında (düşünme); parmak yok ağız önünde
# Faz 4 (mocap düşünme): çene hedefi baş kemiğine göre (gövde mocap'ta geriye/yana yatsa da el çenede kalır)
CHIN_HEAD = dict(pos=(0.01, -0.22, -0.12), fwd=(0.2, 0.25, 0.95), palm=(0.0, 1.0, -0.27), pole=(-0.3, -0.75, -0.6),
                 fingers=2.6, space="head")
CHIN_VIA = dict(pos=(-0.10, -0.30, 0.02), fwd=(0.2, -0.6, 0.75), palm=(0.2, 0.9, 0.1), pole=(-0.5, 0.1, -0.6),
                fingers=0.8, space="chest")


# Anlatma: iki el göğüs altı önünde omuz genişliğinde, avuçlar yukarı-içe ve öğrenciye açık
# Faz 7d: avuçlar içe değil öğrenciye eğik, dirsekler gövdeye daha yakın (el sözleşmesi: avuç gövdeye dönmesin, ön kol
# burulması insan sınırında; eski palm=(±0.42, -0.25, 0.87), pole=(∓0.65, 0.3, -0.7))
EXPLAIN_R = dict(pos=(-0.14, -0.33, -0.06), fwd=(-0.3, -0.92, 0.22), palm=(0.22, -0.38, 0.9), pole=(-0.4, 0.3, -0.87),
                 fingers=SOFT, space="chest")
EXPLAIN_L = dict(pos=(0.14, -0.33, -0.06), fwd=(0.3, -0.92, 0.22), palm=(-0.22, -0.38, 0.9), pole=(0.4, 0.3, -0.87),
                 fingers=SOFT, space="chest")

# Faz 7d: talk_1'in ilk vuruşu (sol el göğüs önünde açılır) ve talk_3 (küçük simetrik açık avuçlar)
TALK1_L = dict(EXPLAIN_L, pos=(0.17, -0.35, 0.03))
TALK3_R = dict(EXPLAIN_R, pos=(-0.16, -0.35, 0.15))
TALK3_L = dict(EXPLAIN_L, pos=(0.16, -0.35, 0.15))


def _approve(z):
    """Onay: sağ el göğüs önünde, avuç yukarı ve öğrenciye dönük, parmaklar açık."""
    return dict(pos=(-0.12, -0.35, z), fwd=(-0.5, -0.68, 0.45), palm=(0.3, -0.45, 0.84), pole=(-0.6, 0.3, -0.4),
                fingers=REACH_FINGERS, space="chest")


def _reach(x, y, z):
    """Cesaretlendirme: sağ el öğrenciye açık ve davetkâr uzanır: avuç YUKARI ve hafif öğrenciye (supinasyon),
    parmaklar öğrenciye (öne, hafif aşağı ve dışa), başparmak dışa-yukarı, dirsek bükük ve gövde yanında, el göğüs
    altı hizasında. Faz 7d: eski tarif (parmaklar dışa-yukarı, avuç içe-yukarı) bileği 76° sapmaya zorluyordu;
    Faz 7c bilek sınırlı IK'sı sapmayı eli ön kol çevresinde ters çevirerek (pronasyon -114°) giderdi: el sırtı
    öğrenciye, parmaklar gövdeye döndü. Karın hizasında duran avuç-yukarı el "tepsi" sayılır (TeacherPalmTests):
    el göğüs kemiğinin (Spine2) üstünde tutulur."""
    return dict(pos=(x, y, z), fwd=(0.15, -0.97, -0.10), palm=(0.5, -0.27, 0.82), pole=(-0.1, -0.75, -0.65),
                fingers="offer", space="chest")


def _soothe(z):
    """Yatıştırma: iki el göğüs altında, avuçlar aşağı, parmaklar öne."""
    return {"R": dict(pos=(-0.12, -0.40, z + 0.09), fwd=(-0.15, -0.98, 0.05), palm=(0.1, 0.0, -1.0), pole=(-0.6, 0.3, -0.4),
                      fingers=SOFT, space="chest"),
            "L": dict(pos=(0.12, -0.40, z + 0.09), fwd=(0.15, -0.98, 0.05), palm=(-0.1, 0.0, -1.0), pole=(0.6, 0.3, -0.4),
                      fingers=SOFT, space="chest")}


# Faz 7: sınıf tahtası (sahnede gerçek nesne; Unity TeacherBoard.cs aynı sayıları kullanır, Unity'de (-x, z, -y)).
# Öğretmenin sağında (izleyicinin solunda), yüzü öğrenciye dönük dikey düzlem; y = düzlemin derinliği (+ geride).
# x0..x1, z0..z1: yeşil yüzey (çerçeve dışarıda, frame m). BOARD_POINT = gösterilen nokta (yüzeyde).
# Faz 7a: yüzey öğretmene doğru genişledi (iç kenar x1 -0.42 -> -0.22; Unity SurfaceX0 0.22)
# Faz 7c: tahta öğretmen düzleminin 70 cm gerisinde (öğretmen tahtanın önünde durur): point_board doğal mocap
# sunma hareketidir (kol/el IK'sı yok), el tahtaya hiçbir karede yaklaşmaz. Faz 7b'deki eli tahtadan uzak tutan
# IK hedefi (BOARD_CLEAR, POINT_BOARD_R) kaldırıldı.
BOARD = dict(x0=-1.75, x1=-0.22, z0=0.92, z1=1.82, y=0.70, frame=0.045, depth=0.03)
BOARD_POINT = (-0.95, 0.70, 1.40)
# Gözler tahtaya bu normalleştirilmiş zaman aralığında bakar (klip karesi / son kare); baş klipte döner
POINT_BOARD_LOOK = (0.08, 0.52)

# Faz 4: öğretmen duruşu (tüm kliplere): omuzlar aşağı/geride, göğüs açık, baş dik (derece)
POSTURE = {"shoulder_down": 3.0, "shoulder_back": 4.0, "chest_open": -2.0, "head_level": 1.0}
# idle_breathe katmanlı mikro hareket genlikleri (derece; periyotlar döngüye tam bölünür)
MICRO = {"sway_roll": 0.8, "sway_yaw": 0.7, "sway_pitch": 0.5, "shoulder_breath": 1.2,
         "head_pitch": 1.0, "head_yaw": 1.5, "head_roll": 0.8}
# Dinlenme: eller önde, bel hizasında birleşik. Faz 4b: bir el diğerini tutar (üst üste duran düz eller değil):
# sol avuç yukarı-içe bakar, parmakları sağa doğru kıvrılıp sağ elin dış kenarını sarar; sağ el avuç aşağı-içe,
# sol avucun içine oturur, parmakları gevşek kıvrık sol elin üstünden aşar.
CLASP = {"R": dict(pos=(-0.01, -0.315, -0.14), fwd=(0.8, -0.35, -0.32), palm=(0.05, 0.55, -0.83),
                   pole=(-0.9, 0.4, -0.35), fingers=1.2, space="chest"),
         "L": dict(pos=(0.045, -0.305, -0.18), fwd=(-0.8, -0.35, -0.38), palm=(0.25, 0.6, 0.76),
                   pole=(0.85, 0.4, -0.4), fingers=1.55, space="chest")}

# tek başına duran sol el (düşünme)
REST_L = dict(pos=(0.15, -0.25, -0.17), fwd=(-0.3, -0.55, -0.78), palm=(-0.85, 0.35, 0.1), pole=(0.5, 0.4, -0.75),
              fingers=1.1, space="chest")

# Faz 4e: avuç koruması (build_clips.palm_guard). Karın hizasında (kalça - 5 cm .. Spine2) ve öbür elden ayrı
# (avuç merkezleri arası > apart m) duran el, avuç normali yataydan max_deg'den fazla yukarı bakıyorsa ön kol ekseni
# çevresinde içe çevrilir (zamanda yumuşatılmış). Ölçü iki karakterin avuç normalinin büyüğü; EditMode testi
# (TeacherPalmTests) 60° ve 0,3 sn'de uyarır, burada pay bırakılır.
PALM_GUARD = dict(max_deg=52.0, apart=0.10)
# Avuç normali, elin kendi eklem çerçevesinde (f: bilek->orta parmak kökü, a: serçe->işaret kökü (f'ye dik),
# u = f x a): bağlama pozunda el ağının (el kemiğine ağırlığı > 0,9 köşeler) en ince ekseni, işareti parmak
# kıvrımı yönünde (avuç içi). Tools/blender/anim/palm_normals.py ile bir kez ölçüldü; tanım olarak sabit, Unity
# TeacherPalmTests aynı sayıları kullanır (en ince eksen köşe kümesine duyarlı: yeniden ölçülmez).
PALM_NF = {"male": {"Left": (-0.349, 0.314, 0.883), "Right": (-0.165, 0.178, -0.970)},
           "female": {"Left": (-0.470, 0.427, 0.773), "Right": (-0.122, 0.130, -0.984)}}

# Faz 7c: bilek insan sınırı (doğal dinlenme pozuna göre, derece): fleksiyon/ekstansiyon ve radyal/ulnar sapma
# knee'ye kadar aynen, üstü yumuşakça limit'e yaklaşır (build_clips.wrist_limit). Unity testi (çalışma anında, Humanoid
# yeniden hedeflemesi ve ArmHelperBones sonrası) fleks 60°, sapma 25°'de uyarır: burada pay bırakılır.
WRIST_LIMIT = dict(flex=48.0, flex_knee=30.0, dev=18.0, dev_knee=10.0)

# Faz 7d: el yönü sözleşmesi (build_clips.hand_contract; Unity HandSemantics.ContractFor ile aynı türler).
# open: avuç yukarı ve/veya öğrenciye (n·yukarı + n·kamera > 0,3), asla gövdeye/aşağı; present: avuç kameraya/tahtaya
# açık sunar; offer (encourage): avuç YUKARI (n·yukarı >= offer_up) ve hafif öğrenciye (n·kamera >= offer_cam).
# Diğerleri (rest/heart/chin) yalnız ön kol burulma sınırı ve kareden kareye sıçrama denetimi alır.
# Ön kol burulması (pronasyon -/supinasyon +, avuç içe = 0) tüm kliplerde |burulma| <= twist, kare başına <= step.
HAND_CONTRACT = {"explain": "open", "encourage": "offer", "praise": "open", "talk_1": "open", "talk_2": "open",
                 "talk_3": "open", "point_board": "present", "greet": "heart", "think": "chin"}
# Jest karesi ("ana kare", sözleşmenin denetlendiği tutuş): el idle konumundan en uzak noktasının hold_d katından uzakta,
# idle yüksekliğinin hold_z m'den fazla altında değil ve hızı hold_v m/s'nin altında (geçişler değil duruşlar).
# Sınırlar Unity testinden paylı (test: burulma 90, adım 15, avuç·yukarı+kamera 0,3, avuç·gövde 0,5, avuç·aşağı 0,5;
# tepsi 60° ve 0,3 sn duruş). Burulma dirsek bükükken geometrik menteşeye göre ölçülür (Unity Humanoid dirseği saf
# menteşedir). runtime_step: Unity'de jest katmanı layer_fade sn'de açılıp klibin sonuna cross_fade sn kala kapanır
# (GestureController); bu geçişte görünen burulma idle + ağırlık * (klip - idle) olur ve hareket hızlanır: o da
# kare başına runtime_step ile sınırlanır. tray: duran (tray_v m/s altında en az tray_n kare) el için avuç
# yükselişi üst sınırı.
HAND_LIMIT = dict(twist=80.0, step=12.0, runtime_step=11.0, layer_fade=0.35, cross_fade=0.3, open=0.55, body=0.38,
                  down=0.35, present=0.45, tray=52.0, tray_v=0.18, tray_n=7, hold_d=0.5, hold_z=0.05, hold_v=0.35,
                  flex=28.0, flex_turn=30.0, offer_up=0.7, offer_cam=0.1, offer_flex=8.0)

# el bu yüksekliğin (m) altına inerken birleşik-el pozuna karışır: (tam karışım, başlangıç)
LOW_Z = (1.03, 1.13)

CLIPS = {
    "idle_breathe": dict(kind="idle", src="m_idle_breathe_03", seg=[(0, 135, 135)], loop=True, hands=CLASP,
                         head_damp=0.7),
    # Faz 7d: kaynakta sol el ilk vuruşta göğse dokunuyor, ikincide omuz önünde avucu geriye-içe çeviriyordu (avuç
    # gövdeye, el sözleşmesine aykırı): bu iki vuruşta el göğüs önünde avuç yukarı-öğrenciye açılır, son vuruş
    # (öğrenciye uzanan açık avuç) mocap'teki gibi
    "talk_1": dict(kind="mocap", src="m_gestic_talk_relaxed_01", seg=[(175, 290, 105)], loop=True, head_damp=0.6,
                   low_to_clasp=True, edge=16, ik_edge=True,
                   # Faz 7d: sol el kaynakta 62-86. karelerde düz kolla sarkıyor (Unity'de 106° burulma, 23° sıçrama);
                   # IK uzun tutulur, dirsek bükük kalır
                   arm_ik={"L": (TALK1_L, [(0, 0.0), (6, 0.0), (16, 0.9), (80, 0.9), (94, 0.0)])}),
    # Faz 4e: kaynakta eller bütün klip boyunca alçakta; kısmi birleşik-el karışımı sol eli tek başına avuç
    # yukarı ("tepsi") bırakıyordu. Eller dinlenmedeki gibi birleşik kalır, konuşma gövde/omuz/baştan gelir.
    "talk_2": dict(kind="mocap", src="m_gestic_talk_neutral_01", seg=[(10, 125, 105)], loop=True, head_damp=0.6,
                   hands=CLASP, edge=16),
    # Faz 7d: kaynakta iki ön kol karın önünde üst üste yatay (avuçlar gövdeye/birbirine): iki el omuz genişliğinden
    # biraz dar, avuçlar yukarı-öğrenciye açık küçük simetrik anlatım, göğüs altı hizasında (karın önünde duran avuç
    # yukarı el "tepsi" olur, TeacherPalmTests); mocap %15 kalır (vuruşlar, canlılık). Döngü klibi: kaynağın ilk/son karesi de
    # kollar kavuşuk, IK bütün klip boyunca aynı ağırlıkta (döngü dikişi korunur); ik_edge: uçlarda idle kol
    # tarifinden IK hedefine geçiş (eklem ara değerinde kol düzleşip gövdenin önünden çaprazlamasına uzanıyordu)
    "talk_3": dict(kind="mocap", src="m_gestic_talk_neutral_03", seg=[(530, 640, 105)], loop=True, head_damp=0.6,
                   low_to_clasp=True, edge=16, ik_edge=True,
                   arm_ik={"R": (TALK3_R, [(0, 0.85), (105, 0.85)]), "L": (TALK3_L, [(0, 0.85), (105, 0.85)])}),
    "listen": dict(kind="mocap", src="m_gestic_listen_neutral_01", seg=[(160, 250, 90)], loop=True, head_damp=0.25,
                   hands=CLASP,
                   head=[(0, (0, 0, 0)), (30, (2, 3, 6)), (60, (1, 2, 5)), (90, (0, 0, 0))], edge=16),
    # Düşünme (mocap, kadın oyuncu): el çeneye gelir, baş hafif yana eğik ve yukarı; diğer kol gövdeyi sarar.
    # Zaman eğrisi: uzanma 0,55 sn, çenede bekleme (kaynakta 3,3 sn) 1 sn'ye sıkışır, dönüş 0,5 sn
    "think": dict(kind="mocap", src="f_gestic_thoughtful_01", warp=[(0, 34), (17, 84), (44, 186), (60, 222)],
                  head_damp=0.85, head=[(0, (0, 0, 0)), (20, (-4, -3, 0)), (44, (-5, -4, 0)), (60, (0, 0, 0))],
                  low_to_clasp=True, edge=14,
                  arm_ik={"R": (CHIN_HEAD, [(0, 0.0), (8, 0.25), (17, 1.0), (44, 1.0), (55, 0.3), (60, 0.0)]),
                          # Faz 4c: kaynaktaki sol yumruk (gövdeyi saran kol) yerine el bel önünde gevşek durur
                          "L": (dict(REST_L, fingers=0.6), [(0, 0.0), (10, 1.0), (50, 1.0), (60, 0.0)])}),
    # Baş sallama (mocap): tek, yumuşak «evet»
    "nod": dict(kind="mocap", src="m_gestic_listen_accept_01", seg=[(18, 58, 30)], head_damp=1.0, edge=6,
                hands=CLASP),
    # Faz 7c: tahtayı gösterme = doğal mocap sunma hareketi (açık avuç, dirsek hafif bükük, omuz doğal), kol ve el
    # mocap'teki gibi: tahta öğretmenin 70 cm gerisinde olduğundan kol/el IK'sı, kol genliği kısma ya da nişan yok
    # (el tahtadan ~50 cm uzakta kalır). Yalnızca gövde ve baş tahtaya döner (gözler: GazeController,
    # POINT_BOARD_LOOK). Kadraj düzeltmesi (fit_frame) yok: kamera kadrajı klip sınırlarından hesaplanır (TeacherFraming).
    "point_board": dict(kind="mocap", src="m_gestic_presentation_right_01",
                        warp=[(0, 20), (27, 70), (58, 100), (76, 128), (90, 150)], head_damp=0.3,
                        edge=16, torso_damp=0.35, fit=False,
                        # Faz 7d: kaynakta sol avuç idle'a dönerken 2 karede ~50° dönüyor (Unity'de burulma sıçraması)
                        arm_smooth={"L": (58, 86, 3.0)},
                        # sol kol düz sarkmasın: düzden bükülürken Unity'de burulma sıçrıyordu (kare 82: 16°)
                        min_bend={"L": 26.0},
                        spine=[(0, (0, 0, 0)), (20, (1, -18, 0)), (63, (1, -18, 0)), (83, (0, 0, 0)), (90, (0, 0, 0))],
                        head=[(0, (0, 0, 0)), (9, (0, -26, 0)), (20, (-2, -56, 0)), (43, (-2, -56, 0)), (56, (0, -6, 0)),
                              (90, (0, 0, 0))]),
    # Açıklama (mocap, kadın oyuncu): iki avuç açık, göğüs önünde açıklayıcı jest
    # Faz 4b: mocap'te bilekler göğüs önünde çapraz geçiyordu (ön kol gövdeye 25-27 mm giriyordu); iki avuç
    # yukarı-içe açık, eller omuz genişliğinde ayrı "şöyle düşünün" anlatımı. Mocap %20 kalır (canlılık).
    "explain": dict(kind="mocap", src="f_gestic_talk_self-assured_02", warp=[(0, 150), (40, 190), (75, 232)],
                    head_damp=0.6, low_to_clasp=True, edge=14,
                    arm_ik={"R": (EXPLAIN_R, [(0, 0.0), (14, 0.8), (62, 0.8), (75, 0.0)]),
                            "L": (EXPLAIN_L, [(0, 0.0), (18, 0.8), (60, 0.8), (75, 0.0)])}),
    # Övgü (mocap + gülümseme + iki baş onayı): sağ el avuç yukarı-öne öğrenciye açılır
    "praise": dict(kind="mocap", src="f_gestic_talk_self-assured_02", warp=[(0, 248), (30, 280), (60, 318)],
                   head_damp=0.5, low_to_clasp=True, edge=12,
                   # Faz 7d: sol avuç kaynakta 11. karede bir karede ~37° dönüyor (birleşik elden yana sarkarken)
                   arm_smooth={"L": (2, 24, 2.5)},
                   head=[(0, (0, 0, 0)), (14, (2, 0, 0)), (22, (5, 0, 0)), (30, (0, 0, 0)), (37, (4, 0, 0)),
                         (46, (0, 0, 0)), (60, (0, 0, 0))],
                   smile=[(0, 0.0), (12, 0.8), (22, 0.9), (46, 0.9), (60, 0.0)],
                   # Faz 4d: tek elli övgü: sağ el sunar (rahat el), sol kol yana sarkar
                   arm_ik={"R": (_approve(-0.02), [(0, 0.0), (10, 0.5), (18, 1.0), (44, 1.0), (60, 0.0)]),
                           "L": (SIDE, [(0, 0.0), (14, 1.0), (46, 1.0), (60, 0.0)])}),
    "greet": dict(kind="keys", frames=60, keys=[
        (0, {}),
        (8, {"R": HEART_VIA, "smile": 0.3}),
        (17, {"R": HEART_R, "smile": 0.6}),
        (27, {"R": HEART_R, "spine": (5, 0, 0), "neck": (7, 0, 0), "smile": 0.7}),
        (39, {"R": HEART_R, "spine": (5, 0, 0), "neck": (7, 0, 0), "smile": 0.7}),
        (48, {"R": HEART_R, "neck": (2, 0, 0), "smile": 0.5}),
        (53, {"R": HEART_VIA, "smile": 0.3}),
        (60, {}),
    ], arm_keys={"L": [(0, None), (3, None), (18, SIDE), (44, SIDE), (58, None), (60, None)]}),
    # Cesaretlendirme (kılavuz: öne doğru yumuşak eğilme): gövde hafif öne, baş hafif yana eğik ve öğrenciye dönük;
    # sağ el bel-göğüs arasından yumuşakça öğrenciye uzanır (avuç yukarı-öne, "yapabilirsin"), kısa bir bekleyiş ve
    # küçük ikinci vurgu; sol kol yana sarkar (Faz 4d)
    "encourage": dict(kind="keys", frames=60, keys=[
        (0, {}),
        # Faz 7d (inceleme): yaklaşırken avuç erkenden yukarı-öğrenciye döner (parmaklar yukarı savrulmaz)
        (10, {"spine": (5.4, 0, 0), "neck": (-2.4, 0, 3.4), "smile": 0.34,
              "R": dict(_reach(-0.22, -0.38, -0.04), fwd=(0.1, -0.93, -0.35), palm=(0.55, -0.3, 0.78))}),
        # Faz 7d (inceleme 2): telefon kamerası el hizasında (~1.27 m); avucun öğrenciye hafif dönüşü bilek
        # ekstansiyonundan değil gövdenin 2° fazla öne eğilişinden gelir (bilek <= ~18°, dirsek 108-120°)
        (16, {"spine": (7, 0, 0), "neck": (-3, 0, 5), "R": _reach(-0.24, -0.478, 0.068), "smile": 0.5}),
        (27, {"spine": (9, 0, 0), "neck": (-4, 0, 6), "R": _reach(-0.24, -0.483, 0.068), "smile": 0.7}),
        (36, {"spine": (8, 0, 0), "neck": (-3, 0, 6), "R": _reach(-0.24, -0.483, 0.063), "smile": 0.7}),
        (46, {"spine": (7, 0, 0), "neck": (-3, 0, 5), "R": _reach(-0.24, -0.483, 0.068), "smile": 0.6}),
        (60, {}),
    ], arm_keys={"L": [(0, None), (3, None), (17, SIDE), (42, SIDE), (58, None), (60, None)]}),
}

# Faz 4c: öğretmen çoğunlukla öğrenciye (kameraya) bakar. Başın aşağı eğimi (dinlenme pozuna göre, derece)
# GAZE_LIFT["limit"]'in altına indiğinde fazlası GAZE_LIFT["keep"] oranına sıkıştırılır (boyun %40, baş %60).
# Unity'de GazeController baş ve gözleri ayrıca kameraya çevirir. Muaf: tahtaya bakış, baş sallama, düşünme.
GAZE_LIFT = {"limit": -9.0, "keep": 0.3, "skip": ["point_board", "nod", "think"]}

LOOPING = ["idle_breathe", "talk_1", "talk_2", "talk_3", "listen"]
SMILE_CLIPS = ["greet", "praise"]
