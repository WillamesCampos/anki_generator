# PRD — Sistema de Flashcards Inteligente (Anki + IA)

> **Como usar este documento**: este é o guia de planejamento e execução do projeto. As regras técnicas mandatórias (o "como" e os limites invioláveis) vivem em [`PROMPT_REFINADO.md`](PROMPT_REFINADO.md) — este PRD não repete essas regras em detalhe, apenas referencia onde encontrá-las. Toda sprint aqui DEVE respeitar `<regra_obrigatoria>`, `<restricao>` e `<ponto_critico>` definidos lá. A **Sprint 0** já tem um plano de execução detalhado em `openspec/changes/migrate-to-django-microservices-architecture/tasks.md`, criado via `/opsx:propose` — quando essa sprint começar, use `/opsx:apply` para executá-la.

## 1. Visão Geral do Produto

Plataforma de flashcards inspirada no Anki, com um agente de IA que dá feedback de estudo, sugere novos cards/decks, envia lembretes via WhatsApp e gera relatórios periódicos de desempenho em PDF. Projeto pessoal com objetivo duplo: entregar um produto funcional e servir de veículo de aprendizado guiado (system design, Terraform/AWS, Kubernetes) via mentoria.

## 2. Funcionalidades Obrigatórias

Fonte de verdade: `<funcionalidades_obrigatorias>` em `PROMPT_REFINADO.md`.

| ID | Funcionalidade | Resumo |
|---|---|---|
| `flashcards-core` | Flashcards core | Deck → categoria → card, repetição espaçada |
| `feedback-ia` | Agente de IA | Analisa desempenho, dá feedback diário, sugere cards/decks |
| `notificacao-whatsapp` | Lembretes WhatsApp | Via Evolution API, respeitando meta de estudo |
| `relatorio-semanal-email` | Relatório semanal PDF | Por e-mail, com estatísticas + resumo de evolução |
| `home-dashboard` | Home | Último deck, meta/%, feedback do dia, gráfico (exportável a PDF) |
| `exportacao-anki` | Exportação Anki | `.apkg` compatível com o Anki real |

## 3. Arquitetura Técnica (resumo)

Fonte de verdade completa: `<stack_tecnologica>` e `<arquitetura>` em `PROMPT_REFINADO.md`. Resumo:

- **Backend principal**: Django + DRF (`django/core` + `django/apps/`), multi-tenant, URLs versionadas, PostgreSQL para `auth`/`Permission`/`Group`.
- **Persistência de domínio**: MongoDB (deck/card/estatísticas).
- **Microsserviços FastAPI** (MVC), em `microservices/<nome>/`: geração de documentos/exportação Anki → agente de IA (LangChain/LangGraph) → WhatsApp (Evolution API) — nessa ordem.
- **Estrutura do monorepo**: `django/` (backend principal), `microservices/<nome>/` (um por serviço), `frontend/` (SPA React) — cada unidade implantável em sua própria pasta na raiz; `docker-compose.yml`/`Makefile` orquestram todas elas a partir da raiz.
- **Assincronismo**: Celery + RabbitMQ (broker) + Redis (result backend/cache) — nada bloqueia o ciclo request/response.
- **Frontend**: SPA React, build estático hospedado em AWS S3. A AWS também guarda as exportações `.apkg` num bucket S3 privado (Sprint 11, ver `exportacao-anki-s3-cache`) — sem nenhum outro recurso AWS.
- **Gráficos**: client-side no React, sem microsserviço dedicado.
- **Deploy real**: VPS Hostinger, Docker Compose (não Kubernetes, não Terraform/AWS — ver seção 10).
- **Observabilidade**: logs estruturados → Prometheus/Grafana → node_exporter → exporter RabbitMQ/Celery.
- **Design**: `design_system/design-system.html` é a fonte única de verdade visual.

## 4. Requisitos Não-Funcionais

- **Responsividade**: sistema funcional em qualquer tamanho de tela.
- **Segurança**: isolamento multi-tenant rigoroso, permissões de arquivos/mídia, sem dados sensíveis expostos.
- **UI/UX**: aderência estrita ao design system, bom contraste, jornadas fluidas.
- **UX de tarefas assíncronas**: loading no botão + aviso "você será notificado" + notificação in-app ao concluir — nunca bloqueante.
- **Performance**: filtros/telas/processos rápidos, meta de escala de design = 10k usuários ativos (ver `<escala>`).
- **Demonstração**: `management command` de seed com dados fake cobrindo múltiplos cenários/usuários/datas.

## 5. Critérios de Aceite Globais

Lista completa em `<criterios_de_aceite>` de `PROMPT_REFINADO.md` (12 itens) — cada sprint abaixo referencia quais critérios ela ajuda a satisfazer.

## 6. Decisões de Arquitetura Já Tomadas

Todas em `<decisoes_resolvidas>` de `PROMPT_REFINADO.md`. Resumo rápido:

| Decisão | Resultado |
|---|---|
| Fila | RabbitMQ |
| VPS | Hostinger (confirmar preço de renovação) |
| Orquestração | Docker Compose (Kubernetes é trilha de estudo separada) |
| Banco relacional Django | PostgreSQL (containerizado local e prod) |
| Stack de gráficos | Client-side React |
| Hospedagem frontend | AWS S3 |
| Armazenamento das exportações `.apkg` | Bucket S3 privado (Sprint 11 — revisa `s3-frontend-confirmado`) |
| Deploy real | VPS (não AWS) |
| Terraform/AWS | Trilha de estudo separada, desacoplada |
| Domínio | Cloudflare (registrador), sem pressa |
| Rate limiting | 10 req/s |
| Meta de escala | 10k usuários ativos (design, não infra) |
| Observabilidade | logs → métricas → host → fila/DLQ |
| Ordem microsserviços | Documentos → IA → WhatsApp |

Únicas pendências reais: dashboards/alertas do Grafana (detalhamento fino, via `backend-mentor` na Sprint 17) e o mapeamento de idempotência (`<ponto_critico id="idempotencia-revisao">`, Sprint 18).

---

## 7. Roadmap de Sprints

> **Convenção de testes**: a partir da Sprint 1, toda sprint inclui uma tarefa final de testes automatizados (pytest/pytest-django no Django, pytest+httpx nos microsserviços FastAPI), escrita depois que as tarefas de feature da sprint estiverem implementadas — não TDD, testes ao final de cada leva de tarefas executadas. A Sprint 0 (fundação) ficou intencionalmente sem essa infraestrutura. **A partir da Sprint 11, TDD**: cada tarefa de comportamento começa por um teste que falha (RED, visto falhar pelo motivo certo), depois o código mínimo (GREEN) e o refactor — decisão do usuário, com a skill `test-driven-development` (obra/superpowers) instalada globalmente para Claude Code, Codex, Copilot e OpenCode. Os grupos de testes no fim dos `tasks.md` passam a ser o checklist do que precisa ficar coberto, não uma etapa posterior.

### Sprint 0 — Fundação de Arquitetura (Django + Domínio + Ambiente Local)

**Objetivo**: sair do monólito FastAPI incompleto atual para o esqueleto da arquitetura-alvo, sem nenhuma feature de produto ainda. **Plano de execução detalhado** em `openspec/changes/migrate-to-django-microservices-architecture/tasks.md` (8 grupos, ~40 tarefas), executado via `/opsx:apply`. **Concluída** — ver `CHANGELOG.md`.

