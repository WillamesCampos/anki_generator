# Changelog

Todas as alterações relevantes do projeto são registradas aqui, conforme `<regra_obrigatoria id="changelog">` em [PROMPT_REFINADO.md](./PROMPT_REFINADO.md).

## [Sprint 11] Exportação Anki & Microsserviço de Documentos — 2026-09-26

Liga o `document-generator` ao Django de ponta a ponta. A change foi revisada contra o código antes de qualquer implementação (cache por conteúdo, IDs estáveis no `.apkg`, limite de 100 cards, endurecimento do gerador) e a Sprint 12 (UI de exportação, cadastro e conta) foi inserida logo depois — o roadmap foi renumerado (antigas Sprints 12–17 viraram 13–18). **Primeira sprint em TDD.** Ver `openspec/changes/sprint-11-exportacao-anki-documentos/`.

### Adicionado
- `POST /api/v1/decks/{deck_id}/export/`: valida posse e tamanho (1 a 100 cards ativos), calcula o hash de conteúdo e enfileira uma task Celery — nunca chama o `document-generator` na request. `202` em geração enfileirada ou em andamento, `200` em cache hit, `400` (deck vazio/acima do teto), `404` sem vazar existência, `503` se o broker estiver fora.
- `GET /api/v1/decks/export/{export_id}/status/`: status lido de um registro Redis criado no disparo (posse checável já em `pending`; `404` idêntico para id desconhecido, expirado ou de outro tenant) e URL pré-assinada de 15 min assinada localmente a cada consulta.
- **Cache de exportação por hash de conteúdo** (sha256 do payload exportável, sem estado FSRS): reexportar um deck inalterado não gera nada; estudar um card não invalida; editar invalida. Deduplica exportações em andamento e nunca compartilha entre tenants.
- Task Celery com snapshot do payload (não relê o Mongo), upload no S3 (`exports/{owner}/{deck}/{hash}.apkg`), timeout próprio de leitura de 300 s e falha registrada sem propagar.
- `core/resilience.py`: retry exponencial (`tenacity`, 2 tentativas, 5–30 s com jitter) por dentro e circuit breaker (`pybreaker`, `fail_max=3`, `reset_timeout=120 s`) por fora, com estado compartilhado no Redis e um breaker por serviço. Só timeout/conexão/5xx são retentados; 4xx volta na hora e não conta pro breaker; a operação inteira conta como **uma** falha. `call_document_generator` manteve a assinatura e assina um JWT de serviço novo a cada tentativa.
- `document-generator`: `POST /documents/pdf` com contrato fechado de seções tipadas (`heading`, `paragraph`, `bullet_list`, `table`, `bar_chart` vetorial) via `reportlab`, atrás de `require_service_jwt`; sem consumidor Django (Sprint 15).
- `manage.py check_export_storage`: valida bucket, região, credenciais e as três permissões IAM (grava, baixa por URL pré-assinada, apaga) com mensagens acionáveis.
- `docker-compose.yml`: perfil `s3-local` (`moto` em modo servidor, não-root) para desenvolvimento e validação offline. Variáveis novas em `django/config.example.env`.
- Job `document-generator-test` no CI; CI e `make test` passam a rodar `core/`.

### Alterado
- `/decks/export` do `document-generator`: `deck_id` e `id` por card obrigatórios; IDs do Anki estáveis (deck derivado do UUID do deck, modelo constante, guid da nota por card) — reexportar e reimportar atualiza o deck em vez de duplicá-lo; áudio com nome determinístico e uma única chamada ao gTTS por texto repetido.
- Regra `s3-frontend-confirmado` revisada: além do bucket do frontend, um bucket S3 privado guarda as exportações (`PROMPT_REFINADO.md`, `PRD.md`, `README.md`).

### Corrigido
- **Colisão de arquivo entre tenants** no `document-generator`: o `.apkg` era gravado em `{título}_{data}.apkg` num diretório compartilhado, então dois decks de mesmo título exportados ao mesmo tempo podiam trocar de conteúdo. Cada requisição agora usa um diretório de trabalho próprio, apagado após a resposta (também elimina o acúmulo de áudios no volume).
- Rota de exportação `async def` chamando código bloqueante (gTTS) travava o event loop e o health check; agora roda em threadpool.
- Testes do `document-generator` chamavam o gTTS real e gravavam em `/data`: 2 falhavam fora do container. Agora usam um gTTS falso e diretório temporário.
- `REDIS_URL` passa a ser uma setting (antes só existia dentro do `CACHES`).
- **Template do card Anki mostrava a descrição do VERSO já na frente** (encontrado testando de verdade no Anki desktop, 2026-09-29): `FrontDescription` e `BackDescription` ficavam as duas juntas no `afmt` (verso) desde a origem do gerador (pré-Sprint 11) — a frente do card (`qfmt`) mostrava só `Front`+áudio, então a resposta ficava só no verso, mas o contexto da pergunta (`FrontDescription`) nunca aparecia na hora de responder. Corrigido em TDD: `FrontDescription` move pro `qfmt`, `BackDescription` fica no `afmt`, cada um agora ausente do lado errado (`microservices/document-generator/app/generator.py`, `tests/test_card_model_contract.py`).

### Validado
- Suítes: Django 180 testes, `document-generator` 45, `black` limpo.
- Ponta a ponta com containers reais (Django, Celery, RabbitMQ, Redis, `document-generator`, S3 local, gTTS real): exportação → status → download pela URL pré-assinada; cache hit sem chamar o gerador; estudar não invalida, editar invalida; outro tenant recebe 404; IDs do Anki idênticos após editar.
- Indisponibilidade simulada de verdade (`document-generator` parado): 3 exportações falharam em ~5,5 s (2 tentativas + backoff), o breaker abriu, a 4ª falhou em 0,1 s sem tocar na rede, continuou aberto com o serviço já no ar e, passados 120 s, a chamada de teste passou e o breaker fechou (critério de aceite 9).
- Importador oficial do Anki (pacote `anki` 26.9.3, o mesmo backend do programa) numa coleção temporária: a v1 importou 5 notas novas; a v2 do mesmo deck importou 1 nova + 5 atualizadas, 0 duplicadas, com 1 só deck e 1 só note type próprio — reimportar atualiza em vez de duplicar. O `.apkg` do pipeline com o S3 real também importa sem erros.
- Medição: 100 cards com gTTS real levam 81 s (texto médio) a 114 s (100 caracteres) — base do timeout de 300 s.
- **Critério de aceite 7 fechado**: usuário instalou o Anki desktop real (Linux Mint 21.3) e confirmou visualmente, em 2026-09-29, que reimportar o deck editado atualiza (não duplica) e que o card exibe a descrição correta em cada lado após a correção do template.

### Planejado dentro da sprint, ainda não iniciado
- **Cache de áudio por texto no `document-generator`** (D11, grupo 9 do `tasks.md`): o gTTS devolve bytes diferentes a cada chamada para o mesmo texto, então cada reimportação no Anki deixa cópias órfãs da mídia (as notas atualizam normalmente; medido com o importador oficial do Anki) e toda exportação de deck editado regenera o áudio de todos os cards (81–114 s por 100). Aprofundado com o `backend-mentor` (por que cachear, content-addressable storage, por que não Redis/S3 pro blob) e política de retenção decidida em 2026-09-29: TTL de 30 dias sem uso + teto de 1 GB com LRU, varredura disparada no próprio cache miss (sem scheduler novo). Implementação segue pausada.

### Infraestrutura criada na AWS (conta de estudo)
- Bucket privado `anki-generator-exports-willames-4821` em `us-east-1` (a região mais barata; S3 Standard US$ 0,023/GB-mês): Block Public Access, ACLs desativadas, SSE-S3, política que nega tráfego sem TLS e lifecycle de 7 dias em `exports/`. Usuário IAM `anki-generator-exports`, sem acesso ao console, com política de menor privilégio (`s3:PutObject`/`GetObject`/`DeleteObject` só em `exports/*`). Validado com `check_export_storage` e com um export ponta a ponta passando pelo S3 real.

### Achados fora do escopo (registrados em `PRD.md` §7.1)
- A regra `Word` do domínio só aceita letras, espaços e hífens no `front` do card: frases naturais com apóstrofo, pontuação ou dígitos (`I'm`, `Let's`, `Could you...?`) são recusadas.
- Essa recusa (`DomainValidationError`) chega ao cliente como erro 500, e não como 400.

