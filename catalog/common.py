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
    ("pop", ["pop", "teen pop", "adult contemporary", "easy listening", "schlager", "chanson", "ballad",
             "reggae", "ska", "dancehall"]),
]
# Decidido el 10-12-2026: no hay octavo género. Country y folk van con rock; reggae, ska y dancehall con pop.
# "reggae" no debe coincidir dentro de "reggaeton" (que es latino).
NOT_INSIDE = {"reggae": "reggaeton"}


def families_from_labels(labels):
    found = []
    for label in labels:
        l = label.lower()
        for fam, kws in FAMILY_RULES:
            if any(k in l and not (k in NOT_INSIDE and NOT_INSIDE[k] in l) for k in kws) and fam not in found:
                found.append(fam)
    return [f for f in FAMILIES if f in found]


# Géneros que dejan fuera de un juego pensado para público de habla hispana e inglesa
EXCLUDE_KEYWORDS = ["k-pop", "j-pop", "c-pop", "mandopop", "cantopop", "bollywood", "filmi", "indian", "tamil",
                    "telugu", "punjabi", "bhangra", "hindi", "anime", "enka", "turkish", "arabic", "persian",
                    "pagode", "sertanejo", "forró", "forro", "axé", "funk carioca", "brazilian"]


EXCLUDE_KEYWORDS += ["reggaeton", "reggaetón", "latin trap", "dembow"]   # 12-12-2026: el mínimo de reggaeton

# Familias del filtro del juego (12-12-2026): cuatro grupos amplios. Latino no es familia propia: cada canción
# latina va a su género (rock en español a Rock; salsa, Macarena… a Pop si no tiene otro).
GROUP_OF = {"pop": "pop", "rock": "rock", "indie": "rock", "hiphop": "hiphop", "soul": "hiphop", "dance": "dance",
            "latino": None}
GROUPS = ["pop", "rock", "hiphop", "dance"]


def is_excluded(labels):
    return any(k in l.lower() for l in labels for k in EXCLUDE_KEYWORDS)


# Idioma de la canción, sin IA: país del artista en Wikidata (P495 país de origen, P27 nacionalidad)
# y palabras frecuentes del título. Valores: es, en, pt, otro. Se corrige a mano en overrides.csv.
LANG_OF_COUNTRY = {
    "es": ["Spain", "Mexico", "Argentina", "Colombia", "Puerto Rico", "Venezuela", "Chile", "Peru", "Cuba",
           "Dominican Republic", "Ecuador", "Panama", "Uruguay", "Paraguay", "Bolivia", "Guatemala", "Honduras",
           "El Salvador", "Nicaragua", "Costa Rica"],
    "en": ["United States", "United States of America", "United Kingdom", "Canada", "Australia", "Ireland",
           "New Zealand", "Jamaica", "England", "Scotland", "Wales", "Northern Ireland", "Barbados",
           "Trinidad and Tobago", "Kingdom of Great Britain", "United Kingdom of Great Britain and Ireland"],
    "pt": ["Brazil", "Portugal", "Angola", "Cape Verde"],
}
COUNTRY_LANG = {c.lower(): l for l, cs in LANG_OF_COUNTRY.items() for c in cs}
WORDS = {
    "en": set("the you your me my i i'm im it it's in on of to and is are be love baby girl boy oh don't dont "
              "can't cant we us all what when how why one more time get got go come back up down out like just "
              "no never never let night day heart feel know want need make take say this that with without "
              "for from by so if do man woman world life somebody nobody everybody tonight dance dancing".split()),
    "es": set("el la los las de del que y mi mis tu tus te me se en un una por para con sin amor corazón corazon "
              "yo nos quiero vida noche no es más mas como cuando donde dime eres soy fue mujer niña nena "
              "bailar baila besos beso solo sola otra otro vez hoy siempre nunca ella él tú qué le les dios quién quien "
              "entre dos ti contigo bonita loca".split()),
    "pt": set("os das meu minha você voce eu não nao com sem amor coração coracao "
              "um uma pra para é ela ele vai sou tô to".split()),
}


def title_lang(title):
    """Idioma que sugieren las palabras del título, o '' si no está claro."""
    ws = re.findall(r"[a-záéíóúñüçãõâêô']+", clean_title(title).lower())
    score = {l: sum(w in WORDS[l] for w in ws) for l in WORDS}
    best = max(score, key=score.get)
    second = sorted(score.values())[-2]
    return best if score[best] > second else ""


def song_lang(title, country_labels, families=()):
    """Regla: título claramente en inglés > país hispano o lusófono > género latino > país anglófono
    > título > 'otro' (artista de otro país) o 'en' (sin país conocido)."""
    country = next((COUNTRY_LANG[c.lower()] for c in country_labels if c.lower() in COUNTRY_LANG), "")
    tl = title_lang(title)
    if tl == "en":
        return "en"
    if country in ("es", "pt"):
        return country
    if "latino" in families:
        return tl or "es"
    if country == "en":
        return "en"
    return tl or ("otro" if country_labels else "en")