- [x] 0.1 Criar projeto Django (`core` + `apps/`, dentro de `django/`), PostgreSQL para auth, settings segregados por ambiente
- [x] 0.2 Consolidar domínio reaproveitável de `legacy/` (entities Card/Deck/GenerationSession, repositórios Mongo) em `django/apps/decks/`
- [x] 0.3 `docker-compose.yml` na raiz: Django, Postgres, MongoDB, Redis, RabbitMQ, non-root, entrypoint
- [x] 0.4 Corrigir `Makefile` e unificar `pyproject.toml`/`requirements.txt`
- [x] 0.5 Reclassificar o FastAPI atual como microsserviço de documentos (`microservices/document-generator/`)
- [x] 0.6 Remover `legacy/` após migração validada
- [x] 0.7 Atualizar changelog
- [x] 0.8 Reorganizar a raiz do monorepo: `django/` (backend principal), `microservices/<nome>/` (um por microsserviço), `frontend/` (placeholder da Sprint 3) — cada unidade implantável como pasta própria, `docker-compose.yml`/`Makefile` continuam na raiz

*Critérios de aceite relevantes: 8, 10.*

---

### Sprint 1 — Autenticação & Multi-tenant

**Objetivo**: base de segurança sobre a qual todo o resto é construído — nada de feature de produto avança sem isso. **Concluída** — ver `openspec/changes/sprint-1-autenticacao-multi-tenant/` e `CHANGELOG.md`.

- [x] 1.1 Model de usuário reaproveitando o nativo do Django + `email` como campo único (`django/apps/accounts/models.py`)
- [x] 1.2 Autenticação via Google (OAuth) — `django-allauth` + `dj-rest-auth` + `simplejwt`; ⚠️ requer `GOOGLE_OAUTH_CLIENT_ID`/`SECRET` reais (Google Cloud Console) para o fluxo completo funcionar de ponta a ponta — ainda não configurado
- [x] 1.3 Lógica de permissões sobre `Permission`/`Group` nativos do Django (sem sistema paralelo) — validado com o `User` customizado
- [x] 1.4 Mixin/base de queryset que filtra por tenant em toda query (`TenantOwnedModel`/`TenantOwnedQuerySet`) — testado explicitamente contra acesso cross-tenant
- [x] 1.5 Model/mixin de auditoria (`created_at/by`, `updated_at/by`), preenchido automaticamente pelos serializers a partir da request (`AuditMixin`/`AuditSerializerMixin`)
- [x] 1.6 Implementar rate limiting (10 req/s por usuário/cliente, atualizado na Sprint 7) — throttle classes do DRF, validado com burst real (10 OK, 11ª+ recebe 429)
- [x] 1.7 Cache do token de autenticação (evitar reautenticação enquanto válido) — refresh token com blocklist no Redis, revogação testada de ponta a ponta
- [x] 1.8 Configurar pytest + pytest-django (primeira infraestrutura de testes automatizados do projeto)
- [x] 1.9 Testes automatizados cobrindo as tarefas 1.1–1.7 (12 testes, todos passando)

*Critérios de aceite relevantes: 1.*

---

### Sprint 2 — Decks & Cards (domínio core)

**Objetivo**: a funcionalidade central do produto — sem isso, nada mais tem dado real para trabalhar em cima.

- [x] 2.1 Endpoints versionados (`/api/v1/`) de CRUD para decks, categorias e cards (Generic Views do DRF) — `apps/decks/views.py`/`urls.py`; `Category` é entidade nova (não existia no domínio migrado)
- [x] 2.2 Lógica de repetição espaçada como base do fluxo de estudo — FSRS via pacote `fsrs` (`domain/services/scheduling_service.py`), não SM-2 manual
- [x] 2.3 Registro de sessões de estudo (acertos/erros, timestamps) para alimentar estatísticas futuras — entidade `CardReview` (um evento por revisão, não uma "sessão" agregada — mesma granularidade do `revlog` do Anki; deliberadamente distinta de `GenerationSession`). **Ajustado na Sprint 3**: `CardReview` ganhou `deck_id` denormalizado a partir de `Card.deck_id` no momento da revisão — referência estável (nunca muda), diferente de denormalizar um título/nome, então sem risco de ficar desatualizado.
- [x] 2.4 Índices obrigatórios: deck, categoria, tag de relacionamento deck/card — `IndexDefinitions` em `schemas.py`, agora fonte única também para `MongoDBConnectionManager.create_indexes()`
- [x] 2.5 Serializers magros, herdáveis, sem boilerplate desnecessário — `serializers.Serializer` manuais (não `ModelSerializer`, que exige Model Django real)
- [x] 2.6 Django management command de seed: múltiplos usuários/tenants, decks/categorias variadas, cards com históricos de acerto/erro, datas passadas/recentes/futuras — protegido contra execução em produção, idempotente ou com `--reset` — `seed_decks` (validado rodando de verdade contra Mongo/Postgres reais). **Ajustado na Sprint 3**: títulos/descrições de deck passaram de um padrão genérico (`"Categoria — Deck N"`, `description` sempre vazia) para conteúdo real e variado (`DECK_CATALOG` em `seed_decks.py`) — gap encontrado testando a Home de verdade, onde o título genérico não servia como identificador amigável.
- [x] 2.7 Testar comando de seed e a proteção contra produção explicitamente — `test_seed_command.py`; **28/28 testes passando** (Sprint 1 + 2)

**Nota de implementação**: isolamento multi-tenant em MongoDB usa `owner_id` obrigatório em toda assinatura de repositório. A correção inicial para loops Motor da Sprint 2 foi substituída na Sprint 7 por uma ponte com event loop persistente depois que requests simultâneos reproduziram um `500` de conexão.

*Critérios de aceite relevantes: 11.*

---

### Sprint 3 — Frontend Base & Home Dashboard

**Objetivo**: primeira superfície visual real do sistema, consumindo a API já funcional.

- [x] 3.1 Scaffold da SPA React + pipeline de build — Vite, `frontend/`
- [x] 3.2 Consultar `design_system/design-system.html` e extrair os tokens antes de implementar qualquer tela — `design-system.html` documenta `refs/Ashley_files/style.css` (template de portfólio, não design system de app); tokens extraídos por auditoria real (`frontend/src/tokens/AUDIT.md`), não importados diretamente
- [x] 3.3 Home: último deck estudado, meta de estudo + % alcançado, gráfico de estatísticas (client-side, consumindo API do Django) — meta de estudo é client-side (localStorage), sem endpoint de backend (não existia esse conceito); gráfico via Chart.js consumindo `GET /api/v1/reviews/` (endpoint novo, gap encontrado em implementação — Sprint 2 persistia `CardReview` sem expor leitura). **Segundo gap encontrado testando a Home**: `Deck.title` gerado pelo seed era um padrão genérico (`"Categoria — Deck N"`), sem servir como identificador amigável — corrigido no seed (ver nota na tarefa 2.6) e a Home agora também exibe `Deck.description` (campo já existente desde a Sprint 2, nunca populado) quando presente.
- [x] 3.4 Exportação do gráfico da home para PDF — `jsPDF`, direto do canvas do Chart.js
- [x] 3.5 Menu lateral: decks, categorias, geração de relatórios, chat com agente de IA (placeholder até Sprint 13) — `react-router`, chat IA sem nenhuma chamada de API; botão de recolher/expandir e "Sair" (logout) adicionados
- [x] 3.6 Auditoria de consistência visual contra o design system — `frontend/src/tokens/VISUAL_AUDIT.md`, 2 desvios encontrados e corrigidos
- [x] 3.7 Tela de login (Google OAuth + e-mail/senha) — gap encontrado testando a Sprint 3: não havia nenhum plano, em nenhuma sprint futura, para sair do fluxo manual de token colado no `localStorage`. `/login` (`LoginPage.jsx`) tem dois fluxos: Google OAuth2 "token client" do Google Identity Services (`access_token`, não o ID token do botão "Sign In" mais novo — incompatível com o `GoogleOAuth2Adapter` do backend), que depende de `GOOGLE_OAUTH_CLIENT_ID`/`SECRET` reais (Google Cloud Console) para validação ponta a ponta e por enquanto fica "implementado, validação real pendente"; e login por e-mail/senha (`dj_rest_auth.views.LoginView`, novo em `apps/accounts/urls.py`), **já validado ponta a ponta via seed** — exigiu duas correções de config do allauth (`ACCOUNT_LOGIN_METHODS`/`ACCOUNT_SIGNUP_FIELDS`, ver CHANGELOG) e um fix no comando de seed (senha `anki12345` agora é setada incondicionalmente em todo usuário seedado, antes ficava "usável" mas em branco em reruns). Cadastro de conta nova e vínculo de conta pelo mesmo e-mail continuam fora de escopo — ver 7.1
- [x] 3.8 Fluxo de refresh de token no frontend + tratamento explícito de 401 (sessão expirada) — gap encontrado testando a Sprint 3: a SPA nunca guardava o refresh token nem tinha uma resposta clara a um access token expirado. `apiFetch` agora detecta 401, tenta `/auth/token/refresh/` automaticamente (com deduplicação de chamadas concorrentes) e repete a chamada original; se o refresh também falhar, dispara `auth:session-expired` (`AuthContext` redireciona pra `/login`)