### Fora de escopo (decisão explícita)
- UI de exportação no frontend — Sprint 12.
- Decks com mais de 100 cards, `image`/`line_chart` no PDF, histórico de exportações — registrados em `PRD.md` §7.1 ou no design como gaps novos.
- MinIO no compose (decidido antes) foi trocado pelo `moto` em modo servidor: as imagens oficiais do MinIO saíram do Docker Hub e do quay.io.

## [Sprint 10] Estatísticas por Deck — 2026-09-16

Sprint planejada antes da Sprint 9 existir, cujo `tasks.md` nunca tinha sido fechado. Reconciliação via `backend-mentor` (branch `sprint_10`, main já com a Sprint 9 mergeada) encontrou a maior parte do trabalho já entregue em sessões anteriores, sem documentação nunca atualizada — e o dropdown de seleção de deck na Home, revisado e descartado por ser redundante com o que a Sprint 9 já entrega. Sem código novo nesta sprint. Ver `openspec/changes/sprint-10-estatisticas-por-deck/`.

### Já entregue, agora reconciliado na documentação
- `GET /api/v1/decks/{deck_id}/statistics/` (`DeckStatisticsView`): distribuição de revisões por rating (again/hard/good/easy), quantidade revisada hoje e progresso contra `daily_review_goal`, escopado por `owner_id`+`deck_id` via agregação MongoDB (`$facet`), excluindo registros soft-deletados (Sprint 6). 404 (não vazamento de existência) se o deck não existe ou não pertence ao usuário.
- Índice composto `(owner_id, deck_id, reviewed_at)` em `CARD_REVIEWS_INDEXES` (`schemas.py`), cobrindo a query do endpoint.
- Testes automatizados (`apps/decks/tests/test_deck_statistics_api.py`): distribuição correta, zerado sem reviews, isolamento multi-tenant, exclusão de soft-deleted, cobertura de índice.
- Default sem seleção manual (deck mais recentemente estudado) e separação visual entre o grid superior e o card de Estatísticas — ambos efeitos colaterais de trabalho já feito nas Sprints 3 e 9 (design system global de `Card.css`), não desta sprint.

### Descartado (decisão explícita)
- Dropdown de seleção de deck na Home e a troca de título dependente dele ("Último deck estudado" → "Deck estudado"). A Sprint 9 já cobre o mesmo caso de uso — ver estatísticas de qualquer deck do usuário — por outro caminho de navegação (Home → `/decks` → abrir deck → `DeckDetailPage`, usando o `RatingDistributionChart` compartilhado com a Home). Construir o dropdown duplicaria esse caminho sem ganho de capacidade, o mesmo padrão já rejeitado na Sprint 9 para o item "Estudar" do menu lateral. Trade-off reconhecido: perde-se a conveniência de trocar de deck sem sair da Home; revisitar só se houver demanda real de uso. Ver `dropdown-deck-home` em `PROMPT_REFINADO.md` e D6 em `openspec/changes/sprint-10-estatisticas-por-deck/design.md`.

## [Sprint 9] Tela de Estudo — 2026-09-10

Gap mais fundamental do produto, registrado em `PRD.md` §7.1 desde a auditoria pré-Sprint 6 e formalizado via `backend-mentor`: nenhuma sprint do roadmap jamais construiu a tela que mostra um card e permite avaliá-lo (`again`/`hard`/`good`/`easy`) — a Home só lia histórico de revisão (`GET /api/v1/reviews/`), nunca criava um novo. O backend já tinha quase tudo desde a Sprint 2 (`POST /api/v1/cards/{card_id}/review/`, FSRS); faltava a UI e um ajuste pontual de backend (a busca de cards devidos não filtrava por deck). Ampliada, a pedido do usuário, pra também fechar os itens 1 e 4 de `PRD.md` §7.1 (`EMAIL_BACKEND` nunca configurado, fluxo de "esqueci minha senha"). Ver `openspec/changes/sprint-9-tela-de-estudo/`.

### Adicionado
- `CardRepository.find_due(owner_id, deck_id=None, due_before=None)` — ganha filtro opcional por deck, retrocompatível (`deck_id=None` preserva a busca global existente).
- `GET /api/v1/cards/?due=true&deck_id=X` — `CardListCreateView.get_queryset` passa a aceitar os dois parâmetros combinados (antes eram mutuamente exclusivos).
- Botão "Estudar" na tela de detalhe do deck (Sprint 7), navegando pra `/decks/{deckId}/estudar`.
- `StudySessionPage`: busca os cards devidos do deck uma única vez ao entrar (sessão não persistida — decisão explícita via `backend-mentor`, sempre recomeça); mostra `front`, revela `back`/`front_description`/`back_description` sob interação; 4 botões de avaliação (`again`/`hard`/`good`/`easy`) que chamam `POST /api/v1/cards/{card_id}/review/` e avançam para o próximo card da lista já buscada (sem reconsultar `due` em tempo real); progresso "Card X de Y"; estado vazio; tela de fim de sessão com resumo e link de volta ao deck.
- `api/reviews.js`: `createReview(cardId, rating)`. `api/cards.js`: `fetchDueCards` ganha parâmetro opcional `deckId`.
- **Recuperação de senha**: `EMAIL_BACKEND` configurado — console em dev, relay SMTP do Resend em produção (`RESEND_API_KEY`, nunca hardcoded). Provedor escolhido via `backend-mentor` (levantamento completo em `PROMPT_REFINADO.md` — `recuperacao-de-senha-resend`): Resend sobre Brevo/SES/SendGrid/Mailgun/Postmark/self-host.
- `apps/accounts/serializers.py` (`CustomPasswordResetSerializer`): personaliza o `url_generator` do `dj-rest-auth`/`allauth` pra apontar o link do e-mail pro frontend (`FRONTEND_URL/redefinir-senha?uid=...&token=...`), em vez da URL Django server-rendered que não existe nesta arquitetura API-only.
- `templates/account/email/password_reset_key_*`: assunto e corpos texto/HTML próprios com identidade “Dark premium” do Anki Generator, CTA e URL alternativa; sem imagens, fontes ou tracking externos. O allauth continua responsável pela mensagem multipart, token e envio.
- Rotas `POST /api/v1/auth/password/reset/` e `POST /api/v1/auth/password/reset/confirm/` (`apps/accounts/urls.py`).
- Frontend: `ForgotPasswordPage` (`/esqueci-minha-senha`, solicita o e-mail, sempre mostra a mesma mensagem de sucesso) e `ResetPasswordPage` (`/redefinir-senha`, lê `uid`/`token` da URL, formulário de nova senha); link "Esqueci minha senha" na `LoginPage`.
- Testes automatizados: backend (filtro por deck em `find_due`, endpoint combinado, isolamento multi-tenant; envio de e-mail com link correto, não-vazamento de existência de conta, confirmação troca a senha, token reusado/adulterado rejeitado) e frontend (fluxo completo de estudo — revelar/avaliar/avançar, estado vazio, fim de sessão — e recuperação de senha — solicitação, link inválido, sucesso, erro).
- **Caminhos de descoberta até a tela de estudo** (gap levantado via `backend-mentor` depois da entrega inicial — a tela só era alcançável digitando a URL ou pelo detalhe de um deck específico): `HomePage.jsx` ganha um botão "Continuar estudando" dentro do card "Último deck estudado" (só quando há um deck válido) e um CTA secundário "Ver meus decks" sempre visível levando pra `/decks`; ambos recebem a direção visual “Contraste expressivo”, com hierarquia, estados de interação, responsividade e redução de movimento. O CTA secundário usa um olho aberto decorativo inline, oculto da árvore acessível, e a faixa que o acompanha agora usa fundo laranja, borda/sombra pretas e texto forte. Menu lateral (`Sidebar.jsx`) **não muda** — decisão explícita para não duplicar o destino do item "Decks" já existente.
  `DeckListPage.jsx` ganha um botão "Estudar" em cada item, ao lado de "Abrir deck", sem checar cards devidos antes de navegar (a própria tela de estudo trata o estado vazio).
