# 📚 Books Scraper — Desafio Técnico IN8 Trainee Crawler/RPA & IA

[![pipeline status](https://gitlab.com/IgNicAl/books-scraper/badges/main/pipeline.svg)](https://gitlab.com/IgNicAl/books-scraper/-/pipelines)
[![coverage report](https://gitlab.com/IgNicAl/books-scraper/badges/main/coverage.svg)](https://gitlab.com/IgNicAl/books-scraper/-/pipelines)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/release/python-311/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## Visão Geral

**Books Scraper** é um pipeline de extração, enriquecimento e exportação de dados para o catálogo público [books.toscrape.com](https://books.toscrape.com). O sistema percorre todas as 50 páginas de listagem, acessa cada página de detalhe para coletar UPC, impostos, número de avaliações e categoria, depois enriquece a descrição de cada livro com análise literária gerada por um LLM (Gemini), exportando o resultado final em JSON e CSV prontos para consumo.

O projeto existe para demonstrar boas práticas de coleta responsável de dados — respeito ao `robots.txt`, `User-Agent` identificável, delay entre requisições, retry exponencial com `tenacity` — combinadas com enriquecimento de dados via IA generativa e cache persistente que evita cobranças duplicadas. Todo o ciclo é testado automaticamente (>80 % de cobertura) e containerizado para entrega reproduzível.

---

## Stack Técnica

- **Python 3.11** — runtime
- **requests 2.32** — HTTP com sessão reutilizável
- **BeautifulSoup4 + lxml** — parsing HTML
- **tenacity 9.0** — retry exponencial com backoff
- **python-dotenv 1.0** — carrega credenciais de `.env` no startup
- **Gemini API** — enriquecimento via REST usando `requests`
- **SQLite (stdlib)** — cache persistente de resultados LLM
- **pytest + pytest-cov** — testes e cobertura
- **ruff** — lint e formatação
- **Docker** (multi-stage) + **docker-compose**
- **GitLab CI/CD** — pipeline lint → test → build → deploy

---

## Arquitetura

```mermaid
flowchart LR
  A[scraper] --> B[parser]
  B --> C[detail_scraper]
  C --> D[ai_extractor]
  D --> E[(SQLite cache)]
  C --> F[exporter]
  D --> F
  F --> G[(output/)]
```

**Fluxo de dados:**

1. `scraper` — crawl paginado de listings; respeita `robots.txt`; retry exponencial
2. `parser` — transforma HTML de listing em objetos `Book`
3. `detail_scraper` — visita cada URL de detalhe para enriquecer UPC, categoria, etc.
4. `ai_extractor` — envia descrição ao Gemini; verifica cache antes de cada chamada
5. `cache` — SQLite local em `.cache/llm.db`; chave = SHA-256 da descrição
6. `exporter` — serializa lista de `Book` em `output/books.json` e `output/books.csv`

---

## Configuração (`.env`)

Credenciais e opções de runtime ficam em um arquivo `.env` na raiz do projeto. O template versionado é [`.env.example`](.env.example) — copie-o, preencha os valores e **nunca** commite o `.env` (já está no `.gitignore`).

```bash
cp .env.example .env
```

| Arquivo | Versionado? | Uso |
|---|---|---|
| `.env.example` | Sim | Template com nomes das variáveis e defaults seguros |
| `.env` | Não | Suas chaves e overrides locais |

Ao rodar `python -m src`, o entrypoint chama `load_dotenv()` ([`src/__main__.py`](src/__main__.py)): variáveis do `.env` entram em `os.environ` sem sobrescrever valores já exportados no shell (útil em CI e testes).

Com **Docker Compose**, o serviço `scraper` usa `env_file: .env` além da interpolação `${VAR:-}` no `docker-compose.yml`.

---

## Quickstart — Rodando localmente sem Docker

```bash
# 1. Clone e entre no diretório
git clone https://gitlab.com/IgNicAl/books-scraper.git
cd books-scraper

# 2. Crie e ative o virtualenv (Python 3.11+)
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Instale dependências de produção
pip install -r requirements.txt

# 4. (Opcional) Configure credenciais — ver seção "Configuração (.env)"
cp .env.example .env
# Edite .env: GEMINI_API_KEY=sua-chave-gemini

# 5. Execute o scraper (lê .env automaticamente)
python -m src

# Para pular AI e detalhes (mais rápido, sem custo):
python -m src --no-ai --no-details

# Para testar com apenas 10 livros:
python -m src --limit 10 --no-ai

# 6. Resultados em output/
ls output/
# books.json  books.csv
```

---

## Quickstart — Rodando com Docker

```bash
# Build da imagem
docker build -t books-scraper:latest .

# Credenciais (recomendado): use o mesmo .env do desenvolvimento local
cp .env.example .env
# Edite .env com GEMINI_API_KEY=...

mkdir -p output

# Com AI — injeta variáveis do .env no container
docker run --rm \
  --env-file .env \
  -v "$(pwd)/output:/app/output" \
  books-scraper:latest

# Alternativa: passar só a chave via -e
docker run --rm \
  -v "$(pwd)/output:/app/output" \
  -e GEMINI_API_KEY="sua-chave-gemini" \
  books-scraper:latest

# Sem AI (não precisa de .env nem chave):
docker run --rm \
  -v "$(pwd)/output:/app/output" \
  books-scraper:latest \
  python -m src --no-ai --no-details
```

> **Nota SELinux (Fedora/RHEL):** adicione `:Z` ao bind-mount para re-rotular o contexto SELinux corretamente:
> ```bash
> docker run --rm -v "$(pwd)/output:/app/output:Z" books-scraper:latest
> ```

---

## Quickstart — Rodando com docker-compose

```bash
# 1. Configure credenciais (obrigatório só se for usar AI)
cp .env.example .env
# Edite .env: GEMINI_API_KEY=sua-chave-gemini

# 2. Sobe scraper (+ postgres declarado para evolução futura)
docker compose up

# Apenas o scraper, sem postgres
docker compose up scraper

# Em background
docker compose up -d scraper

# Parar e remover volumes
docker compose down -v
```

O serviço `scraper` declara `env_file: .env` e repassa `GEMINI_API_KEY`, `GEMINI_MODEL` e `LOG_LEVEL` ao container. Se `.env` não existir, crie a partir de [`.env.example`](.env.example) ou rode com `--no-ai` (a etapa AI é ignorada sem chave).

---

## Variáveis de Ambiente

Defina no `.env`, no shell (`export VAR=...`) ou no `docker run -e` / Compose. Prioridade prática: **shell > `.env`** (o `load_dotenv()` não sobrescreve variáveis já definidas).

| Variável | Obrigatória | Default | Descrição |
|---|---|---|---|
| `GEMINI_API_KEY` | Não* | — | Chave da Gemini API para enriquecimento AI. Se ausente, a etapa AI é pulada. |
| `GEMINI_MODEL` | Não | `gemini-2.5-flash-lite` | Modelo Gemini usado no enriquecimento. |
| `GEMINI_REQUEST_DELAY_SECONDS` | Não | `0` (local) / `6` (Compose) | Intervalo mínimo entre chamadas Gemini; reduz 429 no free tier. |
| `LOG_LEVEL` | Não | `INFO` | Nível de log no container Compose (`DEBUG`, `INFO`, `WARNING`, `ERROR`). |

> *Obrigatória somente se `--no-ai` **não** for passado e enriquecimento for desejado.

Exemplo mínimo de `.env` (copie de `.env.example`):

```env
GEMINI_API_KEY=sua-chave-gemini
GEMINI_MODEL=gemini-2.5-flash-lite
GEMINI_REQUEST_DELAY_SECONDS=6
LOG_LEVEL=INFO
```

### Troubleshooting (Gemini / AI)

Com IA ativa (sem `--no-ai`) e `GEMINI_API_KEY` definida no ambiente, o pipeline valida a chave **antes** do scraping (`GET` no modelo configurado). Sucesso: log `GEMINI_API_KEY validada com sucesso`. Chave inválida: o processo encerra com código 1 e não inicia o scraping. Se a variável estiver ausente, a etapa AI é ignorada (comportamento anterior).

Se o scraping e o detail scraping concluem, mas os campos `ai_*` ficam vazios e o log mostra `Falha no enriquecimento AI via Gemini`:

1. Confirme uma chave válida em [Google AI Studio](https://aistudio.google.com/apikey) (`GEMINI_API_KEY` no `.env` ou `--env-file .env` no Docker).
2. Teste com poucos livros antes do catálogo completo: `python -m src --limit 3`.
3. Leia o corpo do erro no log (até 500 caracteres após o `—`); mensagens comuns: `API key not valid`, `INVALID_ARGUMENT`.
4. Se persistir com `gemini-2.5-flash-lite`, tente `GEMINI_MODEL=gemini-2.5-flash` no `.env`.
5. O extrator tenta primeiro saída estruturada (`responseMimeType` + `responseSchema`); em HTTP 400, repete só com o prompt JSON (sem schema). Em HTTP 429, aguarda e reintenta (não faz fallback duplo).
6. Free tier da Gemini tem cota baixa (~10–20 req/min para `flash-lite`). Use `GEMINI_REQUEST_DELAY_SECONDS=6` no `.env` e espere ~100 min para 1000 livros, ou rode com `--limit` / `--no-ai`.

---

## CLI Flags

| Flag | Tipo | Default | Descrição |
|---|---|---|---|
| `--no-ai` | bool (flag) | `False` | Pula todas as chamadas ao LLM. Campos `ai_*` ficam vazios. Útil para testes ou quando `GEMINI_API_KEY` não está disponível. |
| `--no-details` | bool (flag) | `False` | Pula o scraping de páginas de detalhe. Campos `description`, `upc`, `tax_gbp`, `num_reviews` e `category` ficam em branco/zero. |
| `--limit N` | int | `None` (sem limite) | Processa apenas os primeiros `N` livros após o scraping de listings. Ideal para depuração rápida. |

**Exemplos:**

```bash
# Scraping completo com AI
python -m src

# Somente listings — sem detalhe nem AI (mais rápido)
python -m src --no-ai --no-details

# Teste rápido com 5 livros, sem custo de API
python -m src --limit 5 --no-ai

# Com limite e detalhe, sem AI
python -m src --limit 20 --no-ai
```

---

## Schema dos Dados

### Campos

| Campo | Tipo | Exemplo | Descrição |
|---|---|---|---|
| `title` | `str` | `"A Light in the Attic"` | Título do livro |
| `price_gbp` | `float` | `51.77` | Preço em libras esterlinas |
| `rating` | `int` | `3` | Avaliação de 1 a 5 estrelas |
| `availability` | `str` | `"In stock"` | Disponibilidade no estoque |
| `thumbnail_url` | `str` | `"https://books.toscrape.com/media/..."` | URL da imagem de capa |
| `detail_url` | `str` | `"https://books.toscrape.com/catalogue/..."` | URL da página de detalhe |
| `scraped_at` | `str` | `"2026-05-20T22:55:07+00:00"` | Timestamp ISO-8601 UTC do scraping |
| `description` | `str` | `"It's hard to imagine a world..."` | Sinopse extraída da página de detalhe |
| `upc` | `str` | `"a897fe39b1053632"` | Universal Product Code |
| `tax_gbp` | `float` | `0.0` | Imposto em libras esterlinas |
| `num_reviews` | `int` | `0` | Número de avaliações |
| `category` | `str` | `"Poetry"` | Categoria do livro (breadcrumb) |
| `ai_genre` | `str` | `"Poetry"` | Gênero inferido pelo LLM |
| `ai_mood` | `str` | `"Whimsical"` | Tom/atmosfera inferido pelo LLM |
| `ai_audience` | `str` | `"All ages"` | Público-alvo inferido pelo LLM |
| `ai_themes` | `list[str]` | `["imagination", "humor"]` | Temas principais inferidos pelo LLM |

### Exemplo JSON (1 livro completo)

```json
{
  "title": "A Light in the Attic",
  "price_gbp": 51.77,
  "rating": 3,
  "availability": "In stock",
  "thumbnail_url": "https://books.toscrape.com/media/cache/2c/da/2cdad67c44b002e7ead0cc35693c0e8b.jpg",
  "detail_url": "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
  "scraped_at": "2026-05-20T22:55:07.209099+00:00",
  "description": "It's hard to imagine a world without A Light in the Attic. This now-classic collection of poetry and drawings from Shel Silverstein celebrates its 20th anniversary with this special edition.",
  "upc": "a897fe39b1053632",
  "tax_gbp": 0.0,
  "num_reviews": 0,
  "category": "Poetry",
  "ai_genre": "Poetry",
  "ai_mood": "Whimsical",
  "ai_audience": "All ages",
  "ai_themes": ["imagination", "humor", "childhood"]
}
```

### Exemplo CSV (header + 2 linhas)

```csv
title,price_gbp,rating,availability,thumbnail_url,detail_url,scraped_at,description,upc,tax_gbp,num_reviews,category,ai_genre,ai_mood,ai_audience,ai_themes
"A Light in the Attic",51.77,3,In stock,https://books.toscrape.com/media/cache/2c/da/2cdad67c44b002e7ead0cc35693c0e8b.jpg,https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html,2026-05-20T22:55:07+00:00,"It's hard to imagine a world without A Light in the Attic...",a897fe39b1053632,0.0,0,Poetry,Poetry,Whimsical,All ages,"['imagination', 'humor', 'childhood']"
"Tipping the Velvet",53.74,1,In stock,https://books.toscrape.com/media/cache/26/0c/260c6ae16bce31c8f8c95daddd9f4a1c.jpg,https://books.toscrape.com/catalogue/tipping-the-velvet_999/index.html,2026-05-20T22:55:07+00:00,"A dazzling debut novel set in Victorian England...",90fa9e7e2851f4d8,0.0,0,Historical Fiction,Historical Fiction,Romantic,Adult,"['identity', 'LGBTQ', 'coming-of-age']"
```

---

## Estrutura do Projeto

```
books-scraper/
├── .env.example                # Template de variáveis (versionado)
├── .env                        # Credenciais locais (gitignored — não commitar)
├── .gitlab-ci.yml              # Pipeline: lint → test → build → deploy
├── .dockerignore               # Exclui .venv, .env, output, __pycache__ da imagem
├── .gitignore
├── .pre-commit-config.yaml     # Hooks ruff para commits locais
├── Dockerfile                  # Build multi-stage (builder + runtime)
├── Makefile                    # Atalhos: make run, make test, make lint
├── HANDOFF.md                  # Notas de entrega por fase
├── docker-compose.yml          # scraper + postgres (evolução futura)
├── pyproject.toml              # Metadata do projeto, ruff, pytest
├── requirements.txt            # Deps runtime (pinadas)
├── requirements-dev.txt        # Deps de dev (pytest, ruff)
├── uv.lock                     # Lockfile uv
├── output/                     # Dados extraídos (não versionados)
│   ├── .gitkeep
│   ├── books.json              # 1000 livros em JSON
│   └── books.csv               # 1000 livros em CSV
├── .cache/
│   └── llm.db                  # Cache SQLite de resultados LLM
└── src/
    ├── __init__.py
    ├── __main__.py             # Entrypoint CLI, load_dotenv(), orquestração
    ├── config.py               # Constantes (URLs, delays, timeouts)
    ├── models.py               # Dataclass Book (16 campos)
    ├── scraper.py              # Crawl paginado + robots.txt + retry
    ├── parser.py               # Parse HTML listing → Book
    ├── detail_scraper.py       # Parse página de detalhe → enriquecimento
    ├── cache.py                # Cache SQLite para resultados LLM
    ├── ai_extractor.py         # Enriquecimento via Gemini API
    └── exporter.py             # Serialização JSON + CSV
tests/
    ├── __init__.py
    ├── fixtures/               # HTMLs estáticos para testes unitários
    │   └── sample_detail.html
    ├── test_config.py
    ├── test_exporter.py
    ├── test_main.py
    ├── test_parser.py
    ├── test_scraper.py
    ├── test_ai_extractor.py
    └── test_detail_scraper.py
```

---

## Pipeline CI/CD

O arquivo `.gitlab-ci.yml` define quatro estágios executados em sequência a cada push.

**lint** — Executa `ruff check src/ tests/` em uma imagem `python:3.11-slim`. Qualquer erro de lint falha o pipeline imediatamente, antes de qualquer execução de teste. Isso garante que código mal formatado ou com imports não utilizados nunca avance para os próximos estágios.

**test** — Instala as dependências de dev (`requirements-dev.txt`) e executa `pytest --cov-report=xml --cov-report=term`. O resultado de cobertura é extraído via regex e publicado como artefato Cobertura no GitLab, habilitando o widget de cobertura nas MRs. O gate configurado no `pyproject.toml` é `--cov-fail-under=80`, ou seja, cobertura abaixo de 80 % falha o estágio.

**build** — Usa `docker:24` com `docker:24-dind` para construir e publicar a imagem no GitLab Container Registry. Aproveita `--cache-from` com a tag `:latest` para reutilizar camadas já buildadas, reduzindo o tempo de build em ~60 % em builds subsequentes. Publica duas tags: `:<sha>` (imutável) e `:latest`.

**deploy** — Executado somente em pushes na branch `main`. Simula um deploy ECS Fargate via `aws ecs update-service`, substituindo a imagem de produção pela tag `:<sha>` do build atual. Em um ambiente real, este estágio precisaria de variáveis CI com credenciais AWS e do nome real do cluster/serviço.

---

## Decisões Técnicas

- **BS4+lxml vs Scrapy:** `Scrapy` adiciona overhead de framework (Spider, Item Pipeline, Middlewares) desnecessário para um único domínio com paginação linear. `requests` + `BeautifulSoup4/lxml` mantém o código legível, testável sem mocks de framework e sem curva de aprendizado adicional.

- **Delay de 0,5 s entre páginas:** `books.toscrape.com` é um site de prática; mesmo assim, o delay evita sobrecarga no servidor e demonstra scraping responsável. O valor foi escolhido como equilíbrio entre velocidade (~26 livros/s no benchmark) e cortesia.

- **User-Agent identificável:** `IN8-Trainee-Scraper/1.0 (+contact@example.com)` permite que o operador do site identifique e contate o bot caso necessário. É uma boa prática ética e exigida por muitos `robots.txt`.

- **robots.txt com fallback permissivo:** `_check_robots` tenta buscar `robots.txt`; em caso de erro (inclui 404, que é o comportamento do site), assume permitido e loga um WARNING. Isso segue a RFC de `robots.txt`: ausência de arquivo = sem restrições.

- **Retry exponencial com tenacity:** `stop_after_attempt(3)` + `wait_exponential(min=2, max=10)` cobre falhas transitórias de rede sem loops infinitos. O `reraise=True` preserva o traceback original para debug.

- **`dataclass` vs Pydantic:** Para um modelo de dados simples e sem validação em runtime de entrada externa (os dados vêm de HTML controlado pelo parser), `dataclass` é suficiente, sem dependência adicional e com `asdict()` nativo para serialização.

- **Docker multi-stage:** O estágio `builder` instala dependências em `/install` com `--prefix`; o estágio `runtime` copia apenas `/install` e o código-fonte. Isso mantém a imagem final sem `pip`, caches de compilação ou arquivos temporários — resultado ~40 % menor que um single-stage equivalente.

- **Ausência de `EXPOSE`:** O scraper é um processo batch que não escuta em nenhuma porta. Declarar `EXPOSE` seria enganoso e poderia sugerir incorretamente que há um serviço HTTP exposto.

- **Cache SQLite para LLM:** Chamadas ao Gemini são idempotentes para a mesma descrição. O cache SHA-256 → JSON evita cobranças duplicadas em re-runs e acelera reprocessamentos. SQLite é zero-infra e suficiente para o volume de dados (≤1000 entradas únicas por catálogo).

- **Escolha de Gemini Flash-Lite:** `gemini-2.5-flash-lite` é o default por ser suficiente para classificação estruturada curta e ter acesso simples via Google AI Studio. O modelo pode ser trocado por `GEMINI_MODEL` sem mudar código.

- **`.env` + python-dotenv:** Credenciais ficam fora do código e do Git. O carregamento ocorre só no entrypoint (`__main__.py`), evitando efeitos colaterais em testes que importam `ai_extractor` diretamente. `load_dotenv()` sem `override` preserva variáveis do shell/CI sobre o arquivo local.

---

## Custos Estimados (AI)

Baseado no uso da Gemini API pelo Google AI Studio e no catálogo completo de 1000 livros.

| Métrica | Valor |
|---|---|
| Livros processados | 1.000 |
| Tokens de entrada / livro (sistema + descrição) | ~230 |
| Tokens de saída / livro (JSON) | ~80 |
| Total tokens de entrada | ~230.000 |
| Total tokens de saída | ~80.000 |
| Modelo default | `gemini-2.5-flash-lite` |
| Re-runs com cache hit | sem nova chamada à API |

> A Gemini API possui free tier sujeito a cotas da conta/projeto. Consulte a página de preços e limites do Google AI Studio para valores atuais.  
> O cache SQLite garante que descrições já processadas não geram nova chamada à API, tornando re-runs essencialmente gratuitos dentro do mesmo modelo.

---

## O Que Eu Faria Com Mais Tempo

- **Playwright para conteúdo dinâmico:** `books.toscrape.com` é estático, mas sites reais frequentemente renderizam catálogos via JavaScript. Playwright substituiria `requests` para esses casos.

- **Persistência real em Postgres:** O `docker-compose.yml` já declara o serviço `postgres`. Com mais tempo, substituiria o export CSV/JSON por `INSERT ON CONFLICT DO UPDATE` em uma tabela `books`, com índice em `upc` como chave natural.

- **OpenTelemetry:** Instrumentação com spans no scraper, no extractor e no cache (trace de latência por página, por chamada LLM, hits/misses). Exportação para Jaeger local no compose.

- **Deduplicação por hash de conteúdo:** Calcular `SHA-256(title + upc)` para detectar livros duplicados entre runs, evitando re-enriquecimento desnecessário mesmo sem cache LLM.

- **Circuit breaker:** Se a Gemini API retornar erros consecutivos (5xx/429), parar de tentar para o run atual em vez de falhar cada livro individualmente com logging.

- **Métricas Prometheus:** Contador de páginas scraped, histograma de latência por request, gauge de cache hit rate — exportados via endpoint `/metrics` ou arquivo de texto para o Prometheus local no compose.

- **Deploy ECS Fargate real:** O estágio `deploy` do CI hoje é simulado com `echo`. Completaria com `aws ecs update-service` real, task definition com `secrets manager` para `GEMINI_API_KEY` e alarme CloudWatch para falhas de task.

---

## Uso de IA no Desafio

Claude Code (claude-sonnet-4-6) foi utilizado como assistente de desenvolvimento ao longo de todas as fases do desafio — desde o scaffold inicial até a escrita de testes, configuração do CI/CD e documentação. O modelo foi usado para geração de código, revisão de cobertura de testes, depuração de falhas de ambiente (venv quebrado, SELinux no Docker) e para decidir trade-offs arquiteturais (dataclass vs Pydantic, retry strategy, cache design). Todo o código gerado foi revisado, ajustado e validado antes de ser commitado.

Para um log completo das interações, prompts utilizados e raciocínio por trás de cada decisão, consulte [`AI_USAGE.md`](AI_USAGE.md).

---

## Licença

Este projeto está licenciado sob a [MIT License](LICENSE).

```
MIT License — Copyright (c) 2026 IgNicAl
```
