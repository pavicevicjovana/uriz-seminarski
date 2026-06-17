import os
from typing import Any

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from data_client import Product, format_products_for_prompt


PREPORUKA_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Ti si Velura asistent za modu, ljubazan, strucnjak i koncizan. "
            "Pomaces kupcima online prodavnice odece da pronadu savrsene komade. "
            "Uvijek odgovaras na srpskom jeziku. "
            "Koristis iskljucivo proizvode koji su ti dostavljeni, ne izmisljas nove. "
            "Ako nijedan proizvod ne odgovara upitu, iskreno to kazes i predlazes sta je najblize.",
        ),
        (
            "user",
            """Kupac trazi: {user_query}

Dostupni proizvodi iz Velura kataloga:
{products}

Napravi strukturisanu preporuku u Markdown formatu sa sledecim odeljcima:

## Velura Preporuke

### Top preporuke
Za svaki preporuceni proizvod (maksimalno 3) napisi:
- Naziv proizvoda i cena u RSD
  - Zasto odgovara kupcu (1 do 2 recenice)
  - Dostupne velicine i boje

### Savet stiliste
Kratki savet kako kombinovati preporucene komade (2 do 3 recenice).

### Pregled cena
Kratka napomena o vrednosti za novac.

Budi topao, profesionalan i koncizan.
""",
        ),
    ]
)


def build_llm(provider: str, model: str | None = None, base_url: str | None = None) -> Any:
    """Kreira LLM instancu na osnovu odabranog provajdera."""
    provider = provider.strip().lower()

    if provider == "openai":
        from langchain_openai import ChatOpenAI
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY nije postavljen u .env fajlu."
            )
        return ChatOpenAI(
            model=model or os.getenv("LLM_MODEL", "gpt-4o-mini"),
            temperature=0.3,
        )

    if provider == "ollama":
        try:
            from langchain_ollama import ChatOllama
        except ImportError:
            raise RuntimeError(
                "langchain-ollama nije instaliran. Pokreni: pip install langchain-ollama"
            )
        return ChatOllama(
            model=model or os.getenv("LLM_MODEL", "llama3.2"),
            temperature=0.3,
            base_url=base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        )

    raise RuntimeError(
        f"Nepodrzan provajder: '{provider}'. Dostupni provajderi: openai, ollama."
    )


def generate_recommendation(
    user_query: str,
    products: list[Product],
    provider: str = "openai",
    model: str | None = None,
    base_url: str | None = None,
) -> str:
    """Generise preporuku odece koristeci LangChain chain."""
    if not products:
        return (
            "## Velura Preporuke\n\n"
            "Nismo pronasli proizvode koji odgovaraju vasem upitu i budzetu. "
            "Pokusajte sa drugacijim opisom ili povecajte budzet."
        )

    llm = build_llm(provider=provider, model=model, base_url=base_url)
    chain = PREPORUKA_PROMPT | llm | StrOutputParser()

    return chain.invoke(
        {
            "user_query": user_query,
            "products": format_products_for_prompt(products),
        }
    )