*Critérios de aceite relevantes: 12.*

**Nota de implementação**: `GET /api/v1/reviews/` foi adicionado durante a Sprint 3 (não estava no escopo original, que previa "nenhum impacto no backend") — a Sprint 2 persistia `CardReview` mas nunca expunha leitura via API; a Home precisava desse histórico. Impacto mínimo: um método de repositório (`find_by_owner`) + uma Generic View, reaproveitando o padrão já estabelecido.

---

### Sprint 4 — Robustecimento do Frontend

**Objetivo**: fecha pontas reais da Sprint 3, encontradas via `backend-mentor` (grep no código, não suposição): zero responsividade (`grep "@media"` não encontra nada, apesar de ser `<regra_obrigatoria>` em `PROMPT_REFINADO.md`), sem error boundary (uma exceção JS derruba a tela pra branco sem recuperação), inconsistência de estilo (`LoginPage.jsx`/`HomePage.jsx` usam inline `style`, os outros 6 componentes usam CSS dedicado com tokens), bundle sem code-splitting, sem favicon (`index.html` não tem `<link rel="icon">`) e sem testes automatizados de frontend. Inserida antes da Sprint 5 (Fundações Transversais) de propósito — as próximas sprints adicionam bastante UI nova (formulários, dropdown), e construir isso sobre um frontend inconsistente e sem proteção mínima só reproduziria o problema em vez de corrigi-lo.

- [x] 4.1 Code-splitting: `import()` dinâmico de `jsPDF`+`html2canvas`, carregados só ao clicar "Exportar PDF" — build validado com chunks separados (`jspdf` 391 kB, `html2canvas` 202 kB e principal 338 kB, tamanhos não comprimidos)
- [x] 4.2 `LoginPage.jsx`/`HomePage.jsx` migrados de inline `style` pra CSS dedicado com tokens, no mesmo padrão de `Sidebar`/`Card`/`Button`/`Input`/`AppShell`
- [x] 4.3 Error boundary global em `App.jsx`, com tela de fallback simples em vez de branco
- [x] 4.4 Responsividade: breakpoint tablet (1024px) — sidebar colapsa automaticamente (reaproveita o toggle já existente da Sprint 3), grid da Home e formulários com `max-width`, sem quebra horizontal. Mobile de verdade (nav diferente) fica fora de escopo por decisão explícita — projeto pessoal, sem uso mobile previsto no curto prazo
- [x] 4.5 Favicon PNG derivado do mascote exibido no `README.md`, otimizado para 192×192 e referenciado em `index.html`
- [x] 4.6 Validação em Chrome headless a 1024×768 — Login e Home inspecionadas; Home com sidebar colapsada e `scrollWidth === viewportWidth === 1024`, sem quebra horizontal
- [x] 4.7 Fundação mínima de testes frontend — Vitest + React Testing Library + jsdom, scripts `test`/`test:watch` e setup compartilhado; 6 testes cobrem fallback do error boundary, auto-colapso/reação ao viewport, precedência da preferência manual persistida e carregamento sob demanda da exportação PDF

*Critérios de aceite relevantes: 12 (consistência visual) — responsividade é `<regra_obrigatoria>` nos Requisitos Não-Funcionais (seção 4 do PRD), mas não tem item próprio na lista de 12 critérios de aceite.*

---

### Sprint 5 — Fundações Transversais: Auditoria & Permissões

**Objetivo**: auditoria via `backend-mentor` encontrou que regras mandatórias declaradas em `PROMPT_REFINADO.md` desde a Sprint 0/1 (`permissoes-django`, `auditoria`) nunca foram de fato aplicadas — `DEFAULT_PERMISSION_CLASSES` é só `IsAuthenticated` em toda view, e `Deck`/`Card`/`Category`/`CardReview` não têm `created_by`/`updated_by` (o `AuditMixin` da Sprint 1 só existe no app `accounts`, nunca usado pelas entidades de produto). Fechar isso agora, enquanto a superfície (poucos endpoints) torna o retrofit barato — a Sprint 13 (Agente de IA) já exige `created_by`/`updated_by = "ai_agent_machine"`, campo que hoje nem existe. Escopo ampliado via `backend-mentor` pra também endurecer a autenticação **service-to-service** (Django→microsserviço), movida pra cá da sprint de Exportação Anki (hoje Sprint 11, era Sprint 9 no momento dessa decisão): hoje `document-generator` está com o endpoint de export sem autenticação nenhuma e a porta publicada pro host — ver `autenticacao-service-to-service-jwt`.

- [x] 5.1 `created_by`/`updated_by` em `Deck`, `Card`, `Category`, `CardReview` — preenchidos automaticamente pelos serializers a partir da request autenticada, nunca aceitos como input do cliente (mesmo princípio do `AuditSerializerMixin` da Sprint 1, adaptado aos serializers manuais do domínio Mongo, já que essas entidades não são `models.Model`)
- [x] 5.2 Grupo `standard_user` (Django `Group` nativo) atribuído automaticamente a todo usuário no signup e no seed — `Permission` por model não se aplica aqui (`Deck`/`Card` não têm `ContentType`, por não serem `models.Model`); a checagem é por grupo, não por `Permission` granular. Implementado via `post_save` signal em `User` (`apps/accounts/signals.py`), único hook cobrindo Google, seed (`get_or_create`) e um futuro cadastro por e-mail/senha, mais uma data migration (`0002_standard_user_group.py`) que cria o grupo e faz backfill de usuários já existentes antes da migration
- [x] 5.3 `permission_classes` customizado verificando pertencimento ao grupo, substituindo o `IsAuthenticated` puro nas views de decks/cards/categories/reviews — mecanismo pensado pra aceitar um grupo `ai_agent` na Sprint 13 sem mudar de estrutura (`apps/decks/permissions.py`, `HasAuthorizedGroup`)
- [x] 5.4 JWT de serviço (HS256) auto-assinado pelo Django em toda chamada ao `document-generator` — segredo compartilhado só entre esse par (não global), verificação local no FastAPI (sem introspection/round-trip), claim `iss` identificando a aplicação chamadora, expiração curta (30-60s), chave de assinatura separada do `SIMPLE_JWT`/`DJANGO_SECRET_KEY` de usuário (`core/service_auth.py` + `core/service_clients.py` no Django, `app/auth.py` no `document-generator`)
- [x] 5.5 Rotação de chave de serviço via `kid` versionado no header do JWT — verificador aceita qualquer `kid` presente no seu mapa local de segredos, permitindo rotação sem downtime em dois redeploys (chave nova aceita → promovida a ativa → chave antiga removida). Validado manualmente ponta a ponta durante a sprint: janela de rotação com duas chaves simultâneas, depois remoção da antiga
- [x] 5.6 Testes automatizados: audit fields preenchidos corretamente em create/update, protegidos contra input do cliente, grupo atribuído automaticamente a todo novo usuário, acesso negado fora do grupo, chamada ao `document-generator` rejeitada sem JWT de serviço válido (assinatura errada, expirado, `kid` desconhecido) — 43/43 testes Django (`pytest apps/`) + 9/9 testes FastAPI (`document-generator`, fundação de testes nova pro serviço, ver `requirements.txt`/`tests/`)

