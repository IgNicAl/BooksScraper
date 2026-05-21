# AI_USAGE.md — Uso de Inteligência Artificial no Projeto

## Introdução

O desafio Programa Trainee Crawler/RPA & IA incentivou explicitamente o uso de ferramentas de IA como acelerador de desenvolvimento. Este documento registra de forma honesta e transparente os prompts reais utilizados durante as 17 fases de construção do projeto, incluindo o que foi aceito, o que foi rejeitado e o que aprendi em cada iteração. Os prompts seguem um padrão estruturado definido em `desafio/PROMPT`, adaptado fase a fase.

---

## Prompts Utilizados

#### Prompt 1: Scraper HTTP com retry e validação de robots.txt

**Contexto:** Estava implementando o `src/scraper.py` (Fase 5) e precisava de um scraper robusto com respeito ao protocolo robots.txt, retry exponencial e paginação automática até encontrar 404.

**Prompt usado:**
```
OUTPUT ONLY. No preambles, summaries, or AI pleasantries.

=== ESTRUTURA ATUAL ===
[estrutura do projeto até a Fase 4]

=== FUNÇÕES PÚBLICAS ===
[parse_page, parse_book e funções auxiliares já existentes em src/parser.py]

=== PRÓXIMA TAREFA ===
# DELIVERABLE
Crie: `src/scraper.py`.

# ESPECIFICAÇÃO
- `requests.Session()` com header User-Agent de `config`.
- `_check_robots(session) -> bool` — usa `urllib.robotparser.RobotFileParser`
  para validar `BASE_URL + "robots.txt"`. Retorna True se permitido.
- `@retry(stop=stop_after_attempt(MAX_RETRIES), wait=wait_exponential(...))`
  em `fetch_page(url, session) -> str | None`. Retorna None em 404 sem retry.
- `scrape_all_pages() -> list[Book]`: valida robots.txt, loop até 404,
  sleep entre requests, log INFO por página.
```

**Resposta da IA:** Código completo de `src/scraper.py` com `_make_session()`, `_check_robots()`, `fetch_page()` decorado com `@retry` do tenacity, e `scrape_all_pages()` com loop de paginação, `time.sleep(REQUEST_DELAY_SECONDS)` e tratamento de 404.

**O que aceitei e por quê:** A estrutura completa foi aceita — o tratamento do `except RequestException` no `_check_robots` que assume `True` quando o `robots.txt` retorna 404 era exatamente o comportamento correto para o site `books.toscrape.com`, que não serve esse arquivo. O decorator `@retry` com backoff exponencial estava bem configurado.

**O que rejeitei/modifiquei e por quê:** Nada rejeitado nessa fase — o código passou em `ruff check` e coletou 1000 livros sem erros.

**Aprendizado:** O `urllib.robotparser.RobotFileParser` lança `urllib.error.URLError` (não `requests.RequestException`) quando o arquivo está ausente. Entender a diferença entre as bibliotecas de requisição é crítico para tratar erros de rede corretamente.

---

#### Prompt 2: Detail Scraper com parsing de tabela e breadcrumb

**Contexto:** Fase 13 — precisava extrair dados da página individual de cada livro: descrição, UPC, imposto, número de reviews e categoria a partir de HTML com estrutura específica.

**Prompt usado:**
```
OUTPUT ONLY. No preambles, summaries, or AI pleasantries.

=== ESTRUTURA ATUAL ===
[estrutura com scraper e parser já implementados]

=== PRÓXIMA TAREFA ===
# DELIVERABLE
- Modificar: `src/models.py` (estender Book)
- Criar: `src/detail_scraper.py`
- Criar: `tests/fixtures/sample_detail.html`
- Criar: `tests/test_detail_scraper.py`

# ESPECIFICAÇÃO
- `parse_detail(html: str) -> dict`:
  - description — `div#product_description` + próximo `<p>`
  - upc, tax_gbp, num_reviews — tabela `table.table-striped`
  - category — `ul.breadcrumb li:nth-child(3) a`