- **Estatísticas da Home**: o gráfico do último deck ganha dataset e opções tokenizados (barras com borda/hover, tooltip escuro e eixos de valores inteiros), respeita `prefers-reduced-motion` e expõe uma lista resumida associada ao gráfico para leitura por tecnologias assistivas. O ajuste visual permanece local ao card de estatísticas; Sidebar, componentes globais e a faixa CTA são preservados.
- **Meta de estudo da Home**: os dois cards superiores passam a usar a mesma borda e sombra pretas deslocadas das estatísticas; o card da meta permanece branco e ganha contagem destacada, selo percentual, barra de progresso acessível e mensagem de meta restante/concluída, com suporte a movimento reduzido. A sombra laranja específica da meta foi removida para manter consistência entre os dois cards.
- **Navegação lateral com Lucide**: itens, logout e controle de recolhimento passam a usar ícones consistentes; aberta, a Sidebar exibe ícone e texto, enquanto recolhida mantém nomes acessíveis completos e revela tooltips visuais no hover/foco. Rotas, persistência, dimensões e o toggle sem sombra foram preservados.
- **Sessão de estudo enriquecida**: o card branco ganha borda preta, sombra laranja e conteúdo centralizado; o progresso vira selo e Errei/Difícil/Bom/Fácil usam, respectivamente, tokens vermelho/âmbar/azul/verde em uma grade responsiva, com estados de foco, interação, desabilitado e movimento reduzido.
- **Design system de cards e estatísticas**: `Card` passa a fornecer globalmente fundo branco, borda/sombra pretas, título forte e marcador laranja; Home e detalhe do deck compartilham o mesmo gráfico tokenizado, resumo acessível, responsividade e redução de movimento. A sessão de estudo adota a sombra preta global sem perder os botões semânticos.

### Corrigido
- `django.contrib.sites` (`SITE_ID=1`) nunca tinha sido configurado desde o Sprint 0/1 — aparecia literalmente como "example.com" no e-mail de recuperação de senha. Migration de dados corrige pra "Anki Generator" (`apps/accounts/migrations/0003_site_name.py`), usando `update_or_create` em vez de `filter().update()` — a linha default do `Site` é criada por um signal `post_migrate` que roda depois de todas as migrations, então um `update()` simples seria um no-op silencioso.
- `frontend/src/api/client.js`: `UNAUTHENTICATED_PATHS` ganha as duas rotas de reset de senha — mesmo bug já documentado ali pra login/Google (um token velho no `localStorage` derrubaria a request com 401 antes de validar o payload).
- `ForgotPasswordPage`: `try/finally` sem `catch` gerava uma rejeição de Promise não tratada sempre que a solicitação falhasse (silencioso nos testes, mas poluiria o console/ferramentas de monitoramento em produção).

### Validado
- Suíte completa: 77 testes de backend, 60 de frontend, `black --check` e `eslint` limpos.
- Fluxo real testado com a API key de produção do Resend: e-mail de recuperação entregue com sucesso na caixa de entrada do usuário, link com `uid`/`token` corretos.

### Fora de escopo (decisão explícita)
- Estudo global (todos os decks numa sessão só) — estudo é sempre por deck específico, entrado a partir da tela de detalhe do deck.
- Sessão retomável (estado persistido de "onde o usuário parou") — mais simples, sem conceito novo de "sessão" no backend; revisitável se virar reclamação recorrente de uso real.
- Requeue de cards avaliados como "again" dentro da mesma sessão — consequência direta do item anterior: sem estado de sessão, o card só reaparece numa sessão futura.
- `django-anymail` — sem domínio próprio verificado, webhooks de entrega/abertura/clique não são testáveis de ponta a ponta ainda; relay SMTP nativo do Resend já resolve o caso de uso atual. Revisitar no deploy real (Sprint 16).
- Paginação em `/decks` — `DeckListPage` busca todos os decks sem controles de página; acima de `PAGE_SIZE` (20), os excedentes ficam invisíveis. Achado ao revisar os caminhos de descoberta até a tela de estudo (essa mudança torna `/decks` o hub principal); baixo risco pra escala de portfólio, não corrigido nesta sprint.
- Vínculo de conta Google+e-mail/senha e `ACCOUNT_EMAIL_VERIFICATION="mandatory"` — itens 2 e 3 de `PRD.md` §7.1, continuam em aberto.

## [Arquitetura] Migração do driver MongoDB: Motor (async) → pymongo (síncrono) — 2026-09-10

Fora do ciclo de sprints: mentoria técnica sobre a ponte assíncrona de `apps/decks` (`infrastructure/async_bridge.py` — thread dedicada com event loop persistente, exigida pelo `AsyncIOMotorClient` do Motor amarrar sua pool de conexões ao loop em que foi criado) levantou, com o código em mãos, que nenhuma view ou repositório do caminho de requisição real usava concorrência assíncrona (`asyncio.gather` só aparecia no comando de seed, fora do request/response). Django continua em WSGI, sem plano de migrar para ASGI — os serviços que precisam de async nativo são os microsserviços FastAPI/uvicorn, não este app. Reverte a decisão `sync-views-async-repositorio` (Sprint 7). Ver `openspec/changes/migrate-motor-para-pymongo/`.

### Alterado
- `apps/decks/infrastructure/mongodb_connection.py`: `MongoDBConnectionManager` passa a usar `pymongo.MongoClient` — removido todo rastreamento/comparação de event loop; `ensure_mongodb_connection()` vira lazy-connect protegido por `threading.Lock` comum, em vez de `asyncio.Lock` recriado por loop.
- As 5 interfaces de domínio (`I*Repository`), os 5 repositórios concretos (`Deck`/`Card`/`Category`/`CardReview`/`GenerationSession`) e `duplicate_detection_service.py` viram síncronos (`def`, sem `await`).
- `apps/decks/views.py` e `apps/decks/serializers.py` chamam os repositórios diretamente, sem nenhuma ponte sync↔async.
- `apps/decks/tasks.py` (task Celery `purge_soft_deleted`) chama os repositórios diretamente.
- `apps/decks/management/commands/seed_decks.py`: `asyncio.gather` substituído por `CardRepository.save_many` (`insert_many` em lote do pymongo) — preserva o desempenho de inserção em massa sem depender de concorrência assíncrona. `migrate_card_fields.py` convertido para a API síncrona do pymongo.
- Suíte de testes de `apps/decks` (11 arquivos) adaptada para chamar os repositórios diretamente, sem `asyncio.run`/`await`.
- `README.md`: diagrama de arquitetura simplificado (remove a ponte e os repositórios individuais do nível de arquitetura) e prosa/tabela de stack atualizadas para `pymongo`.
- `PROMPT_REFINADO.md`: decisão `sync-views-async-repositorio` registrada como revisada, com o histórico da decisão original da Sprint 7 preservado.

### Removido
- `apps/decks/infrastructure/async_bridge.py` (`PersistentAsyncExecutor`) — não há mais nenhum consumidor.
- Dependência `motor` de `django/pyproject.toml`/`poetry.lock` (`pymongo` já era dependência direta).
- `apps/decks/tests/test_mongodb_integration.py` — script manual redundante com a suíte real de `apps/decks/tests/` (mesmos repositórios, agora com asserções de verdade em vez de `print`).

### Corrigido
- `apps/decks/management/commands/seed_decks.py`: `SEED_PASSWORD` (senha fixa dos usuários de seed) deixa de ser um literal hardcoded no código — passa a vir de `os.environ["SEED_PASSWORD"]`, seguindo o mesmo padrão já usado por `DJANGO_SECRET_KEY`. Motivo: GitGuardian sinalizou o literal como "Generic Password" no scan da PR desta migração (o valor em si já era pré-existente no `main`, sem risco real — usuário de seed fictício, comando recusa rodar fora de `DEBUG=True` — mas o padrão de código continua incorreto). `SEED_PASSWORD` adicionado a `config.example.env` (placeholder) e ao job `backend-test` do CI (`.github/workflows/ci.yml`), com um valor dummy distinto do usado em dev local.

### Validado
- Suíte completa do projeto (68 testes, Postgres/Mongo/Redis reais, sem mocks) — local e dentro do container `web`.
- `docker compose build web celery-worker celery-beat` — as três imagens buildam sem `motor`.
- `docker compose up -d` com todos os serviços saudáveis; `celery-worker` conectado ao RabbitMQ com a task `purge_soft_deleted` registrada.
- Fluxo real via HTTP: login (`POST /api/v1/auth/login/`) → criação de card (`POST /api/v1/cards/`, `201`) → leitura de volta (`GET /api/v1/cards/{id}/`, `200`) confirmando persistência real no Mongo.

## [Infraestrutura] Corrige falso-negativo do `changelog-check` em PRs só de documentação — 2026-09-08