*Critérios de aceite relevantes: 1 (isolamento multi-tenant).*

---

### Sprint 6 — Ciclo de Vida de Deck/Card

**Objetivo**: hoje só existe create/read completo — falta edição real de Deck/Card, exclusão com retenção (soft delete, não delete físico direto) e uma meta de estudo por deck persistida no backend (substitui o "meta de estudo" client-side provisório da Sprint 3, decisão `meta-de-estudo-client-side`). Depende da Sprint 5 (audit fields/permissões) já estar pronta. Decisões fechadas via `backend-mentor`: soft delete por timestamp (não booleano), sem relação N:N entre Card e Deck (mantém 1 card = 1 deck), meta por deck alimenta a Sprint 10. Escopo ampliado numa auditoria pré-sprint (`backend-mentor`): `Category` também vira soft delete — estava fora do desenho original apesar de ser a mesma sprint de "política de exclusão", e hoje excluir uma categoria com decks vinculados deixa `category_id` apontando pra um registro inexistente.

- [x] 6.1 `deleted_at: Optional[datetime]` em `Deck`, `Card` e `Category` — soft delete por timestamp, permite calcular a janela de 7 dias diretamente (não um booleano)
- [x] 6.2 Todo método de repositório existente (`find_by_owner`, `find_by_deck_id`, busca de cards devidos do FSRS, a agregação da Sprint 10, etc.) passa a filtrar `deleted_at: None` por padrão, via um helper único de query — não repetido manualmente em cada método (`schemas.base_filter`, aplicado a todo método de leitura das 3 entidades, incluindo os métodos legados do protótipo antigo)
- [x] 6.3 `DELETE /api/v1/decks/{deck_id}/` faz cascade: marca `deleted_at` em todos os cards do deck junto — sem caso de "desvincular", porque não existe relação N:N (card sempre pertence a exatamente um deck)
- [x] 6.4 `DELETE /api/v1/cards/{card_id}/` — soft delete individual de card
- [x] 6.5 `DELETE /api/v1/categories/{category_id}/` — soft delete de categoria; decks que a referenciam são **desvinculados** (`category_id` volta a `None`), não cascateiam junto — categoria é rótulo organizacional opcional (`category_id` sempre foi `Optional`), diferente da relação obrigatória Card→Deck, então não faz sentido destruir os decks do usuário só porque a categoria deles sumiu
- [x] 6.6 Task Celery Beat diária (meia-noite de Brasília, `crontab(hour=0, minute=0)` + `CELERY_TIMEZONE = "America/Sao_Paulo"`) que purga permanentemente (delete físico) registros com `deleted_at` há mais de 7 dias, nas três entidades — primeira task Celery real do projeto (Celery Beat instalado desde a Sprint 0, nunca usado até aqui). Precisou de um serviço `celery-beat` novo no `docker-compose.yml` (só existia `celery-worker`, que sozinho não agenda nada) — validada rodando de verdade: `.delay()` percorrendo RabbitMQ → worker → Mongo com sucesso, fuso confirmado nos logs reais do `celery-beat` (`apps/decks/tasks.py`, `purge_soft_deleted`)
- [x] 6.7 `daily_review_goal: Optional[int]` em `Deck`, editável via `PATCH` — meta de cards a revisar daquele deck, substituindo o "meta de estudo" client-side da Sprint 3
- [x] 6.8 Edição completa de `Deck` (nome, categoria, `daily_review_goal`) e `Card` (conteúdo, tags) via `PATCH` — endpoints já existem como Generic Views, completar os campos editáveis
- [x] 6.9 Remover `DeckRepository.find_by_user_id`/`count_by_user_id` — código morto (duplicam `find_all`/`count`, nenhum call-site em view/teste/seed), achado na auditoria pré-sprint; deixar sem uso e sem o filtro de soft delete seria uma armadilha esperando alguém chamar
- [x] 6.10 Tratamento de `403` na SPA — `apiFetch` hoje só trata `401`; a partir da Sprint 5 (permissão por grupo) um `403` real pode acontecer, e a UI precisa de uma mensagem distinta ("sem permissão"), não o erro genérico
- [x] 6.11 Testes automatizados: soft delete filtra corretamente em toda query existente (Deck/Card/Category), cascade Deck→Card funciona, desvínculo Category→Deck funciona, purge remove após 7 dias e preserva antes disso, `daily_review_goal` editável — 10 testes novos (`test_soft_delete_lifecycle.py`), 53/53 testes Django passando

*Critérios de aceite relevantes: 1 (isolamento continua íntegro com soft delete).*

---

### Sprint 7 — Gerenciamento de Decks & Cards (Frontend)

**Objetivo**: gap encontrado numa auditoria pré-Sprint 6 via `backend-mentor` — a Sprint 2 (e agora a Sprint 6) construíram todo o CRUD de Deck/Card/Category no backend, mas o frontend nunca ganhou uma tela pra usar isso: `/decks` continua `PlaceholderPage` desde a Sprint 3, e não existe nenhuma chamada `POST`/`PATCH`/`DELETE` em todo o frontend — hoje só é possível popular dados via `seed_decks` ou chamada direta à API. Esta sprint fecha o ciclo de gerenciamento (criar/editar/excluir) de Deck, Card e Category pela UI. **Depende da Sprint 6** (soft delete, `PATCH`, `daily_review_goal`). Fora de escopo, registrado como gap separado: a tela de estudo em si (revisar um card e avaliar again/hard/good/easy) — gap ainda maior, acionar o `backend-mentor` de novo quando for a vez de endereçar isso.

- [x] 7.1 Tela `/decks` real substituindo o `PlaceholderPage` — lista os decks do usuário (`GET /api/v1/decks/`), com estado vazio quando não há nenhum
- [x] 7.2 Formulário de criação de deck (título, descrição, categoria, `daily_review_goal`) — `POST /api/v1/decks/`
- [x] 7.3 Formulário de edição de deck (mesmos campos) — `PATCH /api/v1/decks/{deck_id}/`
- [x] 7.4 Exclusão de deck com confirmação explícita, avisando a janela de retenção de 7 dias (soft delete da Sprint 6) — `DELETE /api/v1/decks/{deck_id}/`
- [x] 7.5 Tela de detalhe do deck exibe somente a quantidade via `GET /api/v1/cards/count/?deck_id=` e o botão "Ver todos os cards", sem baixar a lista
- [x] 7.6 Página dedicada `/decks/{deckId}/cards` lista e gerencia os cards; formulário usa internamente `front`/`back`/`front_description`/`back_description`/tags e mantém rótulos em português — `POST /api/v1/cards/`
- [x] 7.7 Formulário de edição de card — `PATCH /api/v1/cards/{card_id}/`
- [x] 7.8 Exclusão de card com confirmação, mesmo aviso de retenção — `DELETE /api/v1/cards/{card_id}/`
- [x] 7.9 Gerenciamento mínimo de categoria (listar + criar) — necessário pra alimentar o seletor de categoria do formulário de deck, que hoje não tem nenhuma fonte de dado real
- [x] 7.10 Testes automatizados (Vitest + React Testing Library) cobrindo os formulários de criação/edição/exclusão de deck e card
- [x] 7.11 Contrato de Card renomeado em Django, Mongo, frontend e document-generator; comando idempotente migra os documentos existentes
- [x] 7.12 Rate limit ampliado para 10 req/s e ponte de event loop persistente elimina o `500` concorrente do Motor

*Critérios de aceite relevantes: 1 (isolamento — já garantido pela API, a tela só precisa não vazar dado de outro tenant), 12 (consistência visual, reaproveitando os tokens já auditados na Sprint 3/4).*

---

### Sprint 8 — Pipeline de Testes & CI/CD

