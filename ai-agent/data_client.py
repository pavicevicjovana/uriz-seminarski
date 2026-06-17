import os
import re
from dataclasses import dataclass

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError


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
    """Kreira konekciju na MongoDB."""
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
    """Povlaci sve aktivne proizvode iz velura_catalog baze."""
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


def filter_and_rank(products: list[Product], user_query: str, max_budget: int | None = None) -> list[Product]:
    """
    Napredna obrada podataka pre slanja modelu.
    Filtrira proizvode po budzetu i rangira po relevantnosti na osnovu kljucnih reci iz upita.
    """
    query_lower = user_query.lower()

    keywords_map = {
        "Zima": ["zima", "zimsk", "toplo", "hladno", "sneg", "mraz"],
        "Leto": ["leto", "letnji", "letnja", "plaza", "sun"],
        "Jesen": ["jesen", "jesenji", "kisno", "kisa"],
        "Sport": ["sport", "trening", "teretana", "aktivan", "fitnes"],
        "Premium": ["elegantno", "svecano", "posebna", "luksuz", "premium"],
        "Osnovna": ["svakodnevno", "casual", "osnovno", "obicno"],
        "Odeca": ["majica", "haljina", "jakna", "pantalone", "duks", "dzemper", "trenerka", "sorts"],
        "Obuca": ["cipele", "patike", "cizme", "sandale", "baletanke"],
        "Dodaci": ["kais", "kapa", "rukavice", "dodaci"],
    }

    if max_budget is not None:
        products = [p for p in products if p.price <= max_budget]

    def score(product: Product) -> int:
        points = 0
        for tag, words in keywords_map.items():
            if tag in (product.collection, product.category):
                for word in words:
                    if word in query_lower:
                        points += 2
        for word in query_lower.split():
            if len(word) > 3:
                if word in product.name.lower() or word in product.description.lower():
                    points += 3
        return points

    ranked = sorted(products, key=score, reverse=True)
    return ranked


def extract_budget(user_query: str) -> int | None:
    """Pokusava da izvuce budzet iz korisnickog upita (npr. '5000 RSD' ili 'do 5000')."""
    patterns = [
        r"do\s+(\d+)",
        r"(\d+)\s*(?:rsd|din|dinara)",
        r"budzet[^\d]*(\d+)",
        r"budzet[^\d]*(\d+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, user_query.lower())
        if match:
            return int(match.group(1))
    return None


def format_products_for_prompt(products: list[Product]) -> str:
    """Formatira proizvode u tekst koji se salje LLM-u."""
    if not products:
        return "Nema dostupnih proizvoda koji odgovaraju kriterijumima."

    lines = []
    for i, p in enumerate(products[:10], 1):
        lines.append(
            f"{i}. {p.name} | Cena: {p.price} RSD | "
            f"Kategorija: {p.category} | Kolekcija: {p.collection}\n"
            f"   Opis: {p.description}\n"
            f"   Velicine: {', '.join(p.sizes)} | Boje: {', '.join(p.colors)}"
        )
    return "\n\n".join(lines)