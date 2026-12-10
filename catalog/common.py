"""Funciones compartidas del generador de catálogo (sin dependencias externas)."""
import re
import unicodedata

UA = "GuessTheSongCatalog/0.1 ( https://github.com/armando-dv/guess-the-song )"


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def clean_title(t):
    """Quita paréntesis, sufijos '- Remastered…', 'feat.' y similares (para buscar)."""
    t = re.sub(r"\s*[\(\[].*?[\)\]]", "", t)
    t = re.sub(r"\s+-\s+.*$", "", t)
    t = re.sub(r"\s+(feat\.?|ft\.?|featuring|with)\s+.*$", "", t, flags=re.I)
    return t.strip()


def norm(s):
    s = strip_accents(s).lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "", s)


BAD_TITLE = re.compile(r"\b(remix|live|karaoke|instrumental|cover|acoustic|demo|edit|mix|version|session|unplugged)\b", re.I)


def kind_of_channel(ch, artist):
    c = (ch or "").lower()
    if "vevo" in c:
        return "VEVO"
    if c.endswith("- topic"):
        return "Topic"
    if "official" in c or "oficial" in c or norm(artist) in norm(ch or ""):
        return "Oficial"
    return "Otro"


# Familias de género del juego (ver GDD). El orden de FAMILY_RULES es la prioridad al empatar.
FAMILIES = ["pop", "rock", "hiphop", "dance", "latino", "soul", "indie"]
FAMILY_RULES = [
    ("hiphop", ["hip hop", "hip-hop", "rap", "trap", "r&b", "rhythm and blues", "contemporary r&b", "grime"]),
    ("latino", ["pagode", "sertanejo", "forró", "forro", "axé", "mpb", "brazilian", "regional mexican", "banda", "norte", "corrido", "latin", "salsa", "reggaeton", "bachata", "cumbia", "merengue", "tango", "bolero", "flamenco",
                "mariachi", "ranchera", "bossa", "samba", "vallenato", "tropical", "rock en español", "rumba", "urbano"]),
    ("soul", ["soul", "funk", "disco", "motown", "gospel", "doo-wop", "doo wop"]),
    ("dance", ["house", "techno", "trance", "dance", "electronic", "edm", "eurodance", "electro", "dubstep",
               "drum and bass", "synth", "new beat", "hi-nrg", "italo", "ambient", "downtempo", "trip hop"]),
    ("indie", ["indie", "alternative", "shoegaze", "britpop", "lo-fi", "dream pop", "emo", "post-punk",
               "new wave", "college rock", "grunge"]),
    ("rock", ["rock", "metal", "punk", "blues", "hard rock", "glam", "psychedelic", "heavy", "country", "folk"]),
    ("pop", ["pop", "teen pop", "adult contemporary", "easy listening", "schlager", "chanson", "ballad"]),
]


def families_from_labels(labels):
    found = []
    for label in labels:
        l = label.lower()
        for fam, kws in FAMILY_RULES:
            if any(k in l for k in kws) and fam not in found:
                found.append(fam)
    return [f for f in FAMILIES if f in found]


# Géneros que dejan fuera de un juego pensado para público de habla hispana e inglesa
EXCLUDE_KEYWORDS = ["k-pop", "j-pop", "c-pop", "mandopop", "cantopop", "bollywood", "filmi", "indian", "tamil",
                    "telugu", "punjabi", "bhangra", "hindi", "anime", "enka", "turkish", "arabic", "persian",
                    "pagode", "sertanejo", "forró", "forro", "axé", "funk carioca", "brazilian"]


def is_excluded(labels):
    return any(k in l.lower() for l in labels for k in EXCLUDE_KEYWORDS)
