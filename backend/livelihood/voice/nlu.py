"""Deterministic language understanding for the livelihood assistant (English, Hindi, Hinglish).

Speech-to-text runs in the browser (Web Speech API). This module only turns the transcript into
structured slots. It is rule-based on purpose: it can only return values that the speaker actually
said (matched words are returned as evidence). If nothing matches, it returns nothing, and the
dialogue asks again instead of guessing.
"""
import re
import unicodedata

# Longer, more specific phrases first; each entry: (activity, [phrases])
ACTIVITY_LEXICON = [
    ("agri_labour", ["farm labour", "farm labor", "agricultural labour", "agriculture labour", "field labour",
                     "work on others' fields", "work in others fields", "khet mazdoori", "khet majduri", "khet me mazdoori",
                     "khetihar mazdoor", "खेत मजदूरी", "खेत में मजदूरी", "खेतिहर मजदूर", "खेत मजदूर", "कृषि मजदूर", "दूसरों के खेत"]),
    ("public_works", ["mgnrega", "nrega", "narega", "manrega", "job card", "मनरेगा", "नरेगा", "जॉब कार्ड"]),
    ("construction_labour", ["construction", "building work", "mason", "raj mistri", "rajmistri", "beldar", "site work",
                             "राजमिस्त्री", "राज मिस्त्री", "बेलदार", "निर्माण", "भवन"]),
    ("nonfarm_casual", ["brick kiln", "bhatta", "loading", "unloading", "hamali", "palledari", "daily wage", "dihadi",
                        "ईंट भट्टा", "भट्टा", "भट्ठा", "हमाली", "पल्लेदारी", "दिहाड़ी", "लोडिंग"]),
    ("dairy", ["dairy", "cow", "cows", "buffalo", "buffaloes", "milk", "doodh", "gaay", "gai", "bhains", "bhens",
               "दूध", "गाय", "भैंस", "डेयरी"]),
    ("small_livestock", ["goat", "goats", "sheep", "poultry", "chicken", "hen", "hens", "pig", "pigs", "bakri", "bakriyan",
                         "bhed", "murgi", "murgiyan", "suar", "बकरी", "बकरियां", "भेड़", "मुर्गी", "मुर्गियां", "सूअर"]),
    ("fishing", ["fishing", "fish", "machhli", "machli", "मछली", "मत्स्य"]),
    ("forest_produce", ["forest", "jungle", "tendu", "mahua", "firewood", "lac", "lakdi", "जंगल", "तेंदू", "महुआ", "लकड़ी", "वनोपज"]),
    ("tailoring", ["tailoring", "tailor", "stitching", "sewing", "embroidery", "silai", "darzi", "kadhai",
                   "सिलाई", "दर्जी", "कढ़ाई"]),
    ("handicraft", ["weaving", "weaver", "handloom", "handicraft", "bamboo", "basket", "leather", "pottery", "craft",
                    "bunai", "karigar", "baans", "tokri", "chamda", "बुनाई", "बुनकर", "हथकरघा", "कारीगर", "बांस", "टोकरी", "चमड़ा", "मिट्टी के बर्तन"]),
    ("repair_services", ["repair", "mechanic", "electrician", "mobile repair", "wiring", "bijli ka kaam",
                         "मरम्मत", "मैकेनिक", "इलेक्ट्रीशियन", "बिजली का काम", "मोबाइल रिपेयर"]),
    ("transport", ["driver", "driving", "auto", "rickshaw", "taxi", "truck", "gaadi chalana", "gadi chalana",
                   "ड्राइवर", "गाड़ी चलाना", "गाड़ी चलाते", "ऑटो", "रिक्शा"]),
    ("petty_trade", ["shop", "small business", "vending", "selling", "vendor", "trade", "dukaan", "dukan", "thela",
                     "vyapar", "बेचना", "बेचते", "दुकान", "ठेला", "व्यापार", "धंधा"]),
    ("salaried", ["salary", "salaried", "regular job", "government job", "naukri", "vetan", "नौकरी", "वेतन", "तनख्वाह"]),
    ("crop_farming", ["farming", "farmer", "own land", "crops", "crop", "cultivation", "agriculture", "kheti", "fasal",
                      "kisan", "खेती", "फसल", "किसान", "अपनी जमीन", "कृषि"]),
]
YES = ["yes", "yeah", "yep", "correct", "right", "ok", "okay", "sure", "haan", "han", "ha", "ji", "ji haan", "sahi",
       "theek", "हाँ", "हां", "जी", "जी हाँ", "सही", "ठीक"]
NO = ["no", "nope", "not", "wrong", "nahi", "nahin", "na", "galat", "नहीं", "ना", "गलत", "नही"]
NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
             "ten": 10, "eleven": 11, "twelve": 12, "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5,
             "panch": 5, "chhah": 6, "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11,
             "barah": 12, "baarah": 12, "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6,
             "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12}