**Objetivo**: nenhuma sprint até aqui (0-7) foi mesclada na `main` com gate automatizado — os testes existentes (`pytest` desde a Sprint 1, Vitest desde a Sprint 4) só rodam se alguém lembrar de rodar localmente antes do merge. Antecipada pra cá — lugar originalmente da antiga "Sprint 10 — Testes & CI/CD" — por decisão explícita do usuário: quanto antes o pipeline existir, menos sprints ficam sem essa proteção (empurra a antiga Sprint 8, Tela de Estudo, pra 9, e a antiga Sprint 9, Estatísticas por Deck, pra 10; ver reordenação completa em `PRD.md` §9). Também fecha uma regra mandatória de `PROMPT_REFINADO.md` (`ferramentas-lint`) declarada desde o início do projeto mas nunca implementada: o backend não tem `black` nem `pre-commit` configurados. As duas etapas (PR e merge na `main`) rodam a mesma suíte — lint, testes de backend e testes de frontend, cada um como job independente.

- [x] 8.1 `black` como dependência de dev do Django (`django/pyproject.toml`) + `[tool.black]` configurado
- [x] 8.2 Reformatação única do código existente via `black .`, commitada antes de ativar o gate no CI
- [x] 8.3 `.pre-commit-config.yaml` na raiz do repo, com o hook oficial do `black`
- [x] 8.4 `.github/workflows/ci.yml` — gatilhos `pull_request` (visando `main`) e `push` (`branches: [main]`), mesma suíte rodando nos dois
- [x] 8.5 Job `lint`: `black --check .` no backend + `npm run lint` no frontend
- [x] 8.6 Job `backend-test`: `pytest apps/`, com Postgres/MongoDB/Redis como service containers do job
- [x] 8.7 Job `frontend-test`: `npm test` (Vitest) — os 3 jobs rodam em paralelo, cada um como status check independente no PR
- [x] 8.8 Badge de status do CI no `README.md`

*Critérios de aceite relevantes: 8 (lint/PEP-8 já cobre backend; aqui vira gate automatizado de CI, não só `pre-commit` local).*

---

### Sprint 9 — Tela de Estudo

**Objetivo**: o gap mais fundamental do produto — nenhuma sprint do roadmap jamais construiu a tela que mostra um card e permite avaliá-lo (`again`/`hard`/`good`/`easy`). Registrado em `PRD.md` §7.1 desde a auditoria pré-Sprint 6, formalizado agora via `backend-mentor`. O backend já tem quase tudo: `POST /api/v1/cards/{card_id}/review/` (FSRS, Sprint 2) e `GET /api/v1/cards/?due=true` (Sprint 2) — só falta a UI, mais um ajuste pontual de backend (a busca de cards devidos hoje não filtra por deck). **Depende da Sprint 7** (tela de detalhe do deck, de onde "Estudar" é acionado). Decisões fechadas via `backend-mentor`: estudo é sempre por deck específico (não global); sessão não é persistida — sempre recomeça buscando os cards ainda devidos, sem conceito de "retomar de onde parou".

- [x] 9.1 `CardRepository.find_due(owner_id, deck_id=None, due_before=None)` — ganha filtro opcional por deck
- [x] 9.2 `GET /api/v1/cards/?due=true&deck_id=X` — a view hoje trata `due` e `deck_id` como mutuamente exclusivos; passa a aceitar os dois juntos
- [x] 9.3 Botão "Estudar" na tela de detalhe do deck (Sprint 7), navegando pra `/decks/{deckId}/estudar`
- [x] 9.4 Tela de estudo busca os cards devidos do deck uma vez ao entrar (sem sessão persistida) — mostra `front` e revela `back` + `front_description` + `back_description` sob interação do usuário, com rótulos em português
- [x] 9.5 4 botões de avaliação (`again`/`hard`/`good`/`easy`) — `POST /api/v1/cards/{card_id}/review/`, avança pro próximo card da lista buscada no início da sessão, sem reconsultar `due` em tempo real (cards avaliados como "again" só voltam a aparecer numa sessão futura, não na mesma)
- [x] 9.6 Progresso "X de Y" durante a sessão
- [x] 9.7 Estado vazio ("nenhum card devido agora") e tela de fim de sessão (resumo + voltar pro deck)
- [x] 9.8 Testes automatizados: backend (filtro `due`+`deck_id`) e frontend (fluxo de revisão, avanço entre cards, estado vazio, fim de sessão)
- [x] 9.9 Caminhos de descoberta até a tela de estudo (gap encontrado depois da entrega inicial, levantado via `backend-mentor`): botão "Continuar estudando" no card "Último deck estudado" da Home (só com deck válido), estilizado como ação primária laranja com sombra preta; CTA secundário "Ver meus decks" sempre visível na Home levando pra `/decks`, com fundo preto, sombra laranja e texto condicional. Menu lateral **não muda** — evita dois itens de navegação com o mesmo destino.
  Botão "Estudar" em cada item de `/decks`, ao lado de "Abrir deck", completa o caminho.

*Critérios de aceite relevantes: 1 (isolamento — já garantido pela API), 12 (consistência visual).*

---

### Sprint 10 — Estatísticas por Deck

**Objetivo**: gap encontrado testando a Home da Sprint 3 — o gráfico de estatísticas mistura todos os decks do usuário, sem forma de filtrar por um deck específico, e "cards revisados hoje" é calculado inteiro no cliente a partir de `GET /api/v1/reviews/`, o que não escala. Decisões já fechadas em `PROMPT_REFINADO.md` (`estatisticas-por-deck-endpoint`, `dropdown-deck-home`, `cards-revisados-hoje-sem-campo-novo`). **Depende da Sprint 6**: a agregação precisa excluir registros com `deleted_at` (soft delete) e a resposta passa a incluir progresso contra `daily_review_goal`, ambos campos que só existem a partir dali.

**Reconciliação (via `backend-mentor`, pós-Sprint 9)**: auditoria do código encontrou 10.1/10.3/10.5/10.6 já implementados em sessões anteriores, sem o checklist nunca ter sido fechado. O dropdown (10.2) e a troca de título dependente dele (10.4) foram revisados e **descartados**: a Sprint 9 introduziu o componente `RatingDistributionChart` compartilhado entre a Home e `DeckDetailPage`, que já cobre "ver estatísticas de qualquer deck" por um caminho diferente (Home → `/decks` → abrir deck) — o mesmo padrão de navegação duplicada já rejeitado para o item "Estudar" do menu lateral (ver 9.9). Decisão `dropdown-deck-home` em `PROMPT_REFINADO.md` marcada como revisada.

- [x] 10.1 `GET /api/v1/decks/{deck_id}/statistics/` — distribuição de revisões por rating (again/hard/good/easy), quantidade revisada hoje e progresso contra `daily_review_goal`, tudo escopado a `deck_id` e `owner_id`, excluindo cards/decks com `deleted_at` preenchido; calculado via agregação Mongo (`$match`/`$group`), não trazendo os documentos crus pra API e somando em Python.
  **Resolvido**: `DeckStatisticsView` (`apps/decks/views.py`) + `CardReviewRepository.get_deck_statistics` (agregação `$facet`).
- [x] ~~10.2 Dropdown na Home, acima do gráfico de Estatísticas, listando os decks do usuário (`GET /api/v1/decks/`) e disparando o novo endpoint ao selecionar~~
  **Descartado** — ver nota de reconciliação acima.
- [x] 10.3 Sem seleção manual no dropdown, o deck exibido (card + gráfico) é o mais recentemente estudado — mesmo comportamento hoje existente em "Último deck estudado", reaproveitado como default.
  **Resolvido**: comportamento já existente desde a Sprint 3, reaproveitado sem mudança.
- [x] ~~10.4 Título do card muda de "Último deck estudado" para "Deck estudado" quando o usuário seleciona manualmente um deck no dropdown~~
  **Descartado** — dependia diretamente de 10.2.