Fora do ciclo de sprints: bug descoberto ao abrir uma PR que só alterava `PROMPT_REFINADO.md` (arquivo isento na denylist do `changelog-check`) — o job falhava mesmo devendo passar, sem imprimir nenhuma mensagem própria. Causa: `bash -e` (modo estrito) trata `grep -v` que não encontra nenhuma linha correspondente como falha (exit code 1), mesmo sem erro real — e isso aborta silenciosamente uma atribuição `RELEVANT=$(...)` sob `set -e`, antes de chegar no `if` que decide a mensagem. Esse caminho nunca tinha sido exercitado de verdade em CI: as três PRs anteriores (#22, #23, #24) sempre incluíam `CHANGELOG.md` na própria mudança, então o script sempre saía mais cedo, no primeiro `if`.

### Corrigido
- `.github/workflows/ci.yml`, job `changelog-check`: `RELEVANT=$(... | grep -vE '...' || true)` — neutraliza o exit code do `grep` sem afetar a lógica de decisão (`if [ -n "$RELEVANT" ]` continua funcionando igual nos dois sentidos).
- Reproduzido e validado localmente antes e depois da correção, nos dois caminhos (PR só de documentação → sucesso; PR com arquivo relevante sem `CHANGELOG.md` → falha, como esperado).

## [Infraestrutura] Commit do `django/poetry.lock` — 2026-09-08

Fora do ciclo de sprints: bug descoberto ao cortar o primeiro release real (`v0.1.0`) com o `release.yml` da entrada seguinte — `django/poetry.lock` estava no `.gitignore` desde o commit inicial do projeto, então o build Docker em CI (`COPY pyproject.toml poetry.lock ./`) falhava com o arquivo ausente, apesar de existir e funcionar localmente. `poetry install` no `backend-test` do `ci.yml` também rodava sem lock, resolvendo dependências transitivas do zero a cada execução, sem trava de reprodutibilidade — não travava a suíte só porque nenhuma mudança de dependência causou conflito ainda.

### Corrigido
- `django/poetry.lock` removido do `.gitignore` e commitado — prática recomendada pelo próprio Poetry para aplicações (diferente de bibliotecas), garantindo que dev local, CI e build de imagem Docker resolvam exatamente as mesmas versões transitivas.

### Validado
- `docker build ./django` e `docker build ./microservices/document-generator` rodados localmente com sucesso após o commit do lockfile.

## [Infraestrutura] Versionamento SemVer via tag Git + release de imagens no GHCR — 2026-09-08

Fora do ciclo de sprints: fecha a regra mandatória `cicd` (`PROMPT_REFINADO.md`) — "DEVE existir um fluxo de deploy baseado em tags, via GitHub Actions". Complementa o [[changelog-check]] da entrada anterior: agora o próprio `make patch/minor/major` recusa taguear se o `CHANGELOG.md` não mudou desde a última tag.

### Adicionado
- `make patch` / `make minor` / `make major`: calculam a próxima versão a partir da última tag `vX.Y.Z` (via `git describe`), criam uma tag anotada e dão push — com três guardas antes de taguear: working tree limpa, HEAD sincronizado com `origin/main`, e `CHANGELOG.md` alterado desde a última tag (primeiro release, sem tag anterior, pula essa última checagem).
- `.github/workflows/release.yml`: disparado por push de tag `v*.*.*`, builda e publica no GHCR as duas imagens do projeto (`anki-generator-web` a partir de `django/`, `anki-generator-document-generator` a partir de `microservices/document-generator/`) com tags `vX.Y.Z` e `latest`, gravando versão e SHA do commit como labels OCI na própria imagem.
- Documentação dos novos comandos `make` no `README.md`.

### Alterado
- Nenhum arquivo de aplicação — mudança isolada em tooling de release.

### Fora de escopo (decisão explícita)
- Versionamento independente por serviço (django vs. document-generator) — optou-se por uma versão global única do projeto, coerente com este próprio `CHANGELOG.md` ser por projeto, não por serviço.
- Consumir essas imagens versionadas no deploy real da VPS (troca de `docker compose build` local por `docker compose pull` de uma tag fixa do GHCR) — fica para o Sprint 16 (Deploy real).
- Corte do primeiro release (`v0.0.1`) — esta entrada só adiciona a ferramenta; a decisão de quando cortar a primeira tag fica para depois do merge.

## [Infraestrutura] Gate de CHANGELOG obrigatório em PRs — 2026-09-08

Fora do ciclo de sprints: mentoria sobre versionamento (SemVer, tags Git, imagens Docker) identificou que a regra mandatória `changelog` era só verificada de olho, sem gate — nada impedia um PR de mexer em código sem tocar no `CHANGELOG.md`. Este é o primeiro passo (shift-left do próprio gate de CI) antes de construir a automação de tags/release que atende à regra mandatória `cicd`.

### Adicionado
- Job `changelog-check` em `.github/workflows/ci.yml`: falha o PR se ele alterar qualquer arquivo fora de uma lista de exceção (documentação/planejamento: `docs/`, `openspec/`, `.claude/`, `.vscode/`, `README.md`, `PRD.md`, `PROMPT_BRUTO.md`, `PROMPT_REFINADO.md`, `ETAPAS_PROJETO.md`) sem também alterar `CHANGELOG.md`. Roda só em `pull_request`, comparando via merge-base (`origin/<base>...HEAD`) contra a branch de destino — não repete a checagem no `push` pós-merge.
- Lista de exceção é uma denylist (o que NÃO exige changelog), não allowlist — decisão deliberada para que pastas/serviços novos criados no futuro fiquem cobertos pelo gate por padrão, em vez de exigir atualizar o regex toda vez.

### Alterado
- Branch protection da branch `main` no GitHub: passa a exigir PR antes de merge (sem exigência de aprovação de revisor — mantenedor único), os checks `lint`/`backend-test`/`frontend-test` obrigatórios, branch atualizada com `main` antes de mergear (`strict: true`), com bypass de admin mantido (`enforce_admins: false`) para emergências.

### Fora de escopo (decisão explícita)
- `changelog-check` ainda não é um check obrigatório na branch protection — só passa a ser exigido depois de rodar pelo menos uma vez de verdade nesta própria PR, evitando travar merges futuros esperando um status que nunca é reportado.
- Automação `make major/minor/patch` (bump de versão via tag Git anotada) e o workflow de release que builda/publica as imagens Docker no GHCR (atendendo à regra mandatória `cicd`) ficam para uma etapa seguinte.

## [Sprint 8] Pipeline de Testes & CI/CD — 2026-09-07

Nenhuma sprint até aqui (0-7) foi mesclada na `main` com gate automatizado — os testes existentes só rodavam se alguém lembrasse de rodar localmente antes do merge. Antecipada pro lugar da antiga Sprint 10 por decisão explícita do usuário. Fecha também a regra mandatória `ferramentas-lint` (`PROMPT_REFINADO.md`), nunca implementada: o backend não tinha `black` nem `pre-commit` configurados. Ver `openspec/changes/sprint-8-pipeline-ci-cd/`.

### Adicionado
- `.github/workflows/ci.yml`: workflow único do GitHub Actions com 3 jobs independentes (`lint`, `backend-test`, `frontend-test`), disparado tanto em `pull_request` (visando `main`) quanto em `push` (`main`, pós-merge) — mesma suíte nos dois gatilhos.
- Job `backend-test` roda `pytest apps/` contra Postgres, MongoDB e Redis como service containers do próprio job (mesmas imagens do `docker-compose.yml`), não mocks.
- `black` como dependência de dev do Django (`django/pyproject.toml`), com `[tool.black]` configurado.
- `.pre-commit-config.yaml` na raiz do repo, com o hook oficial do `black` restrito a `django/`.
- Badge de status do CI no `README.md`.

### Alterado
- Reformatação única de 54 arquivos Python existentes via `black .`, aplicada antes de ativar o gate `black --check` no CI (comportamento e testes inalterados — só formatação).
- `[tool.black]` (`django/pyproject.toml`) usa `force-exclude` pra nunca tocar `manage.py` nem `**/migrations/*.py` — arquivos gerados pelo próprio Django, não código de aplicação escrito à mão. `force-exclude` (não `exclude`) é necessário pra a exclusão valer também quando o `pre-commit` chama o `black` com a lista explícita de arquivos alterados, não só no `black --check .` do CI.

### Fora de escopo (decisão explícita)
- Ampliar a cobertura de testes existente (a pipeline roda o que já existe; cobertura cresce organicamente a cada sprint futura).
- CD de verdade (deploy automatizado a partir do merge em `main`) — decisão de como o deploy pra VPS acontece fica pra Sprint 16.
- `ruff`/`flake8` além do `black` — não pedido pela regra mandatória.

### Validado
- `pytest apps/`: 68 testes, 0 falhas, após a reformatação via `black`.
- `black --check .`: 92 arquivos verificados (`manage.py` e `**/migrations/*.py` fora do escopo do formatador), 0 divergências.
- `npm test`: 10 arquivos, 35 testes, 0 falhas (frontend não foi alterado nesta sprint).
- `npm run lint`: 0 erros e 0 warnings.

## [Sprint 7] Gerenciamento de Decks & Cards (Frontend) — 2026-08-29

Fecha o ciclo de gerenciamento que até agora só existia na API: usuários autenticados passam a listar, criar, editar e excluir decks e cards pela SPA. Ver `openspec/changes/sprint-7-gerenciamento-deck-card-frontend/`.

### Adicionado
- Tela `/decks` com listagem dos decks do usuário, cards de acesso ao detalhe e estado vazio com CTA de criação.
- Tela `/decks/novo` com formulário de título, descrição, categoria e `daily_review_goal`; após a criação, navega para o detalhe do novo deck.
- Tela `/decks/:deckId` com dados e edição inline do deck, contagem mínima de cards e botão "Ver todos os cards", sem baixar a coleção completa.
- Tela dedicada `/decks/:deckId/cards` com lista, estado vazio e criação/edição/exclusão de cards.
- `GET /api/v1/cards/count/?deck_id=...`, que executa `count_documents` escopado por `owner_id`/soft delete e retorna somente `{ "count": N }`.
- Ponte assíncrona persistente por processo para as chamadas DRF síncrono → Motor, com inicialização da conexão protegida contra concorrência.
- Comando idempotente `migrate_card_fields` para migrar documentos Mongo existentes e substituir índices baseados nos paths antigos.
- Criação inline de categoria a partir do seletor nativo do formulário de deck; a categoria recém-criada é selecionada automaticamente.
- `ConfirmDialog` compartilhado para deck e card, composto com `Card`/`Button` e aviso explícito da janela de retenção de 7 dias.
- Mutations dos clientes de API: `create`/`update`/`delete` para decks e cards, mais `fetchCategories`/`createCategory`.
- Testes Vitest + React Testing Library para contratos de API, contagem no detalhe, navegação dedicada, confirmação de exclusão, estados vazios, CRUD de deck/card, categoria inline e estatísticas do último deck na Home.

### Alterado
- `App.jsx`: o placeholder de `/decks` foi substituído por quatro rotas reais de gerenciamento, incluindo `/decks/:deckId/cards`.
- O contrato de Card foi renomeado em todo o monorepo para `front`, `back`, `front_description` e `back_description`, incluindo domínio, Mongo, API Django, SPA, seed e document-generator; os rótulos visíveis permanecem em português.
- O gráfico da Home deixou de somar a página recente de revisões de todos os decks e agora consome `rating_distribution` do último deck estudado pelo mesmo endpoint usado no detalhe.
- Rate limit global de usuário/anônimo ampliado de 3 para 10 req/s por decisão explícita do usuário; a 11ª chamada dentro da janela continua recebendo `429`.
- `Button` aceita um componente de renderização alternativo para que links mantenham o mesmo padrão visual sem aninhar elementos interativos; `Input` também atende `textarea` com o mesmo estilo auditado.
- Tokens visuais ganharam `overlay` e `letterSpacingUpper`, ambos rastreados diretamente ao `design_system/design-system.html` em `tokens/AUDIT.md`.

### Validado
- `pytest apps/`: 68 testes, 0 falhas — inclui contagem mínima, soft delete, isolamento, migração idempotente, limite 10/11, estatísticas por deck e detalhe+contagem concorrentes.
- `npm test`: 10 arquivos, 35 testes, 0 falhas.
- `npm run lint`: 0 erros e 0 warnings.
- `npm run build`: build de produção concluído.
- `document-generator`: 10 testes, 0 falhas com o payload e o modelo Anki renomeados.
- HTTP real: duas leituras de detalhe + duas contagens simultâneas retornaram `200`; burst retornou 10× `200` e a 11ª `429`; resposta de contagem confirmada como apenas `{ "count": 4 }`.

## [Sprint 6] Ciclo de Vida de Deck/Card — 2026-08-27

Fecha o gap de "só existe create/read completo" — Deck/Card/Category ganham exclusão com retenção de 7 dias (soft delete, não delete físico direto), edição completa via PATCH e meta de estudo persistida por deck. Resolve de vez o gap de cascade delete de `CardReview`, aberto desde a Sprint 3 (`PRD.md` §7.1). Ver `openspec/changes/sprint-6-ciclo-de-vida-deck-card/`.

### Adicionado
- `deleted_at: Optional[datetime]` em `Deck`, `Card` e `Category` — soft delete via timestamp, não um booleano, permite calcular a janela de retenção de 7 dias diretamente.
- Helper único de filtro (`schemas.base_filter`) usado por todo método de leitura das três entidades — inclui `find_by_front`/`find_similar_cards`/`find_duplicates`/`exists_by_front` (nomes atualizados na Sprint 7).
- `DELETE /api/v1/decks/{deck_id}/` cascateia soft delete pros cards do deck; `DELETE /api/v1/cards/{card_id}/` soft-deleta individualmente; `DELETE /api/v1/categories/{category_id}/` soft-deleta a categoria e **desvincula** (não cascateia) os decks que a referenciam (`category_id → None`) — categoria é rótulo organizacional opcional, diferente da relação obrigatória Card→Deck.
- `apps/decks/tasks.py` (`purge_soft_deleted`) — primeira task Celery real do projeto, registrada em `CELERY_BEAT_SCHEDULE`, remove fisicamente registros soft-deletados há mais de 7 dias nas três entidades.
- Serviço `celery-beat` no `docker-compose.yml` — gap encontrado depois do primeiro "pronto": `CELERY_BEAT_SCHEDULE` sozinho não agenda nada, precisa de um processo `celery beat` rodando pra disparar a task na hora certa (só existia `celery-worker`, que apenas consome fila). Volume nomeado `celery_beat_data:/var/lib/celery` (mesmo padrão do `document_generator_audio`) — `--schedule` fora de `/app` porque o bind mount de dev sobrescreve o `chown` da imagem, e o usuário não-root não conseguia escrever o arquivo de estado do scheduler ali.
- `purge-soft-deleted-daily` migrado de `timedelta(days=1)` pra `crontab(hour=0, minute=0)` — horário fixo (meia-noite), não "24h depois de o `celery-beat` ter iniciado" (que dependeria de quando o container subiu/reiniciou pela última vez). `CELERY_TIMEZONE = "America/Sao_Paulo"` (novo) — meia-noite de Brasília, não UTC; `TIME_ZONE` do Django continua UTC (grava tudo em UTC no banco), só o agendamento do Celery respeita o fuso local.
- `daily_review_goal: Optional[int]` em `Deck`, editável via `PATCH` — substitui a meta de estudo client-side/global da Sprint 3.
- `apiFetch` (frontend) trata `403` distintamente de outros erros, com mensagem de permissão clara em vez do erro técnico genérico — `HomePage.jsx` já reflete isso na única tela que hoje renderiza erro de fetch.

### Alterado
- `DeckRepository.delete()`/`CardRepository.delete()`/`CategoryRepository.delete()` passam de delete físico pra soft delete; `update()` de cada repositório passa a exigir `deleted_at: None` no filtro (não é possível editar um registro já soft-deletado por essa via).
- `DeckRepository.delete()` deixou de cascatear delete físico em `GenerationSessionRepository` — com o soft delete, apagar fisicamente uma entidade satélite na hora não faz mais sentido (contradiria a janela de retenção); `GenerationSession` é código morto do protótipo antigo de geração via IA, sem nenhum caminho de criação no produto atual, então isso não tem efeito observável hoje.

### Removido
- `DeckRepository.find_by_user_id`/`count_by_user_id` — código morto achado numa auditoria pré-sprint (duplicavam `find_all`/`count`, nenhum call-site em view/teste/seed).

### Validado
- `pytest apps/`: 53/53 testes passando, incluindo os 10 novos de `test_soft_delete_lifecycle.py` (soft delete, cascade, desvínculo, purge com timestamp forjado, `CardReview` sobrevivendo à exclusão, PATCH imune a `owner_id`/`created_by`/`updated_by` no payload) e os das Sprints 1–5 (nada quebrou).
- `celery-beat` sobe sem erro de permissão, `celery-worker` registra `apps.decks.tasks.purge_soft_deleted`; disparo real via `.delay()` percorrendo RabbitMQ → worker → Mongo confirmado nos logs (`succeeded in 0.02s`).
- `CELERY_TIMEZONE` confirmado nos logs reais do `celery-beat`: `"Reset: Timezone changed from 'UTC' to 'America/Sao_Paulo'"`. `app.conf.timezone`/`app.now()` conferidos via shell, próxima execução calculada batendo com meia-noite de Brasília.

## [Sprint 5] Fundações Transversais: Auditoria & Permissões — 2026-08-23

Fecha duas regras mandatórias declaradas desde a Sprint 0/1 mas nunca implementadas (`permissoes-django`, `auditoria`), e endurece a autenticação service-to-service entre Django e o microsserviço de documentos — item originalmente planejado pra Sprint 9, adiantado pra cá por ser o mesmo tema de hardening. Ver `openspec/changes/sprint-5-fundacoes-transversais/`.

### Adicionado
- `created_by`/`updated_by` em `Deck`, `Card`, `Category`, `CardReview` — preenchidos pelos serializers a partir da request autenticada, nunca aceitos como input do cliente (mesmo padrão de `owner_id`).
- Grupo `standard_user` (Django `Group` nativo), atribuído automaticamente a todo usuário via `post_save` signal (`apps/accounts/signals.py`) — cobre Google, seed (`get_or_create`) e um futuro cadastro por e-mail/senha com um único hook; data migration (`0002_standard_user_group.py`) cria o grupo e faz backfill de usuários já existentes.
- `HasAuthorizedGroup` (`apps/decks/permissions.py`) substitui `IsAuthenticated` puro nas 8 views de decks/cards/categories/reviews — usuário autenticado sem grupo autorizado recebe 403, distinto do 401 de não-autenticado.
- JWT de serviço (HS256) auto-assinado pelo Django (`core/service_auth.py`) e verificado localmente pelo `document-generator` (`app/auth.py`), sem round-trip/introspection — fecha o endpoint `POST /document-generator/v1/decks/export`, que estava sem autenticação nenhuma e com a porta publicada pro host. Rotação sem downtime via `kid` versionado (`SERVICE_JWT_KEYS`/`SERVICE_JWT_ACTIVE_KID`), chave separada do `SIMPLE_JWT`/`DJANGO_SECRET_KEY` de usuário.
- `core/service_clients.py` (`call_document_generator`) — cliente HTTP autenticado reutilizável, pronto pra Sprint 9 (integração Django→document-generator) importar sem reimplementar a assinatura do token.
- Fundação de testes do `document-generator` (FastAPI): `pytest` + `fastapi.testclient.TestClient`, 9 testes cobrindo a verificação do JWT de serviço (token ausente/expirado/`kid` desconhecido/`aud` errada/segredo errado, janela de rotação com duas chaves, rejeição após remoção da chave antiga).

### Validado
- `pytest apps/` (Django): 43/43 testes passando, incluindo os das Sprints 1–4 (nada quebrou com a permission class nova).
- `document-generator` (FastAPI): 9/9 testes passando.
- Verificação manual ponta a ponta via curl: login funcional inalterado; `GET /api/v1/decks/` retorna 200 pra usuário no grupo, 403 pra autenticado sem grupo, 401 sem autenticação; `POST /decks/export` do `document-generator` rejeita sem token (401) e aceita com JWT válido assinado pelo Django (200 + `.apkg` gerado); cenário de rotação completo simulado (duas chaves simultâneas → remoção da antiga → só a nova aceita).

## [Sprint 4] Robustecimento do Frontend — 2026-08-21

Fechamento das lacunas técnicas da primeira entrega da SPA. Ver `openspec/changes/sprint-4-robustecimento-frontend/`.

### Adicionado
- Fundação mínima de testes frontend com Vitest 4, React Testing Library, jest-dom e jsdom; scripts `npm test`/`npm run test:watch` e 6 testes cobrindo Error Boundary, responsividade da sidebar, preferência persistida e exportação PDF sob demanda.
- `ErrorBoundary` global com fallback alinhado aos componentes/tokens existentes, evitando tela branca em falhas não tratadas de renderização.
- Favicon PNG 192×192 derivado do mascote exibido no `README.md`, com composição simplificada para legibilidade em abas do navegador.
- CSS dedicado para `HomePage` e `LoginPage`, eliminando todos os atributos `style` das páginas/componentes.

### Alterado
- Exportação PDF extraída para `lib/exportPdf.js`; `jsPDF` agora usa `import()` dinâmico e sai do caminho crítico. Build de produção: chunk principal de 338 kB, `jspdf` de 391 kB e `html2canvas` de 202 kB, não comprimidos.
- Sidebar passa a recolher automaticamente em viewport de até 1024px quando não há escolha manual. A preferência do usuário continua persistida no `localStorage` e prevalece sobre o breakpoint.
- Home ganhou largura máxima, grid que não força overflow e área do gráfico adaptável; Login ganhou largura fluida com limite preservando a composição original.
- `useAuth` e o contexto base foram separados do `AuthProvider`, eliminando o warning de Fast Refresh e mantendo o lint limpo.
- Makefile e READMEs atualizados com o alvo `frontend-test` e o fluxo de qualidade da SPA.
- Vite atualizado para 6.4.3 e Vitest para 4.1.11; `npm audit` passou com 0 vulnerabilidades em dependências de produção e desenvolvimento.

### Validado
- `make frontend-test`: 3 arquivos, 6 testes, 0 falhas.
- `npm run lint`: 0 erros e 0 warnings.
- `npm run build`: build estático concluído e chunks de PDF separados do principal.
- Chrome headless em 1024×768: Login e Home inspecionadas; sidebar colapsada na Home e nenhuma quebra horizontal (`scrollWidth = viewportWidth = 1024`).

## [Sprint 3] Frontend Base & Home Dashboard — 2026-08-11

Primeira superfície visual do sistema. Ver `openspec/changes/sprint-3-frontend-base-home-dashboard/`.

### Adicionado
- `frontend/`: SPA React via Vite, `react-router` para navegação entre seções, camada de API client (`fetch` + hooks) apontando para `/api/v1/...` com anexação de JWT.
- Tokens de design (`frontend/src/tokens/`) extraídos por auditoria real de `refs/Ashley_files/style.css` (o CSS que `design_system/design-system.html` documenta — um template comercial de portfólio, não um design system de app) — cor, tipografia ("Outfit"), espaçamento, raio de borda, cada valor rastreável a uma linha do CSS original (`AUDIT.md`).
- Componentes base (`Sidebar`, `AppShell`, `Card`, `Button`) construídos do zero em React usando os tokens — não se importa o CSS do template diretamente.
- Tela Home: último deck estudado, meta de estudo + % alcançado (client-side), gráfico de distribuição de revisões por resultado (Chart.js/`react-chartjs-2`) e exportação desse gráfico para PDF (`jsPDF`, direto do canvas).
- Menu lateral (decks, categorias, relatórios, chat IA) — chat IA é só placeholder visual, sem chamada de API (agente real chega na Sprint 10).
- `GET /api/v1/reviews/` (backend) — histórico de `CardReview` do usuário autenticado, mais recentes primeiro; `CardReviewRepository.find_by_owner()` novo.
- Checklist de auditoria de consistência visual (`frontend/src/tokens/VISUAL_AUDIT.md`), executado contra o código real via grep — encontrou e corrigiu 2 desvios (espaçamento inline fora dos tokens em `HomePage.jsx`).
- `Makefile`: alvos `frontend-install`/`frontend-dev`/`frontend-build`/`frontend-lint`/`seed`.
- Tela de login (`/login`) com dois fluxos: e-mail/senha (`dj_rest_auth.views.LoginView`, novo em `apps/accounts/urls.py`) e Google OAuth2 (fluxo "token client" do Google Identity Services — não o botão "Sign In" mais novo, que devolve ID token em vez do `access_token` OAuth2 que o `GoogleOAuth2Adapter` do backend espera). Componente `Input` novo (`frontend/src/components/ui/`).
- Fluxo de refresh de token na SPA: `access` + `refresh` guardados no `localStorage`; em qualquer 401, `apiFetch` tenta renovar via `/auth/token/refresh/` (deduplicando chamadas concorrentes) antes de repetir a requisição original; só desloga (evento `auth:session-expired`) se o refresh também falhar. `AuthContext`/`useAuth()` novos.
- Botão de recolher/expandir a sidebar, estado persistido em `localStorage`.
- `seed_decks.py`: todo usuário seedado agora tem senha conhecida (`anki12345`, documentada em `frontend/README.md`) para permitir login e navegação autenticada de ponta a ponta sem depender de credenciais reais do Google.

### Corrigido (gap de escopo encontrado em implementação)
- A proposta original desta sprint previa "nenhum impacto no backend" — falso: a Sprint 2 persistia `CardReview` mas nunca expunha leitura via API, e a Home não tem como mostrar "último deck estudado"/gráfico de estatísticas sem esse histórico. Resolvido com o menor impacto possível: um método de repositório + uma Generic View reaproveitando tudo que a Sprint 2 já construiu, não um endpoint novo com lógica própria.
- **Corrigido também**: CORS nunca tinha sido configurado (`django-cors-headers` não era nem dependência) — a SPA (`:5173`) e a API (`:8000`) são origens diferentes, então o navegador bloqueava a SPA de ler qualquer resposta, mesmo com JWT válido. Adicionado, com `CORS_ALLOWED_ORIGINS` liberado só pra `localhost:5173` em dev e vazio por padrão (via env var) em produção.
- **Corrigido também**: `Deck.title` gerado pelo comando de seed usava um padrão genérico (`"Categoria — Deck N"`) sem servir como identificador amigável na Home — encontrado testando a Home de verdade, não em revisão de código. `seed_decks.py` agora gera título + descrição reais e variados por deck (`DECK_CATALOG`); a Home exibe `Deck.description` (campo já existente desde a Sprint 2, nunca populado) quando presente.
- **Corrigido também**: "último deck estudado" fazia `GET /cards/{id}/` seguido de `GET /decks/{id}/` (2 requests em cadeia) só pra descobrir o deck de uma revisão — combinado com o double-effect do React 18 StrictMode em dev (`GET /reviews/` disparado 2x), a cadeia completa de 4 requests estourava o throttle de 3 req/s, retornando 429 e travando o card em "Não foi possível carregar o deck". Corrigido denormalizando `deck_id` (referência estável, não um título — sem risco de ficar desatualizado) direto no `CardReview`, no momento da revisão — a SPA agora busca o deck em 1 request só.

### Alterado
- `SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"]`: 15min (Sprint 1) → 1h — o fluxo de dev manual (sem tela de login, token colado no `localStorage`) tornava a duração curta original irritante de testar. Nenhum ajuste necessário no blocklist de refresh token: seu TTL no Redis já é calculado dinamicamente a partir do `exp` real de cada token, não um valor fixo espelhando `ACCESS_TOKEN_LIFETIME`.

### Corrigido (configuração do allauth para login por e-mail/senha)
- `ACCOUNT_LOGIN_METHODS` não estava setado — allauth 65.x, sem essa config, usa o default (login só por `username`), incompatível com o `LoginSerializer` do dj-rest-auth (que manda `{email, password}`) e com `User.USERNAME_FIELD = "email"`. Confirmado pelo erro real da API (`"Deve incluir 'username' e 'password'"`) e inspecionando `allauth.account.app_settings` diretamente. Corrigido com `ACCOUNT_LOGIN_METHODS = {"email"}`.
- `ACCOUNT_SIGNUP_FIELDS` setado inicialmente como dict (formato errado) — confirmado lendo o parser real do allauth (`SIGNUP_FIELDS`, que itera só as chaves de um dict, nunca encontra o sufixo `"*"`) que isso faz todo campo virar `required=False` silenciosamente. Formato correto é lista de strings (`["email*", "password1*", "password2*"]`).
- `seed_decks.py` deixava usuários seedados pré-existentes com senha efetivamente inutilizável: a condição original (`if created or not user.has_usable_password()`) nunca re-setava a senha em reruns, porque `Django.is_password_usable("")` retorna `True` (só checa o marcador `!` de `set_unusable_password()`, não string vazia). Corrigido setando a senha incondicionalmente a cada seed.

### Decisão de escopo
- "Meta de estudo" (tarefa 3.2) não tem nenhum modelo no backend — nunca foi definida em nenhum spec de produto o que uma meta significa (cards/dia? semana?). Em vez de inventar schema sem requisito real, fica em `localStorage` por enquanto (não persiste entre dispositivos) — decisão documentada explicitamente (D7 em `design.md`), não escondida.

### Pendências conhecidas
- Login funciona (e-mail/senha e Google), mas cadastro de conta nova e vínculo de conta (mesmo e-mail via Google e via senha) ainda não — levantamento de requisitos feito, decisão de escopo pendente (ver PRD.md 7.1).
- Bundle de produção (~720KB não comprimido no chunk principal, por causa de `jsPDF`+`html2canvas`+Chart.js) ainda sem code-splitting — aceitável no volume desta sprint, revisitar se o bundle crescer mais.

## [Sprint 2] Decks & Cards (domínio core) — 2026-08-10

Primeira feature real sobre o domínio de deck/card migrado na Sprint 0, agora multi-tenant e com repetição espaçada. Ver `openspec/changes/sprint-2-decks-cards/`.

### Adicionado
- Isolamento multi-tenant em MongoDB: `owner_id` obrigatório em toda assinatura de método de repositório (`Deck`/`Category`/`Card`/`CardReview`), embutido diretamente no filtro da query — mecanismo próprio da camada Motor, já que o `TenantOwnedModel` da Sprint 1 é ORM/Postgres-only.
- Entidade `Category` (nova — não existia no domínio migrado); `Deck` ganhou `category_id`, `Card` ganhou `tags` e os campos de agendamento FSRS (`stability`, `difficulty`, `due_at`, `fsrs_state`).
- Repetição espaçada via FSRS (pacote `fsrs`, o mesmo algoritmo do Anki real desde 2023) — `domain/services/scheduling_service.py`.
- Entidade `CardReview` — um documento por evento de revisão (mesma granularidade do `revlog` do Anki), deliberadamente distinta de `GenerationSession` (que continua representando só o job de geração de cards via IA).
- Endpoints REST versionados (`/api/v1/decks/`, `/categories/`, `/cards/`, `/cards/{id}/review/`) via Generic Views do DRF sobre repositório Motor — serializers `serializers.Serializer` manuais (não `ModelSerializer`), `get_queryset()` retornando lista já resolvida via `async_to_sync`; `APIView` dedicada para a ação de revisão (não é CRUD).
- Índices Mongo por `owner_id`/`deck_id`/`category_id`/`tags`/`due_at`, definidos em `IndexDefinitions` (`schemas.py`) — agora fonte única também para `MongoDBConnectionManager.create_indexes()` (antes havia uma segunda lista hardcoded e divergente).
- Comando de seed multi-tenant (`seed_decks`): múltiplos usuários, decks/categorias/cards com tags, `CardReview` com datas passadas/recentes/futuras — entrypoint `asyncio.run` com `asyncio.gather` para inserções concorrentes reais (sem bridge `async_to_sync`), protegido contra produção (`settings.DEBUG`), suporte a `--reset`.
- 16 novos testes automatizados (isolamento cross-tenant contra Mongo real, CRUD dos endpoints, revisão/agendamento FSRS, cards devidos, guarda de produção do seed) — **28/28 passando** com a Sprint 1.
- Hierarquia de exceções própria do projeto (`core/exceptions.py`): `AppError`, base abstrata (não instanciável diretamente — nem `ABC` sozinho bloqueia isso em subclasses de `Exception`, foi preciso um guard manual). Duas ramificações: `DomainValidationError` (substitui todo `ValueError` cru levantado por entidades/objetos de valor) e `InfrastructureError` → `RepositoryError`/`CardNotFoundError`/`DeckNotFoundError`/`CategoryNotFoundError`/`SessionNotFoundError`/`MongoNotConnectedError`/`MongoConfigError` (substitui os `RuntimeError`/`ValueError` da camada Mongo). Consolidado em `apps/decks/infrastructure/exceptions.py`, corrigindo de passagem um layering estranho: `RepositoryError` vivia dentro de `card_repository.py` e todo outro repositório importava dela como se fosse módulo compartilhado.

### Corrigido
- **Bug real de produção, descoberto via verificação end-to-end com requests HTTP reais (não só testes unitários)**: `AsyncIOMotorClient` fica preso ao event loop em que foi criado; `asgiref.sync.async_to_sync` cria um event loop novo a cada chamada bridged, sem loop "principal" já rodando na thread. O singleton `MongoDBConnectionManager` e o cache de `_collection` por instância de repositório quebravam com `RuntimeError: Event loop is closed` já na segunda/terceira chamada do processo. Corrigido: `is_connected()` agora valida o loop atual e força reconexão quando diverge; repositórios pararam de cachear `_collection` na instância.
- `GenerationSessionRepository.find_by_id()` (Sprint 0) chamava `CardRepository.find_by_deck_id()` sem `owner_id` — quebrado pela mudança acima; `owner_id` agora é parâmetro explícito também nesse método.
- **Segundo bug real, também de produção, encontrado em revisão pré-commit**: `datetime.utcnow()` (deprecated) foi trocado por `datetime.now(timezone.utc)` em todo `apps/decks/` — mas o mais importante foi o que essa troca revelou: Motor/pymongo devolvem datetime *naive* na leitura (mesmo quando o valor foi inserido como aware), então revisar o mesmo card uma segunda vez (com `due_at`/`last_reviewed_at` vindos do Mongo) quebrava com `TypeError: can't subtract offset-naive and offset-aware datetimes` dentro do `fsrs.Scheduler`. Corrigido na fronteira `schemas.py`: novo helper `datetime_from_mongo()` reanexa o offset UTC em toda leitura, usado nos cinco schemas. Validado revisando o mesmo card 3x seguidas via API real.

### Qualidade de código (revisão pré-commit)
- Espaço em branco no fim de linha removido de 16 arquivos em `apps/decks/` (domínio + infraestrutura, código herdado da Sprint 0 nunca revisado antes).
- `seed_decks.py` reescrito para legibilidade: os `asyncio.gather(*( ... for ... ))` aninhados de 3 níveis viraram "monta a lista de objetos" → "salva tudo concorrentemente" como dois passos nomeados e separados, sem custo de performance; números mágicos (`2` decks por categoria, `4` cards por deck) viraram constantes nomeadas.

### Decisão de escopo
- Métodos/serviços legados do protótipo antigo de geração de vocabulário (`find_by_word`, `find_similar_cards`, `find_duplicates`, `exists_by_word`, `duplicate_detection_service`, `card_quality_service`) — não usados por nenhuma view/URL, não previstos no PRD — foram mantidos e escopados por `owner_id`, por decisão explícita do usuário, para o caso do agente de IA (Sprint 10) reaproveitar essa lógica.

## [Sprint 1] Autenticação & Multi-tenant — 2026-08-05

Primeira feature real do sistema, sobre a fundação da Sprint 0. Ver `openspec/changes/sprint-1-autenticacao-multi-tenant/`.

### Adicionado
- App `django/apps/accounts/`: model de usuário customizado (`email` único, `USERNAME_FIELD = "email"`), reaproveitando `AbstractUser`.
- Autenticação JWT (`djangorestframework-simplejwt`) com refresh token revogável via blocklist no Redis — logout tem efeito imediato, sem esperar a expiração natural do token.
- Login via Google OAuth (`django-allauth` + `dj-rest-auth`), exposto como endpoint REST (`/api/v1/auth/google/`) devolvendo JWT em vez de página HTML — decisão mentorada, justificada pela SPA (Sprint 3) ficar em origem separada (S3) da API Django.
- Isolamento multi-tenant reutilizável: `TenantOwnedModel`/`TenantOwnedQuerySet` (`apps/accounts/tenancy.py`) — qualquer model futuro herda em vez de reimplementar o filtro por usuário dono. Confirmado que "multi-tenant" neste projeto = isolamento por usuário, sem entidade `Organization`/`Tenant` separada.
- `AuditMixin`/`AuditSerializerMixin` (`apps/accounts/audit.py`): `created_at/by`, `updated_at/by` preenchidos automaticamente a partir do usuário autenticado, ignorando qualquer valor enviado pelo cliente.
- Rate limiting de 3 req/s por usuário/cliente via throttle classes do DRF, usando o Redis já configurado.
- Primeira infraestrutura de testes automatizados do projeto: pytest + pytest-django, 12 testes cobrindo isolamento multi-tenant, auditoria, rate limiting, permissões e o ciclo completo de refresh/logout do JWT.

### Corrigido
- `AUTH_USER_MODEL` definido antes de qualquer migration real ter sido aplicada com dados reais — única janela seguras para essa troca (documentado em design.md desta sprint).

### Pendências conhecidas
- `GOOGLE_OAUTH_CLIENT_ID`/`GOOGLE_OAUTH_CLIENT_SECRET` ainda não configurados com credenciais reais (requer criar um projeto OAuth no Google Cloud Console) — o fluxo de login com Google em si não foi validado ponta a ponta com o Google de verdade; toda a mecânica de emissão/revogação de JWT foi validada de forma independente.

## [Sprint 0] Fundação de arquitetura — 2026-08-04

Migração do monólito FastAPI incompleto para a arquitetura-alvo (Django como backend principal + microsserviços FastAPI satélites), conforme `openspec/changes/migrate-to-django-microservices-architecture/`.

### Adicionado
- Projeto Django (`django/core/` + `django/apps/decks/`), Python 3.13, Django 6, DRF, settings segregadas por ambiente (`local`/`production`), `python-dotenv` + `DJANGO_SECRET_KEY` via variável de ambiente.
- Domínio de deck/card/geração (`apps/decks/domain/`) e repositórios MongoDB via Motor (`apps/decks/infrastructure/`), consolidados a partir do protótipo anterior — com correção de um bug real de conversão `ObjectId ↔ UUID` que impedia `save`/`find_by_id` de funcionar.
- Microsserviço FastAPI de geração de documentos (`microservices/document-generator/`), com exportação `.apkg` (genanki + gTTS) validada end-to-end via container.
- `docker-compose.yml` na raiz: Django, PostgreSQL, MongoDB, Redis, RabbitMQ, Celery worker e o microsserviço de documentos — todos os containers de aplicação rodando com usuário non-root dedicado e `entrypoint.sh`.
- Fundação Celery + RabbitMQ (broker) + Redis (result backend/cache), sem tasks reais ainda.
- URLs versionadas (`/api/v1/...`) com endpoint de health check.
- `PRD.md` com roadmap completo do projeto em sprints.
- `frontend/` (placeholder da Sprint 3, ainda sem código).

### Alterado
- **Reorganização do monorepo por unidade implantável** (ver `<estrutura_monorepo>` em `PROMPT_REFINADO.md`): o Django, que estava espalhado solto na raiz (`core/`, `apps/`, `manage.py`, `pyproject.toml`, `Dockerfile`), passou para `django/`; `services/` foi renomeado para `microservices/` (evita colisão de nome com `apps/decks/domain/services/`, que já significa "serviços de domínio" em DDD). `docker-compose.yml` e `Makefile` continuam na raiz, atualizados para os novos caminhos (`poetry -C django ...`).
- `Makefile`: removido o alvo Postgres órfão (subia um container não usado por nenhum código); novos alvos `up`/`down`/`logs`/`migrate`/`makemigrations`/`run`.
- `pyproject.toml`: dependências FastAPI-específicas (genanki, gTTS, fastapi, uvicorn, pydantic-settings, sqlalchemy não utilizada) removidas — agora vivem em `microservices/document-generator/requirements.txt`; Python `^3.13`.
- `test_mongodb_integration.py` portado para `apps/decks/tests/`, roda a partir da raiz do projeto sem depender de `legacy/` no path.

### Removido
- `legacy/`, `presentation/`, `shared/`, `main.py`, `generator_v2.py` (raiz) — conteúdo reaproveitável migrado; o restante era duplicado ou não utilizado.

### Corrigido
- Bug de conversão `ObjectId → UUID` (e vice-versa) em `CardRepository`/`DeckRepository`/`GenerationSessionRepository`: o código original tentava construir um `uuid.UUID` diretamente a partir do hex de 24 caracteres de um `ObjectId` (que precisa de 32), o que fazia `save`/`find_by_id` falharem sempre. Nunca havia sido validado funcionando antes desta sprint.
