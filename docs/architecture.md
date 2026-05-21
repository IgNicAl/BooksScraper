# Arquitetura do Books Scraper

## Diagrama de Componentes

```mermaid
graph TD
    subgraph Entrypoint
        MAIN["src/__main__.py\nload_dotenv()\n_parse_args()\nmain()"]
    end

    subgraph Configuração
        CFG["src/config.py\nBASE_URL\nUSER_AGENT\nREQUEST_DELAY_SECONDS\nMAX_RETRIES\nOUTPUT_DIR"]
    end

    subgraph Modelo
        MDL["src/models.py\nBook (dataclass)\nto_dict()"]
    end

    subgraph Coleta
        SCR["src/scraper.py\n_make_session()\n_check_robots()\nfetch_page()\nscrape_all_pages()"]
        DET["src/detail_scraper.py\nparse_detail()\nfetch_and_parse_detail()"]
    end

    subgraph Parsing
        PAR["src/parser.py\nparse_rating()\nparse_price()\nparse_title()\nparse_availability()\nparse_thumbnail()\nparse_detail_url()\nparse_book()\nparse_page()"]
    end

    subgraph IA
        AIX["src/ai_extractor.py\nenrich_with_llm()"]
        CCH["src/cache.py\n_hash()\nget()\nset()"]
        LLM[("Gemini API\ngemini-2.5-flash-lite")]
        DB[("SQLite\n.cache/llm.db")]
    end

    subgraph Exportação
        EXP["src/exporter.py\nexport_json()\nexport_csv()"]
        OUT[("output/\nbooks.json\nbooks.csv")]
    end

    subgraph Dados Externos
        SITE[("books.toscrape.com")]
    end

    CFG --> SCR
    CFG --> MAIN
    SCR --> SITE
    SCR --> PAR
    PAR --> MDL
    DET --> SCR
    DET --> MDL
    MAIN --> SCR
    MAIN --> DET
    MAIN --> AIX
    MAIN --> EXP
    AIX --> CCH
    AIX --> LLM
    CCH --> DB
    EXP --> OUT
```

---

## Descrição dos Módulos

### `src/__main__.py`
Entrypoint do CLI (`python -m src`). Na importação do módulo, `load_dotenv()` lê o arquivo `.env` na raiz do projeto (via `python-dotenv`) sem sobrescrever variáveis já definidas no shell. Credenciais como `GEMINI_API_KEY` ficam disponíveis para `ai_extractor` via `os.getenv`. Com IA ativa e chave definida, `validate_gemini_api_key()` roda antes do scraping; chave inválida encerra o processo. O template versionado é [`.env.example`](../.env.example); o `.env` real está no `.gitignore`.

### `src/config.py`
Centraliza todas as constantes de configuração do projeto em um único lugar: URL base do site alvo (`BASE_URL`), cabeçalho `User-Agent` para identificação educada nas requisições, delay entre páginas (`REQUEST_DELAY_SECONDS`), número máximo de tentativas de retry (`MAX_RETRIES`) e diretório de saída (`OUTPUT_DIR`). Nenhum outro módulo hardcodeia valores — todos importam de `config`. Isso facilita ajustes sem busca global no código.

### `src/models.py`
Define o dataclass `Book`, que é a estrutura de dados central do sistema. Contém campos básicos coletados na listagem (título, preço, rating, disponibilidade, thumbnail, URL de detalhe, timestamp), campos enriquecidos pela página de detalhe (descrição, UPC, imposto, número de reviews, categoria) e campos gerados por IA (gênero, humor, público-alvo, temas). O método `to_dict()` delega ao `dataclasses.asdict()` para serialização uniforme. Todos os campos de enriquecimento têm defaults, garantindo retrocompatibilidade.

### `src/parser.py`
Contém funções puras de extração de dados do HTML da página de listagem usando BeautifulSoup. Cada função recebe um `article` (tag HTML do livro na listagem) e retorna um campo específico: `parse_rating()` converte texto ("One", "Two"...) para inteiro, `parse_price()` remove o símbolo `£` e faz cast para `float`, `parse_title()` extrai o atributo `title` do link, `parse_availability()` retorna o status normalizado. `parse_page()` orquestra a extração de todos os artigos de uma página e retorna `list[Book]`.

### `src/scraper.py`
Responsável pela navegação HTTP do site de listagem. `_make_session()` cria uma `requests.Session` com o User-Agent configurado. `_check_robots()` verifica o `robots.txt` via `urllib.robotparser` — quando o site não serve o arquivo (404), assume permissão concedida. `fetch_page()` é decorado com `@retry` do tenacity (backoff exponencial, 3 tentativas) e retorna `None` em 404 sem retry. `scrape_all_pages()` itera as páginas numeradas até encontrar 404, acumula os `Book`s parseados e respeita o delay configurado entre requisições.

### `src/detail_scraper.py`
Extrai dados da página individual de cada livro. `parse_detail()` é uma função pura que recebe HTML e retorna um `dict` com: descrição textual (parágrafo após `div#product_description`), UPC, imposto (`tax_gbp` com remoção do `£`), número de reviews e categoria (extraída do breadcrumb via `ul.breadcrumb li:nth-child(3) a`). `fetch_and_parse_detail()` reutiliza `fetch_page()` do scraper para obter o HTML antes de parsear, evitando duplicação de lógica de retry.