WHOLE_YEAR = ["whole year", "all year", "full year", "throughout the year", "saal bhar", "poore saal", "pure saal",
              "बारह महीने", "साल भर", "पूरे साल", "पूरा साल"]
EDU_PHRASES = [
    ("graduate", ["graduate", "graduation", "degree", "b.a", "ba pass", "bsc", "college", "स्नातक", "ग्रेजुएट", "बीए"]),
    ("higher_secondary", ["12th", "twelfth", "inter", "intermediate", "higher secondary", "barahvi", "बारहवीं", "इंटर"]),
    ("secondary", ["10th", "tenth", "matric", "high school", "dasvi", "दसवीं", "मैट्रिक", "हाई स्कूल"]),
    ("middle", ["8th", "eighth", "middle", "aathvi", "आठवीं"]),
    ("primary", ["5th", "fifth", "primary", "paanchvi", "पांचवीं", "प्राइमरी"]),
    ("none", ["no school", "never went", "illiterate", "not studied", "no education", "anpadh", "padhe nahi",
              "अनपढ़", "नहीं पढ़", "पढ़े नहीं", "स्कूल नहीं"]),
]
SKILL_WORDS = {"tailoring": ["tailoring", "silai", "सिलाई", "stitching"], "driving": ["driving", "driver", "ड्राइविंग", "ड्राइवर"],
               "masonry": ["mason", "masonry", "राजमिस्त्री", "raj mistri"], "electrical repair": ["electric", "wiring", "बिजली"],
               "weaving": ["weaving", "बुनाई", "bunai"], "animal care": ["animal", "pashu", "पशु"],
               "computer": ["computer", "कंप्यूटर"], "mobile repair": ["mobile repair", "मोबाइल"]}


def norm(text):
    t = unicodedata.normalize("NFC", text or "").lower()
    t = re.sub(r"[।,.!?;:\"]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _has(t, phrase):
    if re.fullmatch(r"[a-z0-9' .]+", phrase):          # latin phrase -> word boundaries
        return re.search(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", t) is not None
    return phrase in t                                    # Devanagari: substring


def extract_activities(text):
    """Return (activities, evidence) for every activity mentioned. Longest phrases win overlaps."""
    t = norm(text)
    found, evidence, used = [], {}, []
    phrases = sorted(((a, p) for a, ps in ACTIVITY_LEXICON for p in ps), key=lambda x: -len(x[1]))
    for a, p in phrases:
        if _has(t, p) and not any(p in u for u in used):
            used.append(p)
            if a not in found:
                found.append(a)
                evidence[a] = p
    # "labour/mazdoori" with a farm word -> farm labour, not crop farming
    if "agri_labour" in found and "crop_farming" in found and evidence["crop_farming"] in ("kheti", "खेती", "farming", "agriculture", "कृषि"):
        if not any(_has(t, w) for w in ("own land", "apni zameen", "अपनी जमीन", "farmer", "किसान", "kisan")):
            found.remove("crop_farming")
            evidence.pop("crop_farming")
    return found, evidence


def yes_no(text):
    t = norm(text)
    no = any(_has(t, w) for w in NO)
    yes = any(_has(t, w) for w in YES)
    if no and not yes:
        return False
    if yes and not no:
        return True
    return None


def extract_number(text, lo=0, hi=12):
    t = norm(text)
    if any(_has(t, w) for w in WHOLE_YEAR):
        return 12
    m = re.search(r"\b(\d{1,2})\b", t)
    if m and lo <= int(m.group(1)) <= hi:
        return int(m.group(1))
    for w, v in sorted(NUM_WORDS.items(), key=lambda x: -len(x[0])):
        if _has(t, w) and lo <= v <= hi:
            return v
    return None


def extract_education(text):
    t = norm(text)
    for level, ps in EDU_PHRASES:
        for p in ps:
            if _has(t, p):
                return level, p
    m = re.search(r"\b(\d{1,2})\s*(?:th|st|nd|rd|वीं|class|kaksha|कक्षा)?\b", t)
    if m and ("class" in t or "kaksha" in t or "कक्षा" in t or "pass" in t or "पास" in t):
        c = int(m.group(1))
        lvl = "none" if c == 0 else "primary" if c <= 5 else "middle" if c <= 8 else "secondary" if c <= 10 \
            else "higher_secondary" if c <= 12 else None
        if lvl:
            return lvl, m.group(0)
    return None, None


def extract_skill(text):
    t = norm(text)
    return [s for s, ws in SKILL_WORDS.items() if any(_has(t, w) for w in ws)]
