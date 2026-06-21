import argparse
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from analyzer import generate_recommendation
from data_client import detect_context, extract_budget, fetch_all_products, filter_and_rank


def main() -> None:
    load_dotenv()

    args = parse_args()

    print("=" * 55)
    print("       Velura AI Asistent za Preporuku Odece")
    print("=" * 55)

    if args.query:
        user_query = args.query
    else:
        print("\nOpiste sta trazite (stil, prilika, budzet, boja...):")
        print("Primer: 'Trazim toplu zimsku jaknu, budzet do 9000 RSD'")
        print("-" * 55)
        user_query = input("Vas upit: ").strip()

    if not user_query:
        print("Greska: Upit ne moze biti prazan.")
        return

    budget = args.budget or extract_budget(user_query)
    if budget:
        print(f"\nPrepoznat budzet: do {budget} RSD")

    print("\nKonektujem se na Velura bazu podataka...")
    try:
        all_products = fetch_all_products()
    except RuntimeError as e:
        print(f"\nGRESKA: {e}")
        return

    print(f"Pronadjeno {len(all_products)} proizvoda u katalogu.")

    ctx = detect_context(user_query)
    print(f"Detektovano — pol: {ctx['gender']}, sezona: {ctx['season']}, prilika: {ctx['occasion']}")

    filtered = filter_and_rank(all_products, user_query, max_budget=budget)
    print(f"Nakon filtriranja: {len(filtered)} relevantnih proizvoda.")

    if not filtered:
        print("\nNema proizvoda koji odgovaraju zadatim kriterijumima.")
        print("Savet: Pokusajte bez ogranicenja budzeta ili sa drugacijim opisom.")
        return

    print(f"\nGeneriram preporuku koristeci {args.provider.upper()}...\n")
    print("=" * 55)

    try:
        recommendation = generate_recommendation(
            user_query=user_query,
            products=filtered,
            provider=args.provider,
            model=args.model,
            base_url=args.base_url,
            detected_context=ctx,
            max_budget=budget,
        )
    except RuntimeError as e:
        print(f"\nGRESKA sa LLM modelom: {e}")
        return

    print(recommendation)
    print("=" * 55)

    output_path = Path(args.output)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    content = f"# Velura AI Preporuka\n\n**Upit:** {user_query}\n**Datum:** {timestamp}\n\n---\n\n{recommendation}"

    try:
        output_path.write_text(content, encoding="utf-8")
        print(f"\nPreporuka sacuvana u: {output_path.resolve()}")
    except OSError as e:
        print(f"\nNije moguce sacuvati fajl: {e}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Velura AI agent za preporuku odece iz Velura online prodavnice."
    )
    parser.add_argument(
        "--query", "-q",
        default=None,
        help="Upit korisnika (npr. 'Trazim zimsku jaknu do 8000 RSD')",
    )
    parser.add_argument(
        "--budget", "-b",
        type=int,
        default=None,
        help="Maksimalni budzet u RSD.",
    )
    parser.add_argument(
        "--provider", "-p",
        default=os.getenv("LLM_PROVIDER", "openai"),
        choices=("openai", "ollama"),
        help="LLM provajder: openai ili ollama (podrazumevano: openai).",
    )
    parser.add_argument(
        "--model", "-m",
        default=None,
        help="Naziv modela (npr. gpt-4o-mini za OpenAI, llama3.2 za Ollama).",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="Base URL za Ollama (podrazumevano: http://localhost:11434).",
    )
    parser.add_argument(
        "--output", "-o",
        default="preporuka.md",
        help="Putanja izlaznog Markdown fajla (podrazumevano: preporuka.md).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()