- `fetch_and_parse_detail(url, session) -> dict` — reusa fetch_page do scraper
```

**Resposta da IA:** Implementação completa do `parse_detail` com seletores BeautifulSoup, conversão de `tax_gbp` removendo o prefixo `£`, cast seguro de `num_reviews` para `int`, e 10 testes (5 obrigatórios + 5 edge cases).

**O que aceitei e por quê:** A lógica de parsing da tabela usando `zip([th.text for th in ...], [td.text for td in ...])` foi elegante e robusta. Aceito também os guards de `ValueError` nos campos numéricos.

**O que rejeitei/modifiquei e por quê:** O seletor original para `category` usava `li:nth-child(3)` mas o BeautifulSoup com CSS selector exige atenção ao índice base-1. Verifiquei contra o HTML real antes de confirmar.

**Aprendizado:** O seletor CSS `li:nth-child(3)` é base-1 no CSS, mas a API Python do BeautifulSoup pode se comportar diferente de um browser. Sempre validar contra a fixture real.

---

#### Prompt 3: Cache SQLite e AI Extractor com Gemini API

**Contexto:** Fase 14 — implementar cache persistente em SQLite para evitar chamadas redundantes à Gemini API, e o extrator LLM que classifica livros por gênero, humor, público-alvo e temas.

**Prompt usado:**
```
OUTPUT ONLY. No preambles, summaries, or AI pleasantries.

=== PRÓXIMA TAREFA ===
# DELIVERABLE
- Criar: `src/cache.py`, `src/ai_extractor.py`
- Atualizar: `src/models.py` (campos AI), `requirements.txt`

# ESPECIFICAÇÃO
## `src/cache.py`
SQLite local em `.cache/llm.db`. Tabela `cache(key TEXT PRIMARY KEY,
value TEXT, created_at TEXT)`.
- `get(key) -> dict | None`, `set(key, value)`, `_hash(text) -> str` SHA256

## `src/ai_extractor.py`
import requests; SYSTEM prompt para JSON estruturado;
enrich_with_llm(description) com guard GEMINI_API_KEY, cache hit/miss
(chave gemini:{model}:{description}), fallback {} em exceção.
Chamada REST a generativelanguage.googleapis.com com saída JSON.
```

**Resposta da IA:** `src/cache.py` com `_ensure_db()` usando `CREATE TABLE IF NOT EXISTS`, criação automática do diretório `.cache/`, e `src/ai_extractor.py` com o sistema de prompt em português, integração REST com `gemini-2.5-flash-lite` (via `GEMINI_MODEL`), saída estruturada `application/json`, e fallback gracioso quando `GEMINI_API_KEY` está ausente.

**O que aceitei e por quê:** A decisão de usar SHA256 como chave de cache (em vez da string bruta) foi boa — evita chaves excessivamente longas e colisões são praticamente impossíveis para esse caso de uso. O guard `if not api_key: return {}` garante que o scraper funcione offline. Usar `requests` em vez de SDK extra mantém o runtime enxuto.

**O que rejeitei/modifiquei e por quê:** Migração posterior consolidou o provedor em Gemini REST (`GEMINI_API_KEY`, `GEMINI_MODEL`) em vez de SDK proprietário — alinha com chave via Google AI Studio e remove dependência adicional.

**Aprendizado:** O padrão "cache aside" (checar cache → chamar API → salvar resultado) é simples mas eficaz para rate-limiting de APIs pagas. SHA256 como chave de cache é uma prática padrão para inputs de texto variável.

---

#### Prompt 4: Entrypoint com argparse e pipeline completo

**Contexto:** Fase 15 — integrar o pipeline completo em `src/__main__.py` com flags `--no-ai`, `--limit N` e `--no-details` para controle granular do fluxo scrape → detalhe → AI → export.

**Prompt usado:**
```
OUTPUT ONLY. No preambles, summaries, or AI pleasantries.

=== PRÓXIMA TAREFA ===
# DELIVERABLE
- Modificar: `src/__main__.py`
- Criar: `tests/test_ai_extractor.py`

# ESPECIFICAÇÃO
## Modificar `src/__main__.py`
Adicionar `argparse`:
- --no-ai flag (default False) — pula chamadas LLM
- --limit N (default None) — processa só N livros
- --no-details flag — pula scraping de detalhe