- [x] 10.5 Separação visual entre o grid superior (último deck estudado/meta de estudo) e o card de Estatísticas — padding entre as bordas, bordas mais grossas.
  **Resolvido** como efeito colateral do design system global da Sprint 9: `Card.css` globalizado (borda 2px + sombra deslocada) e `HomePage.css` já espaçam o grid superior do card de Estatísticas.
- [x] 10.6 Testes automatizados (pytest) cobrindo a agregação/endpoint de estatísticas por deck, incluindo isolamento multi-tenant e exclusão de registros soft-deletados.
  **Resolvido**: `apps/decks/tests/test_deck_statistics_api.py` (distribuição, zerado, isolamento multi-tenant, exclusão soft-deleted, cobertura de índice).

*Critérios de aceite relevantes: 1 (isolamento multi-tenant), 12 (consistência visual).*

---

### Sprint 11 — Exportação Anki & Microsserviço de Documentos

**Objetivo**: fechar o ciclo do microsserviço de documentos já reclassificado na Sprint 0, ligando-o de ponta a ponta. Autenticação service-to-service já resolvida na Sprint 5 (`autenticacao-service-to-service-jwt`) — esta sprint só consome o JWT de serviço já implementado, não define o mecanismo. **Plano de execução detalhado** em `openspec/changes/sprint-11-exportacao-anki-documentos/` (design D1–D10, 4 specs, `tasks.md` com 8 grupos). **Escopo revisado antes de qualquer código** (revisão do trabalho contra o código real, decisões do usuário — ver `exportacao-anki-s3-cache` em `PROMPT_REFINADO.md`): S3 mantido pras exportações (revisa a regra "AWS só pro frontend"), cache por hash de conteúdo no Redis, IDs estáveis no `.apkg`, limite de 100 cards e endurecimento do `document-generator`. **Fora de escopo**: a UI de exportação (Sprint 12, ver abaixo e §7.1). Decidido: PDF via `reportlab`; timeout da exportação separado (e maior) que o das demais chamadas (política por chamada) — **300 s de leitura, 2 tentativas (retentando timeout, conexão e 5xx) e estado do circuit breaker compartilhado no Redis**; S3 em dev/CI com `moto` nos testes (pytest e CI) **e** o próprio `moto` em modo servidor no `docker-compose.yml` (perfil `s3-local`, só de dev) pro desenvolvimento local — o MinIO, escolha original, ficou indisponível (ver `exportacao-anki-s3-cache`). Medido: 100 cards com gTTS real levam 81 s (texto médio) a 114 s (100 caracteres). **Uma decisão aberta**: a política de retenção do cache de áudio (item 11.10, adiado dentro da sprint; sem default, perguntar ao usuário antes de iniciar). Confirmados pelo usuário (valores da resiliência — `fail_max=3`, `reset_timeout=120 s`, backoff exponencial com jitter 5–30 s, breaker compartilhado no Redis — e payload do PDF — `heading`/`paragraph`/`bullet_list`/`table`/`bar_chart` — confirmados pelo usuário).

- [x] 11.1 Endpoint Django que dispara (via Celery) a geração de `.apkg` no microsserviço de documentos, autenticando a chamada com o JWT de serviço da Sprint 5 — `POST /api/v1/decks/{id}/export/` (`200` cache hit / `202` miss ou em andamento) + `GET /api/v1/decks/export/{export_id}/status/`, com upload em S3 privado e presigned URL de 15 min
- [x] 11.2 Circuit breaker + retry exponencial na chamada Django → microsserviço de documentos (erros 4xx não retentados nem contados)
- [x] 11.3 Contrato de payload/resposta documentado entre Django e o microsserviço, incluindo o header de autenticação (`deck_id`/`id` de card agora obrigatórios)
- [x] 11.4 Geração de PDF genérica no mesmo microsserviço (reaproveitada na Sprint 15)
- [x] 11.5 Validar `.apkg` gerado abrindo no Anki real — inclui reexportar após editar e reimportar sem duplicar o deck. Confirmado pelo usuário no Anki desktop real em 2026-09-29 (deck atualiza, não duplica)
- [x] 11.6 Cache de exportação por hash do conteúdo (sha256 do payload exportável, sem estado FSRS), com deduplicação de exportações em andamento e isolamento por tenant
- [x] 11.7 `document-generator`: IDs estáveis (deck/modelo/notas), teto de 100 cards, diretório de trabalho único por requisição (corrige colisão de arquivo entre tenants) e geração fora do event loop
- [x] 11.8 Infraestrutura S3 (bucket privado, IAM dedicado, lifecycle de 7 dias; `moto` nos testes e o próprio `moto` em modo servidor no compose, só em dev — MinIO ficou indisponível) e revisão da regra `s3-frontend-confirmado` nos docs (`PROMPT_REFINADO.md`, `PRD.md`, `README.md` — revisão de docs já feita)
- [x] 11.9 Testes automatizados (hash, endpoint, cache, status, resiliência, task, `document-generator`, PDF) e validação manual
- [ ] 11.10 **Cache de áudio por texto no `document-generator` (planejado, política de retenção já decidida — TTL de 30 dias + teto de 1 GB/LRU —, implementação adiada dentro da sprint por decisão explícita do usuário)**: o gTTS devolve bytes diferentes a cada chamada, então cada reimportação no Anki deixa mídia órfã (as notas atualizam certo) e toda exportação de deck editado regenera o áudio de todos os cards (81–114 s por 100). Cache persistente por hash do texto+idioma, escrita atômica — ver D11 e grupo 9 em `openspec/changes/sprint-11-exportacao-anki-documentos/`

*Critérios de aceite relevantes: 1, 2, 7, 9.*

---

### Sprint 12 — UI de Exportação Anki, Cadastro & Conta

**Objetivo**: a Sprint 11 entrega só os endpoints de exportação (`POST /api/v1/decks/{id}/export/`, `GET /api/v1/decks/export/{export_id}/status/`); nenhum botão, loading, polling ou notificação existe — exportar só é acionável via API, o mesmo padrão de "backend sem tela" que originou as Sprints 7 e 9. Por decisão do usuário, esta é a sprint **imediatamente depois da 11** (roadmap renumerado: as antigas Sprints 12–17 viraram 13–18). **Depende da Sprint 11.** Requisitos herdados do contrato da Sprint 11: UX assíncrona do PRD §4 (loading no botão + aviso "você será notificado" + notificação in-app ao concluir), **timeout no polling** (um registro `pending` órfão vira `404` após o TTL de segurança), tratar `200` (cache hit — download imediato, sem espera) e `202` (aguardar) de forma distinta, `404` no status como estado terminal ("expirou, exporte de novo") e `400` (deck vazio ou acima de 100 cards) com mensagem clara.

**Escopo adicional, por decisão do usuário: os pontos de refinamento em aberto do §7.1 entram nesta sprint** — além da própria UI de exportação, os dois itens de conta: **vínculo de conta quando Google e e-mail/senha usam o mesmo e-mail** e **`ACCOUNT_EMAIL_VERIFICATION` `"none"` vs `"mandatory"`** (ambos encontrados na Sprint 3; o segundo já está desbloqueado tecnicamente desde o Resend, na Sprint 9, e só falta a decisão de produto/segurança). São **decisões sem default**: antes de implementar, levantar as opções via `backend-mentor` e fechar com o usuário (`/opsx:propose`), sem escolher por conveniência — vínculo automático sem verificação de e-mail é um risco real de sequestro de conta. Ambos só fazem pleno sentido com **cadastro de conta nova por e-mail/senha**, que hoje não existe na SPA (fora de escopo desde a Sprint 3, tarefa 3.7) — por decisão do usuário, **o cadastro entra nesta sprint, como uma página com storytelling**; a narrativa, o conteúdo, a estrutura e o comportamento dessa página serão definidos no **levantamento de requisitos mais aprofundado ao iniciar a sprint**, sem default de conteúdo/copy. Entram também as **credenciais reais do Google OAuth** (o login Google está implementado desde as Sprints 1/3 mas nunca foi validado ponta a ponta). As tarefas abaixo são um esboço a refinar (não há hoje nenhuma infraestrutura de notificação in-app no frontend, então a 12.3 exige decisão de desenho):

