import os
import re
import unicodedata
from dataclasses import dataclass

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError


def _norm(text: str) -> str:
    """Uklanja dijakritike i pretvara u mala slova za poredjenje (č→c, ž→z, š→s...)."""
    return "".join(
        c for c in unicodedata.normalize("NFD", text.lower())
        if unicodedata.category(c) != "Mn"
    )


@dataclass
class Product:
    name: str
    description: str
    price: int
    category: str
    collection: str
    sizes: list[str]
    colors: list[str]


def get_mongo_client() -> MongoClient:
    mongo_url = os.getenv(
        "MONGODB_URL",
        "mongodb://localhost:27017/velura_catalog?authSource=admin"
    )
    try:
        client = MongoClient(mongo_url, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        return client
    except (ConnectionFailure, ServerSelectionTimeoutError) as e:
        raise RuntimeError(
            f"Ne mogu da se konektujem na MongoDB. Provjeri da li je Docker pokrenut. Detalji: {e}"
        )


def fetch_all_products() -> list[Product]:
    client = get_mongo_client()
    try:
        db = client.velura_catalog
        raw_products = db.products.find({"is_active": True})
        products = []
        for p in raw_products:
            sizes = list({v["size"] for v in p.get("variants", [])})
            colors = list({v["color"] for v in p.get("variants", [])})
            products.append(Product(
                name=p.get("name", ""),
                description=p.get("description", ""),
                price=p.get("price", 0),
                category=p.get("category", ""),
                collection=p.get("collection", ""),
                sizes=sorted(sizes),
                colors=sorted(colors),
            ))
        return products
    finally:
        client.close()


# --- Detekcija pola ---

MASCULINE_QUERY_KEYWORDS = [
    "decak", "djecak", "muskarac", "muski", "musko", "momak", "brat",
    "otac", "tata", "djed", "deda", "sin", "suprug", "muz", "mladjic",
]
FEMININE_QUERY_KEYWORDS = [
    "devojka", "djevojka", "devojku", "djevojku", "zena", "zenski", "zensko",
    "mama", "majka", "sestra", "baka", "supruga", "cura", "dama", "gospodja",
    "devojcica", "djevojcica",
]

# Kljucne rijeci u nazivu/opisu koji jasno ukazuju na zenski komad
FEMININE_PRODUCT_KEYWORDS = ["haljina", "suknja", "baletanke", "baletanka"]
# Kljucne rijeci u nazivu/opisu koji jasno ukazuju na muski komad
MASCULINE_PRODUCT_KEYWORDS = ["muski", "muska", "za muskarce"]


def _detect_gender(query_norm: str) -> str | None:
    """Vraca 'M' za muski, 'F' za zenski, None ako nije navedeno."""
    if any(kw in query_norm for kw in MASCULINE_QUERY_KEYWORDS):
        return "M"
    if any(kw in query_norm for kw in FEMININE_QUERY_KEYWORDS):
        return "F"
    return None


# --- Detekcija sezone ---

SEASON_KEYWORDS = {
    "Leto": [
        "leto", "ljeto", "ljetni", "ljetna", "ljetan", "letnji", "letnja",
        "avgust", "august", "jul", "jun", "mai", "maj",
        "toplo", "vruce", "vrucina", "plaze", "plaza", "more",
    ],
    "Zima": [
        "zima", "zimski", "zimska", "zimske",
        "decembar", "januar", "februar",
        "hladno", "studeno", "mraz", "snijeg", "sneg",
    ],
    "Jesen": ["jesen", "jesenji", "oktobar", "novembar", "septembar"],
    "Prolece": ["prolece", "proljece", "mart", "april"],
}

# Kolekcije koje se iskljucuju po sezoni upita
SEASON_EXCLUSIONS: dict[str, set[str]] = {
    "Leto":    {"Zima"},
    "Zima":    {"Leto"},
    "Jesen":   {"Leto"},
    "Prolece": {"Zima"},
}

# Rijeci u imenu/opisu koje jasno ukazuju na zimski komad (bez obzira na kolekciju)
WINTER_PRODUCT_KEYWORDS = [
    "zimska", "zimski", "vuneni", "vunena", "flis", "kaput",
    "cizme", "cizma", "rukavice", "kapa vunena",
]
SUMMER_PRODUCT_KEYWORDS = [
    "letnja", "letnji", "lagana", "lagani", "plazni",
    "kupaski", "sorce", "papuce", "sandala", "sandale",
]


def _detect_season(query_norm: str) -> str | None:
    for season, keywords in SEASON_KEYWORDS.items():
        if any(kw in query_norm for kw in keywords):
            return season
    return None


def _is_wrong_season(product: Product, season: str) -> bool:
    """Vraca True ako proizvod ne odgovara detektovanoj sezoni."""
    excluded_collections = SEASON_EXCLUSIONS.get(season, set())
    if product.collection in excluded_collections:
        return True
    name_desc = _norm(product.name + " " + product.description)
    if season == "Leto" and any(kw in name_desc for kw in WINTER_PRODUCT_KEYWORDS):
        return True
    if season == "Zima" and any(kw in name_desc for kw in SUMMER_PRODUCT_KEYWORDS):
        return True
    return False


# --- Detekcija prilike ---

OCCASION_KEYWORDS = {
    "svadba":   ["svadba", "vjencanje", "vencanje", "svadbi", "vjencanju", "vencanju", "svadben"],
    "trening":  ["trening", "sport", "teretana", "fitnes", "gym", "trcanje"],
    "plaza":    ["plaza", "plaze", "more", "kupaski", "beach", "ljetovanje"],
    "posao":    ["posao", "kancelarija", "poslovni", "business", "sastanak", "prezentacija", "ured"],
    "izlazak":  ["izlazak", "izlazim", "klub", "veceras", "nocni", "restoran"],
}

# Kljucne rijeci u proizvodu koje ga cine neprikladnim za odredjenu priliku
OCCASION_EXCLUSION_KEYWORDS: dict[str, list[str]] = {
    "svadba": [
        "sorc", "sorts", "trenerka", "sportsk", "papuce", "kupaski",
        "kapa", "rukavice", "duks", "dzemper", "farmerke", "jeans",
        "jakna", "vetrovka",  # jakne nisu elegantne za svadbu
    ],
    "trening": ["haljina", "elegantne cipele", "kozna jakna", "sako"],
    "plaza":   ["zimska", "cizme", "elegantne cipele", "vuneni", "kaput"],
    "posao":   ["sorc", "sorts", "papuce", "trenerka", "kupaski", "kapa"],
    "izlazak": ["papuce", "trenerka", "kupaski", "sportsk", "sorts"],
}


def _detect_occasion(query_norm: str) -> str | None:
    for occasion, keywords in OCCASION_KEYWORDS.items():
        if any(kw in query_norm for kw in keywords):
            return occasion
    return None


def _is_wrong_occasion(product: Product, occasion: str) -> bool:
    exclusions = OCCASION_EXCLUSION_KEYWORDS.get(occasion, [])
    name_desc = _norm(product.name + " " + product.description)
    return any(kw in name_desc for kw in exclusions)


# --- Glavna funkcija filtriranja ---

def detect_context(user_query: str) -> dict:
    """Vraca detektovani pol, sezonu i priliku iz upita."""
    q = _norm(user_query)
    gender_map = {"M": "muškarac", "F": "žena"}
    gender_code = _detect_gender(q)
    season = _detect_season(q)
    occasion = _detect_occasion(q)
    return {
        "gender": gender_map.get(gender_code, "nije navedeno"),
        "season": season or "nije navedeno",
        "occasion": occasion or "nije navedeno",
    }


def filter_and_rank(
    products: list[Product],
    user_query: str,
    max_budget: int | None = None,
) -> list[Product]:
    """
    Pre-filtrira i rangira proizvode prije slanja LLM-u:
    - budzet
    - pol (muski/zenski)
    - sezona (ljeto/zima/jesen/proljece)
    - prilika (svadba/trening/plaza/posao/izlazak)
    - relevantnost po kljucnim rijecima
    """
    query_norm = _norm(user_query)

    # 1. Budzet
    if max_budget is not None:
        products = [p for p in products if p.price <= max_budget]

    # 2. Pol
    gender = _detect_gender(query_norm)
    if gender == "M":
        products = [
            p for p in products
            if not any(kw in _norm(p.name + " " + p.description) for kw in FEMININE_PRODUCT_KEYWORDS)
        ]
    elif gender == "F":
        products = [
            p for p in products
            if not any(kw in _norm(p.name + " " + p.description) for kw in MASCULINE_PRODUCT_KEYWORDS)
        ]

    # 3. Sezona
    season = _detect_season(query_norm)
    if season:
        products = [p for p in products if not _is_wrong_season(p, season)]

    # 4. Prilika
    occasion = _detect_occasion(query_norm)
    if occasion:
        products = [p for p in products if not _is_wrong_occasion(p, occasion)]

    # 5. Rangiranje po relevantnosti
    keywords_map = {
        "Zima":    ["zima", "zimsk", "toplo", "hladno", "sneg", "mraz"],
        "Leto":    ["leto", "ljeto", "letnji", "letnja", "plaza", "sun"],
        "Jesen":   ["jesen", "jesenji", "kisno", "kisa"],
        "Sport":   ["sport", "trening", "teretana", "aktivan", "fitnes"],
        "Premium": ["elegantno", "svecano", "posebna", "luksuz", "premium"],
        "Osnovna": ["svakodnevno", "casual", "osnovno", "obicno"],
        "Odeca":   ["majica", "haljina", "pantalone", "duks", "dzemper", "trenerka", "sorts"],
        "Obuca":   ["cipele", "patike", "cizme", "sandale", "baletanke"],
        "Dodaci":  ["kais", "kapa", "rukavice", "dodaci"],
    }

    def score(product: Product) -> int:
        points = 0
        for tag, words in keywords_map.items():
            if tag in (product.collection, product.category):
                for word in words:
                    if word in query_norm:
                        points += 2
        name_desc_norm = _norm(product.name + " " + product.description)
        for word in query_norm.split():
            if len(word) > 3 and word in name_desc_norm:
                points += 3
        return points

    return sorted(products, key=score, reverse=True)


# --- Pomocne funkcije ---

def extract_budget(user_query: str) -> int | None:
    patterns = [
        r"do\s+(\d+)",
        r"(\d+)\s*(?:rsd|din|dinara)",
        r"budzet[^\d]*(\d+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, user_query.lower())
        if match:
            return int(match.group(1))
    return None


def format_products_for_prompt(products: list[Product]) -> str:
    if not products:
        return "Nema dostupnih proizvoda koji odgovaraju kriterijumima."
    lines = []
    for i, p in enumerate(products[:10], 1):
        sizes = ", ".join(p.sizes) if p.sizes else "nije navedeno"
        colors = ", ".join(p.colors) if p.colors else "nije navedeno"
        lines.append(
            f"{i}. {p.name} | Cena: {p.price} RSD | "
            f"Kategorija: {p.category} | Kolekcija: {p.collection}\n"
            f"   Opis: {p.description}\n"
            f"   Velicine: {sizes} | Boje: {colors}"
        )
    return "\n\n".join(lines)
