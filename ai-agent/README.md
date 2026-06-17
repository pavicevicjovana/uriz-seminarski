# Velura AI Asistent za Preporuku Odece

AI agent koji pomaze kupcima Velura online prodavnice da pronadu odjevne kombinacije na osnovu opisa njihovih potreba, stila i budzeta.

Agent se konektuje na MongoDB bazu podataka Velura mikroservisne platforme, cita katalog proizvoda i koristi LLM model da generise personalizovane preporuke.

## Arhitektura projekta

```
ai-agent/
├── main.py           # Ulazna tacka aplikacije, CLI interfejs
├── data_client.py    # Konekcija na MongoDB, filtriranje i rangiranje proizvoda
├── analyzer.py       # LangChain logika, prompt engineering, LLM integracija
├── .env              # API kljucevi i konfiguracija (ne commitovati)
├── .env.example      # Primer .env fajla
├── requirements.txt  # Python zavisnosti
└── README.md
```

Agent je dizajniran kao recommendation-service mikroservis koji komunicira sa product-catalog-service bazom podataka unutar Velura platforme.

## Instalacija i pokretanje

### Korak 1: Pokrenite Velura platformu

```bash
cd ..
docker-compose up --build
```

Sacekajte da se baza seed-uje (oko 30 sekundi).
### Korak 1.1: Napravite virtualno okruzenje
```
python -m venv .venv
```
### Korak 3: Aktivirajte virtualno okruzenje

Git Bash na Windows-u:
```
source .venv/Scripts/activate
```
Linux/macOS:
### Korak 2: Instalirajte zavisnosti

```bash
cd ai-agent
pip install -r requirements.txt
```

### Korak 3: Konfiguracija .env fajla

```bash
cp .env.example .env
```

Popunite .env fajl:

```
MONGODB_URL=mongodb://catalog_admin:catalog_password123@localhost:27017/velura_catalog?authSource=admin
LLM_PROVIDER=ollama
LLM_MODEL=llama3.2
OLLAMA_BASE_URL=http://localhost:11434
```

### Korak 4: Pokrenite agenta

```bash
python main.py
```

## Nacini koristenja

Interaktivni mod (terminal unos):
```bash
python main.py
```

Direktan upit:
```bash
python main.py --query "Trazim elegantnu haljinu za vjencanje, budzet do 5000 RSD"
```

Sa Ollama lokalnim modelom:
```bash
python main.py --provider ollama --model llama3.2
```

Svi argumenti:
```
--query,    -q   Upit korisnika
--budget,   -b   Maksimalni budzet u RSD
--provider, -p   LLM provajder: openai ili ollama (podrazumevano: openai)
--model,    -m   Naziv modela
--output,   -o   Putanja izlaznog fajla (podrazumevano: preporuka.md)
--base-url       Base URL za Ollama
```

## Primeri upita

```
Trazim nesto toplo za zimu, budzet do 9000 RSD
Hocu sportsku opremu za teretanu
Trebaju mi elegantne cipele za poslovni sastanak
Sta preporucujete za ljetnji odmor na moru do 3000 RSD
Trazim kompletan outfit za jesen
```

## Podrzani LLM modeli

OpenAI: gpt-4o-mini, gpt-4o, gpt-3.5-turbo (potreban OPENAI_API_KEY)
Ollama: llama3.2, mistral, gemma2 (besplatno, lokalno)

## Zavisnosti

```
pymongo          - konekcija na MongoDB
python-dotenv    - ucitavanje .env fajla
langchain        - LLM framework
langchain-openai - OpenAI integracija
langchain-ollama - Ollama integracija
```

## Veza sa Velura platformom

Ovaj agent je odvojena Python aplikacija koja se konektuje na MongoDB bazu
Velura platforme dok su Docker kontejneri pokrenuti. Cita podatke o proizvodima
iz velura_catalog baze, iste baze koju koristi product-catalog-service,
i na osnovu tih podataka generise preporuke kupcima.