Fluxo:
1. Scrape listagem
2. Se --limit, fatie
3. Para cada Book, se não --no-details, fetch_and_parse_detail
4. Para cada Book com description, se não --no-ai, enrich_with_llm
5. Exporta normalmente
```

**Resposta da IA:** `src/__main__.py` reescrito com `_parse_args(argv=None)` (o parâmetro `argv` permite injeção em testes sem contaminar `sys.argv`), pipeline de 5 etapas com log a cada 50 livros, e `tests/test_ai_extractor.py` com 5 testes usando `unittest.mock.patch`.

**O que aceitei e por quê:** O padrão `main(argv=None)` com `argv` injetável foi uma solução elegante para o problema de testes — sem isso, os testes teriam que manipular `sys.argv` globalmente, o que causa interferência entre testes.

**O que rejeitei/modifiquei e por quê:** O patch target inicial estava errado (`requests.post` no módulo `requests` em vez de `src.ai_extractor.requests.post`). A IA identificou e corrigiu no próprio report: o patch deve ser feito no namespace onde o nome é *utilizado* (`import requests` dentro de `ai_extractor` cria binding local).

**Aprendizado:** Em Python, `unittest.mock.patch` deve apontar para onde o objeto é *usado*, não onde é *definido*. `import requests` no módulo consumidor — o patch deve ser `"src.ai_extractor.requests.post"`, não `"requests.post"`.

---

#### Prompt 5: Dockerfile multi-stage com usuário não-root

**Contexto:** Fase 9 — containerizar o scraper com imagem mínima, build em dois estágios (builder + runtime), usuário não-root por segurança, e sem EXPOSE (scraper batch não tem servidor).

**Prompt usado:**
```
OUTPUT ONLY. No preambles, summaries, or AI pleasantries.

=== PRÓXIMA TAREFA ===
# DELIVERABLE
Crie: `Dockerfile`, `.dockerignore`.

# ESPECIFICAÇÃO
## Dockerfile — multi-stage, comente CADA bloco
Stage 1: FROM python:3.11-slim AS builder
  pip install --prefix=/install -r requirements.txt
Stage 2: FROM python:3.11-slim
  useradd -m -u 1000 scraper
  COPY --from=builder /install /usr/local
  VOLUME ["/app/output"]
  USER scraper
  HEALTHCHECK NONE
  ENTRYPOINT ["python", "-m", "src"]
```

**Resposta da IA:** `Dockerfile` com dois estágios comentados bloco a bloco, `.dockerignore` excluindo `.git`, `.venv`, `__pycache__`, `tests/`, `output/`, `docs/`, `.cache/` e outros artefatos. Imagem final de 146 MB.

**O que aceitei e por quê:** A estratégia `--prefix=/install` no builder e `COPY --from=builder /install /usr/local` no runtime é a forma canônica de fazer multi-stage com pip — evita instalar pip e ferramentas de build na imagem final.

**O que rejeitei/modifiquei e por quê:** O comando `docker run` sugerido sem `:Z` falhou em Fedora com SELinux ativo. O kernel bloqueava escrita no bind-mount mesmo com `chmod 777`. Adicionei `:Z` ao volume (`-v $(pwd)/output:/app/output:Z`) — o sufixo re-rotula o diretório com o contexto `svirt_sandbox_file_t` exigido pelo SELinux.

**Aprendizado:** Em sistemas com SELinux (Fedora, RHEL), bind-mounts Docker requerem `:Z` (contexto privado) ou `:z` (compartilhado) para que o kernel permita acesso. Isso não é bug da imagem — é política de segurança do host.

---

#### Prompt 6: Pipeline GitLab CI com estágios lint/test/build/deploy

**Contexto:** Fase 11 — configurar `.gitlab-ci.yml` com pipeline completo: lint (ruff), test (pytest + cobertura), build Docker (docker:dind), deploy restrito à branch `main`.

**Prompt usado:**
```
OUTPUT ONLY. No preambles, summaries, or AI pleasantries.

=== PRÓXIMA TAREFA ===
# DELIVERABLE
Crie: `.gitlab-ci.yml`