- [ ] 12.1 Botão "Exportar para Anki" na tela de detalhe do deck, com loading no botão e aviso "você será notificado"
- [ ] 12.2 Cliente API + polling do status com timeout, distinguindo `200` de `202`
- [ ] 12.3 Notificação in-app ao concluir + download via presigned URL; estados de falha e de exportação expirada (`404`)
- [ ] 12.4 Mensagens para `400` (deck vazio / mais de 100 cards)
- [ ] 12.5 Testes automatizados (Vitest + React Testing Library) e consistência visual com o design system
- [ ] 12.6 Página de cadastro de conta nova (e-mail/senha) com storytelling — requisitos (narrativa, seções, CTAs, integração ao design system) levantados no início da sprint, via `backend-mentor`/`/opsx:propose`; sem conteúdo definido de antemão
- [ ] 12.7 Credenciais reais do Google OAuth (Google Cloud Console → `GOOGLE_OAUTH_CLIENT_ID`/`SECRET`) e validação do login Google ponta a ponta — fecha a ressalva das tarefas 1.2 e 3.7
- [ ] 12.8 Vínculo de conta quando Google e e-mail/senha usam o mesmo e-mail (encontrado na Sprint 3): decidir entre vínculo automático sem verificação (simples, risco de sequestro de conta), vínculo automático só com e-mail verificado (mais seguro, depende da 12.9), ou nenhum vínculo automático (contas separadas ou colisão recusada), e implementar
- [ ] 12.9 `ACCOUNT_EMAIL_VERIFICATION` `"none"` vs `"mandatory"` (encontrado na Sprint 3; hoje `"none"`): decisão de produto/segurança — tecnicamente desbloqueada desde o `EMAIL_BACKEND` da Sprint 9 —, coerente com a 12.8, e aplicar
- [ ] 12.10 Testes automatizados dos fluxos de conta e cadastro (incluindo a colisão de e-mail entre Google e senha)

*Critérios de aceite relevantes: 12 (consistência visual), 1 (o `404` do status não pode vazar dado de outro tenant — já garantido pela API; o vínculo de conta não pode permitir acesso à conta de outro usuário).*

---

### Sprint 13 — Agente de IA (LangChain/LangGraph)

**Objetivo**: a funcionalidade de maior risco/novidade técnica — só começa depois que decks/cards (Sprint 2) está sólido.

- [ ] 13.1 Microsserviço FastAPI do agente (LangChain/LangGraph), padrão MVC
- [ ] 13.2 Restrição de domínio fechado: só cards/decks/feedback de estudo — recusar qualquer pedido fora disso (ver `<escopo_agente_ia>`)
- [ ] 13.3 Limite rígido de 100 caracteres por card gerado, com descarte automático acima disso
- [ ] 13.4 Toda ação do agente passa pelas rotas de API existentes, autenticada com o grupo `ai_agent` (ver `permissoes-django`, Sprint 5) — nunca acesso direto ao banco
- [ ] 13.5 `created_by`/`updated_by` = `"ai_agent_machine"` em todo recurso criado pelo agente
- [ ] 13.6 Defesas contra prompt injection (redefinição de papel, extração de dados de outros tenants)
- [ ] 13.7 Feedback diário na home + sugestão de novos cards/decks, sempre assíncrono via Celery
- [ ] 13.8 Testes cobrindo os exemplos adequado/inadequado/uso indevido já definidos em `<exemplos_de_uso>`

*Critérios de aceite relevantes: 2, 3, 4, 5.*

---

### Sprint 14 — Notificações WhatsApp (Evolution API)

**Objetivo**: último microsserviço da ordem definida — mais desacoplado do resto, entra por último de propósito.

- [ ] 14.1 Microsserviço FastAPI de integração com a Evolution API, padrão MVC
- [ ] 14.2 Envio de lembrete de estudo respeitando a meta de tempo definida pelo usuário
- [ ] 14.3 Disparo assíncrono via Celery (Celery Beat para agendamento periódico)
- [ ] 14.4 Circuit breaker + retry + DLQ na comunicação com a Evolution API

*Critérios de aceite relevantes: 2, 9.*

---

### Sprint 15 — Relatório Semanal por E-mail

**Objetivo**: fecha o loop de feedback do produto, reaproveitando o gerador de documentos (Sprint 11) e as estatísticas (Sprint 2/Sprint 10).

- [ ] 15.1 Task Celery Beat semanal que coleta estatísticas de estudo do período
- [ ] 15.2 Geração do PDF do relatório via microsserviço de documentos
- [ ] 15.3 Resumo textual de evolução (pode reaproveitar o agente de IA da Sprint 13, dentro do escopo permitido)
- [ ] 15.4 Envio automático por e-mail, sem intervenção manual

*Critérios de aceite relevantes: 2, 6.*

---

### Sprint 16 — Deploy Real (VPS + S3 + Domínio)

**Objetivo**: tirar o sistema do "só roda local" e colocá-lo no ar de verdade.

- [ ] 16.1 `docker-compose.yml` de produção + processo de deploy (SSH + compose) na VPS Hostinger
- [ ] 16.2 Bucket S3 de hospedagem estática do frontend + pipeline de build/upload (GitHub Actions — reaproveita o job de frontend da Sprint 8)
- [ ] 16.3 Compra do domínio via Cloudflare (sem pressa — só quando o usuário decidir) + configuração de DNS
- [ ] 16.4 Fluxo de deploy baseado em tags via GitHub Actions
- [ ] 16.5 Confirmar preço de renovação da Hostinger antes de qualquer contratação anual

*Critérios de aceite relevantes: 10.*

---

### Sprint 17 — Observabilidade

**Objetivo**: visibilidade operacional do sistema real em produção.

- [ ] 17.1 Logs estruturados JSON com `request_id` propagado, no Django e nos microsserviços
- [ ] 17.2 `django-prometheus` no Django + instrumentação equivalente em cada FastAPI
- [ ] 17.3 `node_exporter` na VPS
- [ ] 17.4 Exporter de RabbitMQ/Celery, com foco em profundidade de fila e de DLQ
- [ ] 17.5 **Mentoria via `backend-mentor`**: decidir quais dashboards Grafana montar primeiro e a política de alertas (decisão ainda pendente — `dashboards-alertas-grafana`)
- [ ] 17.6 Montar os dashboards e alertas decididos na 17.5

*Critérios de aceite relevantes: nenhum específico, mas suporta a operação de todos os demais.*

---

### Sprint 18 — Hardening & Revisão Final

**Objetivo**: fechar as pontas soltas que só fazem sentido revisar com o sistema inteiro construído.

- [ ] 18.1 Mapear quais operações precisam de garantia de idempotência (consumers de fila, tasks Celery, WhatsApp, geração de PDF) — resolve `<ponto_critico id="idempotencia-revisao">`
- [ ] 18.2 Implementar as proteções de idempotência mapeadas em 18.1
- [ ] 18.3 Auditoria final de isolamento multi-tenant em toda query/serializer/endpoint — inclui resolver os pontos ainda abertos em "Pontos de Refinamento Futuro" (seção 7.1)
- [ ] 18.4 Testar circuit breaker + retry exponencial simulando indisponibilidade de cada microsserviço
- [ ] 18.5 Checklist final contra os 12 itens de `<criterios_de_aceite>`
- [ ] 18.6 Revisão de segurança: permissões de arquivos/mídia, segredos fora do código-fonte

---

## 7.1 Pontos de Refinamento Futuro

Gaps reais encontrados durante a implementação, deliberadamente adiados — não bloqueiam a sprint em que foram descobertos, mas precisam ser resolvidos antes do sistema ser considerado "pronto" (ver Sprint 18, tarefa 18.3). Cada item cita a sprint/contexto onde foi encontrado.

