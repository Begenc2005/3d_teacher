"""IPA fonem -> vizem kodu eşlemesi (docs/kilavuz.md bölüm 4 tablosu).

Sunucuda da kullanılabilir: yalnızca standart kütüphane. Vizem kodları paket formatındaki gibidir
("sil", "PP", "FF", "TH", "DD", "kk", "CH", "SS", "nn", "RR", "aa", "E", "ih", "oh", "ou").

Dil farkları:
- Türkmence (tk): s/z dişler arası söylenir ([θ], [ð]); kılavuz bunları SS'ye eşler (TH: "—").
  y = [ɯ] ve ý = [j] -> ih; ü = [y] -> ou; ö = [ø] -> oh; ä = [æ] -> aa; w = [w]/[β] -> FF.
- Rusça (ru): yumuşak ünsüzler (tʲ, dʲ, lʲ ...) sertleriyle aynı vizem; щ [ɕː] -> CH; ы [ɨ] -> ih.
- İngilizce (en): th [θ ð] -> TH; w -> ou (kılavuz: "u, w").
"""

VISEMES = ("sil", "PP", "FF", "TH", "DD", "kk", "CH", "SS", "nn", "RR", "aa", "E", "ih", "oh", "ou")

# Taban eşleme (tüm diller). Anahtarlar sadeleştirilmiş IPA (bkz. normalize).
_BASE = {
    # dudak
    "p": "PP", "b": "PP", "m": "PP", "ɱ": "FF",
    "f": "FF", "v": "FF", "β": "FF", "ʋ": "FF",
    # dişler arası
    "θ": "TH", "ð": "TH",
    # dil ucu: t, d, l
    "t": "DD", "d": "DD", "l": "DD", "ɫ": "DD", "ɾ": "RR", "ʎ": "DD",
    # damak/gırtlak
    "k": "kk", "g": "kk", "ɡ": "kk", "q": "kk", "x": "kk", "ɣ": "kk", "χ": "kk", "h": "kk", "ɦ": "kk",
    "ŋ": "kk", "ʔ": "sil",
    # ç, j, ş, ž
    "tʃ": "CH", "dʒ": "CH", "ʃ": "CH", "ʒ": "CH", "ɕ": "CH", "ʑ": "CH", "ʂ": "CH", "ʐ": "CH",
    "tɕ": "CH", "dʑ": "CH", "c": "CH", "ɟ": "CH",
    # s, z, ц
    "s": "SS", "z": "SS", "ts": "SS", "dz": "SS",
    # n
    "n": "nn", "ɲ": "nn", "ɳ": "nn",
    # r
    "r": "RR", "ɹ": "RR", "ʁ": "RR", "ɻ": "RR",
    # ünlüler
    "a": "aa", "ɑ": "aa", "æ": "aa", "ä": "aa", "ɐ": "aa", "ʌ": "aa", "ɒ": "oh",
    "e": "E", "ɛ": "E", "ə": "E", "ɜ": "E", "œ": "E",
    "i": "ih", "ɪ": "ih", "ɨ": "ih", "ɯ": "ih", "j": "ih", "ɘ": "ih",
    "o": "oh", "ɔ": "oh", "ø": "oh", "ɵ": "oh",
    "u": "ou", "ʊ": "ou", "ʉ": "ou", "y": "ou", "ʏ": "ou", "w": "ou",
}

_LANG = {
    "tk": {"θ": "SS", "ð": "SS", "w": "FF"},
    "ru": {},
    "en": {},
    "tr": {"w": "FF"},
}

# Kaldırılan işaretler: vurgu, uzunluk, damaksıllaşma, nefes, hece sınırı, yarı uzun, bağ.
_STRIP = "ˈˌːˑʲʷʰ̥̩̯̃̊͡‿.-_'|"


def normalize(ph):
    """espeak-ng IPA çıktısını sadeleştirir: 'ˈaː' -> 'a', 'tʲ' -> 't', 't͡ʃ' -> 'tʃ'."""
    if ph is None:
        return ""
    out = "".join(ch for ch in ph if ch not in _STRIP)
    return out.strip()


def to_viseme(ph, lang="tk"):
    """Tek fonem -> vizem kodu. Bilinmeyen/boş -> 'sil'."""
    p = normalize(ph)
    if not p:
        return "sil"
    table = _LANG.get(lang, {})
    for cand in (p, p[:2], p[:1]):
        if cand in table:
            return table[cand]
        if cand in _BASE:
            return _BASE[cand]
    # çift ünlü (diftong): ilk öğe belirler
    for ch in p:
        if ch in table:
            return table[ch]
        if ch in _BASE:
            return _BASE[ch]
    return "sil"