### `src/exporter.py`
Serializa a lista de `Book`s para os formatos de saída. `export_json()` usa `json.dump()` com `indent=2` e `ensure_ascii=False` para preservar caracteres Unicode. `export_csv()` usa `csv.DictWriter` com os campos derivados de `dataclasses.fields(Book)`, garantindo que o cabeçalho sempre reflita a estrutura atual do modelo. Ambas as funções chamam `_ensure_parent()` para criar o diretório de saída se necessário.

### `src/ai_extractor.py`
Integra a Gemini API via HTTP REST para enriquecimento semântico dos livros. `enrich_with_llm()` recebe a descrição textual e retorna um `dict` com `genre`, `mood`, `target_audience` e `themes`. Implementa três camadas de proteção: guard de API key ausente (`GEMINI_API_KEY` não definida → retorna `{}`), cache hit via SHA256 de provedor/modelo/descrição (evita chamadas repetidas), e `try/except` que retorna `{}` em falhas de rede ou parsing de JSON. A chamada usa saída estruturada em `application/json`.

### `src/cache.py`
Camada de cache persistente em SQLite para resultados do LLM. `_ensure_db()` cria o arquivo `.cache/llm.db` e a tabela `cache(key, value, created_at)` na primeira execução (idempotente via `CREATE TABLE IF NOT EXISTS`). `_hash()` gera SHA256 hexadecimal da string de entrada, usado como chave. `get()` desserializa JSON do banco ou retorna `None` em cache miss. `set()` serializa o dict como JSON e persiste com timestamp ISO-8601. O padrão "cache aside" reduz custos de API em execuções repetidas sobre o mesmo corpus de livros.

---

## Diagrama de Sequência — Pipeline de um Livro

```mermaid
sequenceDiagram
    actor CLI as CLI (usuário)
    participant MAIN as __main__
    participant SCRL as scraper
    participant PRSR as parser
    participant DET as detail_scraper
    participant AIX as ai_extractor
    participant CCH as cache
    participant LLM as Gemini API
    participant EXP as exporter

    CLI->>MAIN: python -m src
    MAIN->>SCRL: scrape_all_pages()
    loop para cada página
        SCRL->>SCRL: fetch_page(page_url)
        SCRL->>PRSR: parse_page(html, page_url)
        PRSR-->>SCRL: list[Book]
    end
    SCRL-->>MAIN: list[Book] (1000 livros)

    loop para cada Book
        MAIN->>DET: fetch_and_parse_detail(book.detail_url, session)
        DET->>SCRL: fetch_page(detail_url)
        SCRL-->>DET: html
        DET->>DET: parse_detail(html)
        DET-->>MAIN: {description, upc, tax_gbp, ...}
        MAIN->>MAIN: book.description = ...
    end

    loop para cada Book com description
        MAIN->>AIX: enrich_with_llm(book.description)
        AIX->>CCH: get(sha256(description))
        alt cache hit
            CCH-->>AIX: {genre, mood, ...}
        else cache miss
            CCH-->>AIX: None
            AIX->>LLM: generateContent(...)
            LLM-->>AIX: JSON {genre, mood, target_audience, themes}
            AIX->>CCH: set(key, result)
        end
        AIX-->>MAIN: {genre, mood, target_audience, themes}
        MAIN->>MAIN: book.ai_genre = ...
    end

    MAIN->>EXP: export_json(books, path)
    MAIN->>EXP: export_csv(books, path)
    EXP-->>CLI: output/books.json + output/books.csv
```

---

## Trade-offs

### 1. SQLite vs Redis para cache LLM

**Decisão tomada:** Cache em SQLite local (`.cache/llm.db`).

**Alternativa considerada:** Redis em container separado via docker-compose.

**Justificativa:** O scraper é um processo batch local — não há múltiplas instâncias concorrentes que precisem de cache compartilhado. SQLite é zero-infra (sem daemon), portátil (arquivo único copiável), e suficiente para o volume de ~1000 livros. Redis adicionaria complexidade operacional (container extra, porta exposta, configuração de autenticação) sem benefício real nesse contexto. A decisão seria diferente em um sistema distribuído com workers paralelos.

### 2. requests + BeautifulSoup vs Scrapy

**Decisão tomada:** `requests` + `BeautifulSoup` + `tenacity`.

**Alternativa considerada:** Scrapy (framework completo de scraping).

**Justificativa:** O site `books.toscrape.com` tem estrutura simples, paginação linear e não usa JavaScript — não há necessidade de um framework com spider engine, pipelines de itens e middlewares. `requests` com retry manual via `tenacity` é suficiente, mais fácil de testar unitariamente (funções puras vs. spiders com estado), e elimina uma dependência pesada. Scrapy seria a escolha correta para scraping de múltiplos domínios, crawling assíncrono ou quando se precisar de middlewares (proxies, cookies, etc.).

### 3. Dataclass vs Pydantic para o modelo Book

**Decisão tomada:** `dataclasses.dataclass` da stdlib.

**Alternativa considerada:** `pydantic.BaseModel`.

**Justificativa:** Pydantic oferece validação automática de tipos, coerção e serialização JSON integrada — mas ao custo de uma dependência externa e overhead de validação. Para esse projeto, os dados vêm de HTML confiável (site fixo, não API pública arbitrária), e a validação de tipos é garantida pelo próprio parsing (ex.: `float(price_text.replace("£", ""))`). `dataclass` é suficiente, mantém zero dependências extras no modelo, e `dataclasses.asdict()` cobre a serialização necessária. A escolha por Pydantic faria sentido em uma API REST onde a entrada vem de usuários externos.