# ESPECIFICAÇÃO
- stages: [lint, test, build, deploy]
- cache global: .venv/ por branch
- lint job: ruff check src/ tests/
- test job: pytest --cov --cov-fail-under=80
- build job: docker:dind, docker build + push
- deploy job: only main branch
- variáveis: PYTHONDONTWRITEBYTECODE, PIP_NO_CACHE_DIR
```

**Resposta da IA:** `.gitlab-ci.yml` com 4 estágios, `image: python:3.11-slim` global, cache de `.venv/` por `$CI_COMMIT_REF_SLUG`, `before_script` compartilhado para instalar deps, job de build com `services: [docker:dind]` e job de deploy com `rules: [{if: '$CI_COMMIT_BRANCH == "main"'}]`.

**O que aceitei e por quê:** A estrutura com `before_script` no bloco `default:` foi eficiente — evita repetir a instalação de dependências em cada job. O uso de `rules:` em vez do deprecated `only:` foi a abordagem moderna correta.

**O que rejeitei/modifiquei e por quê:** Nada rejeitado — o YAML passou na validação com `python -c "import yaml; yaml.safe_load(...)"` sem erros.

**Aprendizado:** O GitLab CI moderno prefere `rules:` sobre `only:/except:` — mais expressivo e sem ambiguidades com pipelines de merge request. A variável `$CI_COMMIT_REF_SLUG` é a forma canônica de criar cache por branch sem caracteres especiais.

---

#### Prompt 7: Tooling com Makefile e pre-commit hooks

**Contexto:** Fase 12 — padronizar fluxo de desenvolvimento com Makefile (targets reutilizáveis) e pre-commit (ruff + formatação automática antes de cada commit).

**Prompt usado:**
```
OUTPUT ONLY. No preambles, summaries, or AI pleasantries.

=== PRÓXIMA TAREFA ===
# DELIVERABLE
Crie: `Makefile`, `.pre-commit-config.yaml`.

# ESPECIFICAÇÃO
## Makefile — TABs reais, targets .PHONY:
help, install, install-dev, lint, format, test, test-cov,
run, docker-build, docker-run, compose-up, compose-down, clean

## .pre-commit-config.yaml
ruff + ruff-format (astral-sh/ruff-pre-commit v0.6.9)
end-of-file-fixer, trailing-whitespace, check-yaml,
check-added-large-files (maxkb=500)
```

**Resposta da IA:** `Makefile` com todos os targets, help gerado via `grep` no próprio Makefile, e `.pre-commit-config.yaml` com 2 repos e 6 hooks.

**O que aceitei e por quê:** O target `help` auto-documentado via `grep -E '^[a-zA-Z_-]+:.*?## .*$$'` é um padrão elegante — o Makefile se documenta a partir dos comentários `##` nos targets.

**O que rejeitei/modifiquei e por quê:** O primeiro `pre-commit run --all-files` reformatou 5 arquivos e falhou. A IA havia gerado código com zip sem `strict=True` (violação B905 do ruff) em `test_exporter.py`. Corrigi adicionando `strict=True` ao `zip()` para satisfazer o linter.

**Aprendizado:** O ruff com B905 exige `strict=True` em `zip()` quando se faz iteração paralela — é uma proteção contra bugs silenciosos onde listas de comprimentos diferentes produzem resultados truncados sem aviso.

---

## Onde a IA falhou comigo

### Caso 1: Patch target errado no mock de `requests.post`

**Sugestão errada da IA:** Nos primeiros testes de `test_ai_extractor.py`, a IA sugeriu `@patch("requests.post")` como decorator de mock — apontando para o módulo de origem da biblioteca.

**Como identifiquei o problema:** Os testes passavam mas não mockavam corretamente a chamada — o código real em `src/ai_extractor.py` continuava fazendo HTTP real e falhava por ausência de `GEMINI_API_KEY` ou por erro de rede, em vez de retornar o mock. O teste que deveria verificar "retorna dict parseado da API" passava pelo motivo errado.

**Como corrigi:** Alterei para `@patch("src.ai_extractor.requests.post")` — o patch deve interceptar o nome no namespace onde ele é *utilizado* (`import requests` em `src/ai_extractor`), não onde é *definido*. Após a correção, os 6 testes passaram com mock real e sem chamadas de rede.

---

### Caso 2: Bind-mount Docker sem suporte a SELinux

**Sugestão errada da IA:** O comando `docker run --rm -v $(pwd)/output_docker:/app/output books-scraper:test` foi gerado sem o sufixo `:Z` no volume.

**Como identifiquei o problema:** O container subia sem erros mas não criava os arquivos `books.json` e `books.csv` no diretório host. O log do container mostrava `PermissionError: [Errno 13] Permission denied: '/app/output/books.json'` — mesmo com `chmod 777` no diretório, o kernel rejeitava a escrita.

**Como corrigi:** Identifiquei via `ls -Z output_docker/` que o contexto SELinux do diretório era `user_home_t`, incompatível com o processo do container (que roda com `svirt_sandbox_file_t`). Adicionei `:Z` ao bind-mount para re-rotular automaticamente: `docker run --rm -v $(pwd)/output_docker:/app/output:Z books-scraper:test`. O Dockerfile e a imagem estavam corretos — o problema era exclusivo do ambiente host com SELinux enforcing.
