# obruno.dev

Portfólio interativo de **Bruno R. Pianca** construído em torno de um agente híbrido em **Google ADK + Vertex AI**, hospedado 100% no **Google Cloud Platform (GCP)**.

## Arquitetura

- **`frontend/`** (`obruno-web` — Cloud Run público, `southamerica-east1`): Next.js App Router (TypeScript) com estética monocromática estilo Apple (Light/Dark, zero azul), mascote pixelado, modal expansível em 2 estágios (65% Chat / 35% Fluxograma vivo do Google ADK com inspeção de prompt por mensagem) e camada BFF que autentica no backend via **GCP IAM Identity Token** + cookie anônimo `HttpOnly` + reCAPTCHA Enterprise invisível.
- **`backend/`** (`obruno-agent` — Cloud Run privado `--no-allow-unauthenticated`, `southamerica-east1`): FastAPI + **Google ADK** (`ConciergeRootAgent`, `JobFitAgent`, `ProjectArchitectAgent`), base de conhecimento versionada em `backend/knowledge/*.yaml` validada por Pydantic v2, **`FirestoreSessionService`** herdando `BaseSessionService` (TTL automático de 30 dias), guardrails em `before_model_callback` / `after_model_callback` e telemetria **OpenTelemetry → Google Cloud Trace**.
- **`infra/gcp/`**: scripts idempotentes de provisionamento (`setup.sh`, `bind-iam-and-budget.sh`, `cleanup-policy.json`).

## Desenvolvimento Local

### Backend
```bash
cd backend
uv sync --python 3.12
cp .env.example .env
uv run fastapi dev app/main.py --port 8080
```

Testes, lint e evals:
```bash
cd backend
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
uv run mypy app
```

### Frontend
```bash
cd frontend
pnpm install
cp .env.example .env.local
pnpm dev
```

Verificação:
```bash
cd frontend
pnpm typecheck
pnpm lint
pnpm test
pnpm build
```

## Conectar domínio customizado `obruno.dev` no futuro

Quando adquirir o domínio `obruno.dev`:
1. No Cloud Run (`southamerica-east1`), mapeie o domínio ao serviço `obruno-web`:
   ```bash
   gcloud beta run domain-mappings create \
     --service=obruno-web \
     --domain=obruno.dev \
     --region=southamerica-east1 \
     --project=obruno-dev-prod
   ```
2. Aponte os registros DNS exibidos pelo comando (`A`/`AAAA` ou `CNAME`) no seu registrador.
3. Atualize a variável `NEXT_PUBLIC_SITE_URL=https://obruno.dev` no serviço `obruno-web` e adicione `obruno.dev` aos domínios permitidos da chave reCAPTCHA Enterprise.