**Regra de processo**: sempre que uma nova sprint estiver prestes a começar, o modelo DEVE relembrar o usuário dos itens ainda em aberto nesta seção antes de iniciar o trabalho — não silenciosamente ignorar nem assumir que já foram resolvidos.

**Nota**: itens em aberto que já têm sprint definida saem desta lista e passam a viver no bloco da sprint — os de cadastro/vínculo de conta/verificação de e-mail (encontrados na Sprint 3) e a UI de exportação foram para a **Sprint 12**. Login por e-mail/senha em si já está resolvido (ver tarefa 3.7).

- [x] ~~Cascade delete de `CardReview`~~ **Resolvido na Sprint 6** (encontrado na Sprint 3): decidido via `backend-mentor` — soft delete cascateia de `Deck` pra `Card` (`deleted_at` em ambos), `CardReview` nunca é apagada (mantida como histórico "congelado"), só passa a ser excluída das estatísticas (Sprint 10) quando o `card_id`/`deck_id` associado está soft ou permanentemente deletado.
- [x] ~~`EMAIL_BACKEND`/SMTP não configurado em lugar nenhum~~ **Resolvido na Sprint 9** (encontrado na Sprint 3): Resend como provedor (SMTP relay em produção, backend de console em dev) — decisão via `backend-mentor`, ver `PROMPT_REFINADO.md`. Ainda em sandbox (sem domínio próprio verificado) — `DEFAULT_FROM_EMAIL=onboarding@resend.dev` até o domínio existir.
- [x] ~~Fluxo de "esqueci minha senha"~~ **Resolvido na Sprint 9** (encontrado na Sprint 3): endpoints do `dj-rest-auth` (`password/reset/`, `password/reset/confirm/`) com `url_generator` customizado apontando pro frontend (`apps/accounts/serializers.py`). O e-mail usa templates próprios em texto + HTML, com a identidade visual “Dark premium” do Anki Generator e sem recursos externos; token, link da SPA e telas React permanecem inalterados. Páginas novas no frontend: `/esqueci-minha-senha` e `/redefinir-senha`.
- [ ] **Paginação em `/decks`** (encontrado na Sprint 9): `DeckListPage` busca todos os decks sem controles de página; acima de `PAGE_SIZE` (20) os excedentes ficam invisíveis. Como `/decks` virou o hub principal (caminhos de descoberta até a tela de estudo), o risco cresce com o uso; baixo risco na escala de portfólio, sem sprint definida.
- [ ] **Specs do OpenSpec nunca arquivados** (encontrado na revisão pré-Sprint 11): `openspec/specs/` e `openspec/changes/archive/` estão vazios — nenhuma das changes das Sprints 1–10 foi arquivada, então não existem capabilities canônicas pra alterar por delta (as changes seguintes só conseguem usar `ADDED`). Dívida de processo, sem sprint definida.
- [ ] **Exportação de decks com mais de 100 cards** (limitação deliberada da Sprint 11): decks acima de 100 cards ativos são recusados (`400`), porque o áudio via gTTS é uma chamada de rede sequencial por card. Só vira trabalho se houver demanda real — caminhos possíveis: exportação em lotes ou cache de áudio por texto.
- [ ] **Regra `Word` rejeita apóstrofo, pontuação e dígitos no `front`** (encontrado na validação ponta a ponta da Sprint 11): `apps/decks/domain/value_objects/word.py` só aceita letras, espaços e hífens (herança do protótipo de palavras isoladas). Frases naturais como `I'm looking forward to the weekend`, `Let's call it a day` ou `Could you give me a hand?` são recusadas, o que conflita com o uso real dos cards e com o agente de IA (Sprint 13), que gera frases de até 100 caracteres. Sem sprint definida.
- [ ] **`DomainValidationError` vira erro 500 em vez de 400** (mesmo achado): a criação de card com `front`/`back` inválido levanta a exceção de domínio sem tratamento na view/serializer, e o cliente recebe 500. Sem sprint definida.
- [x] ~~Tela de estudo (revisar card e avaliar)~~ **Resolvido na Sprint 9** (encontrado numa auditoria pré-Sprint 6 via `backend-mentor`): levantamento de requisitos feito via `backend-mentor` — estudo por deck específico (não global), sessão sem persistência (sempre recomeça buscando os cards ainda devidos). Backend ganha filtro `due`+`deck_id` combinado em `GET /api/v1/cards/`; o resto é UI nova consumindo `POST /api/v1/cards/{id}/review/`, que já existia desde a Sprint 2.

---

## 8. Trilhas de Aprendizado Paralelas (fora do roadmap principal)

Não bloqueiam nenhuma sprint acima — conduzidas via `backend-mentor` quando o usuário decidir retomar cada assunto:

- [ ] **Terraform + AWS**: projeto de estudo isolado, começando pelo state backend (S3 + DynamoDB) e um compute mínimo free-tier.
- [ ] **Kubernetes**: primeiro contato do usuário com a ferramenta — começar por `kind`/`minikube` local antes de qualquer cluster com IP público. (Ver memória: usuário pediu para retomar esse assunto mais tarde.)

---

## 9. Ordem de Execução

```
Sprint 0 (fundação) → Sprint 1 (auth/multi-tenant) → Sprint 2 (decks/cards)
   → Sprint 3 (frontend/home) → Sprint 4 (robustecimento do frontend)
   → Sprint 5 (fundações transversais: auditoria & permissões)
   → Sprint 6 (ciclo de vida de deck/card)
   → Sprint 7 (gerenciamento de decks & cards, frontend)
   → Sprint 8 (pipeline de testes & CI/CD) → Sprint 9 (tela de estudo)
   → Sprint 10 (estatísticas por deck) → Sprint 11 (exportação Anki/documentos)
   → Sprint 12 (UI de exportação Anki, cadastro & conta) → Sprint 13 (IA) → Sprint 14 (WhatsApp) → Sprint 15 (relatório semanal)
   → Sprint 16 (deploy real) → Sprint 17 (observabilidade) → Sprint 18 (hardening)
```

Esta ordem segue `<instrucoes_de_execucao>` item 3 de `PROMPT_REFINADO.md` e a ordem de microsserviços já decidida (`ordem-microservicos`). Cada sprint DEVE ser entregue e validada antes de avançar para a próxima — nunca pular etapas de segurança em nome de velocidade. As Sprints 4-10 foram acrescentadas ao roadmap original conforme gaps reais foram encontrados, a maioria via `backend-mentor` (exceto a 8, decidida diretamente com o usuário): 4 fecha pontas reais da Sprint 3 (responsividade zero, sem error boundary, inconsistência de estilo, bundle sem code-splitting, sem favicon) antes que mais UI se acumule sobre esse frontend; 5 e 6 vieram de uma auditoria que achou regras mandatórias (`permissoes-django`, `auditoria`) declaradas desde a Sprint 0/1 mas nunca implementadas, e um ciclo de vida de Deck/Card incompleto (sem edição real, sem exclusão com retenção); 7 veio de uma auditoria pré-Sprint 6 que achou que nenhuma sprint jamais construiu uma tela real pra usar o CRUD de Deck/Card do backend (`/decks` é `PlaceholderPage` desde a Sprint 3) — sem essa sprint, a Sprint 6 entregaria capacidade de backend que ninguém consegue acionar pela UI; 8 (pipeline de testes & CI/CD) foi antecipada pro lugar da antiga Sprint 10 por decisão explícita do usuário — nenhuma sprint até a 7 foi mesclada na `main` com gate automatizado, e fecha também a regra mandatória de lint do backend (`black`/`pre-commit`) nunca implementada; 9 fecha o gap mais fundamental do produto — nenhuma sprint jamais construiu a tela que revisa um card e avalia (`again`/`hard`/`good`/`easy`), o motivo do produto existir; 10 é um gap encontrado testando a Home da Sprint 3.
