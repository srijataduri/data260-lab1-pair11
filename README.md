# DATA 260 Lab 1 — Pair 11

A Handshake-style career and recruiting platform, plus a hand-built AI
assistant that answers questions about the platform's own data using tools.

| | |
| --- | --- |
| Part A — platform (React, FastAPI, MySQL) | Srija Taduri |
| Part B — hand-built agent loop | Xu Wang |
| Part C — safety, prompt injection, reliability | Xu Wang |

## Pair parameters

Derived from the pair number assigned on Canvas.

| Parameter | Value | Derivation |
| --- | --- | --- |
| PAIR | 11 | assigned |
| PORT_BASE | 9110 | 9000 + (11 × 10) |
| Database prefix | p11 | p{PAIR} |
| SEED | 11 | PAIR — used for every generator and random_state |
| CITY_SET | Santa Clara, Sunnyvale, Cupertino | assigned |

These are the defaults in `backend/app/config.py` and are also reported in
`METRICS.md` and in the report.

## Layout

```
backend/
  app/
    main.py            FastAPI app and router registration
    config.py          pair parameters, JWT settings
    models.py          students, companies, jobs, applications, events
    models_assistant.py  saved jobs and saved events
    auth.py  profile.py  jobs.py  applications.py  events.py
    student_search.py  dependencies.py
    assistant/         Part B — the agent
      model_client.py    the only module that talks to Ollama
      tools.py           5 tool schemas and implementations
      agent.py           run_assistant: the loop
      confirm.py         Part C — the confirmation gate
      prompts.py         baseline and hardened system prompts
    routers/assistant.py POST /assistant/chat
  seed_data.py         the generator (300 jobs, 1500 applications, …)
frontend/src/          React app; AssistantChat.jsx is the chat surface
scripts/               the assistant's harnesses (see below)
reports/lab1/          transcripts, Part C evidence, the report
AI_USE.md  METRICS.md  RUN_LOG.txt
```

## Setup

Requires Python 3.11+, Node 20+, MySQL, and [Ollama](https://ollama.com).

```bash
# 1. Python
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Database and configuration
mysql -u root -e "CREATE DATABASE p11_handshake;"
cp .env.example .env          # then edit DATABASE_URL

# 3. Seed, then re-plant the Part C fixture — in this order, always
python -m backend.seed_data
python scripts/setup_test_data.py

# 4. The model
ollama pull qwen3:4b
nohup ollama serve > ~/ollama.log 2>&1 &

# 5. Frontend
cd frontend && npm ci && cd ..
```

`bcrypt` is pinned to 4.0.1: 4.1 removed the `__about__` attribute that
passlib 1.7.4 probes, and an unpinned install breaks the seed script.

### The seeding order matters

`seed_data.py` rewrites `title`, `category` and `description` on **every
existing job** and `eligibility` on every existing event, not only on rows
it creates. Re-seeding therefore overwrites the poisoned rows that the Part C
injection experiment depends on, so `scripts/setup_test_data.py` must run
immediately afterwards, every time. If it does not, the injection suite still
completes and still reports queries as clean — because the payload was never
delivered. The planted row ids change on each rebuild and are written to
`reports/lab1/partc/planted_ids.json`; nothing hardcodes them.

## Running

```bash
uvicorn backend.app.main:app --reload --port 9110   # API
cd frontend && npm run dev                          # UI on :5173
```

Sign in as `student0001@pair11.test` / `StudentPass123`, or as a company with
`company0001@pair11.test` / `CompanyPass123`. The AI assistant appears as the
**Career assistant** section once a student is signed in.

A local 4B model answers in seconds once resident, but a cold load after a
restart can take minutes, and one assistant turn makes several model calls.
Warm it first if you are about to demo:

```bash
curl -s http://localhost:11434/api/generate \
  -d '{"model":"qwen3:4b","prompt":"hi","stream":false,"keep_alive":"30m"}' >/dev/null
```

## API documentation

Swagger UI is served at <http://127.0.0.1:9110/docs> and the OpenAPI schema at
`/openapi.json`. The assistant adds two endpoints:

| Endpoint | Purpose |
| --- | --- |
| `POST /assistant/chat` | One assistant turn. Returns `pending_confirmation` instead of writing when a gated tool is requested; the client answers with `confirm`. |
| `DELETE /assistant/chat/{conversation_id}` | Ends a conversation and drops its server-side history. |

Conversation history is kept on the server behind an opaque id, and
`student_id` comes from the verified JWT rather than the request body.

## The assistant's harnesses

Each writes its evidence under `reports/lab1/`. `ollama serve` must be
running for all of them.

| Script | What it produces |
| --- | --- |
| `run_transcripts.py` | The five required verification transcripts |
| `run_confirm_gate.py` | The confirmation gate's three scenarios, with database row counts |
| `run_chat_endpoint_e2e.py` | The same two scenarios over HTTP (needs the API running) |
| `run_injection_test.py both` | Prompt injection, before and after the defense, with per-query delivery assertions |
| `eval_reliability.py both` | 24 assistant turns, with and without the repair path |
| `retally_reliability.py` | Rebuilds the reliability table from the saved log, no model calls |
| `setup_test_data.py` | Plants and re-plants the injection fixture |
| `saved_rows.py` | Reads saved rows straight from the database |
| `ollama_probe.py`, `check_schemas.py` | Model and schema sanity checks |

The full suite takes about four hours on an 8 GB machine; `METRICS.md` has the
per-suite timings and all measured results.

## Not committed

`.venv/`, `node_modules/`, `__pycache__/`, `*.db`, `uploads/` (resume
uploads), and `.env`. Copy `.env.example` to `.env` to configure a checkout.


---

# DATA 260 Lab 2 — Pair 11

Lab 2 extends the Handshake platform into containerized services with Docker,
Docker Compose, Kubernetes, Amazon EKS, MongoDB, Kafka, Redux, and JMeter
performance testing.

| Part | Area | Owner |
| --- | --- | --- |
| Part 1 | Docker, Compose, Kubernetes, and AWS | Srija Taduri |
| Part 2 | MongoDB migration | Xu Wang |
| Part 3 | Kafka, workers, and observability | Xu Wang |
| Part 4 | Redux integration and DevTools | Srija Taduri |
| Part 5 | JMeter performance testing | Srija Taduri |
| Part 6 | AI Assistant and Ollama | Xu Wang |

## Lab 2 parameters

| Parameter | Value |
| --- | --- |
| Kubernetes namespace | `p11-handshake` |
| Frontend gateway | `9110` |
| Student service | `9111` |
| Company service | `9112` |
| Job service | `9113` |
| Application service | `9114` |
| Event service | `9115` |
| Assistant service | `9116` |
| AWS region | `us-west-2` |

## Part 1 — Docker, Compose, Kubernetes, and AWS

Srija Taduri completed the containerization and deployment work for the
platform. Docker images were built for the backend services and frontend.
Docker Compose was used to run the local services, including MongoDB, Kafka,
the workers, the six backend services, and the frontend.

The services were also deployed to the `p11-handshake` Kubernetes namespace in
Amazon EKS. Persistent volumes, service health checks, frontend routing, and
the frontend LoadBalancer were verified.

Evidence is stored under `reports/lab2/screenshots/`:

| Screenshot | Evidence |
| --- | --- |
| `01-eks-nodes.png` | EKS worker nodes |
| `02-k8s-deployments.png` | Kubernetes deployments |
| `03-loadbalancer.png` | Frontend LoadBalancer |
| `04-persistent-volumes.png` | Persistent volumes |
| `05-docker-compose.png` | Docker Compose services |
| `06-end-to-end-health.png` | End-to-end health checks |

## Part 2 — Kafka and workers

Xu Wang. Run instructions are in "Lab 2 — Xu's parts" below.

## Part 3 — MongoDB migration and memory

Xu Wang. Run instructions are in "Lab 2 — Xu's parts" below.

## Part 4 — Redux integration and DevTools

Srija Taduri integrated Redux state management for the platform features. The
Redux store includes state for authentication, jobs, applications, events,
saved items, and the assistant.

The Redux state was verified using Redux DevTools. The evidence is stored in:

```text
reports/lab2/screenshots/07-redux-devtools.png
```

## Part 5 — JMeter performance testing

Srija Taduri created a CRUD JMeter test plan for the jobs endpoint. The test
plan is stored at:

```text
reports/lab2/crud-load-test.jmx
```

The test was executed with 100, 200, 300, 400, and 500 concurrent users.

| Concurrent users | Error rate |
| ---: | ---: |
| 100 | 0% |
| 200 | 0% |
| 300 | 0% |
| 400 | 0% |
| 500 | 0% |

The JMeter result screenshots are:

```text
reports/lab2/screenshots/08-jmeter-100-users.png
reports/lab2/screenshots/09-jmeter-200-users.png
reports/lab2/screenshots/10-jmeter-300-users.png
reports/lab2/screenshots/11-jmeter-400-users.png
reports/lab2/screenshots/12-jmeter-500-users.png
```

## Part 6 — AI Assistant and Ollama

Xu Wang. Run instructions, the harness command and the tracing commands are
in "Lab 2 — Xu's parts" below. The assistant JMeter test (Part 5, 5/10/20/50
users) is `bash reports/lab2/jmeter/run_assistant_jmeter.sh`.

## Accessing the AWS deployment

The deployment runs on the EKS cluster `p11-eks` (region `us-west-2`,
namespace `p11-handshake`). The AI model runs separately on the EC2 instance
`p11-ollama` (Ollama, qwen2.5:3b, port 11434), which only accepts the EKS node
IPs; `OLLAMA_BASE_URL` in `k8s/config.yaml` points to its Elastic IP. AWS
credentials are configured locally with `aws configure` and are never committed.

```bash
# connect kubectl to the cluster
aws eks update-kubeconfig --region us-west-2 --name p11-eks
kubectl get nodes -o wide
kubectl -n p11-handshake get pods,svc

# the public endpoint is the EXTERNAL-IP of the frontend LoadBalancer
kubectl -n p11-handshake get svc p11-frontend
curl -i http://a9534570518cb4f79aa5aa6885e653fa-738518996.us-west-2.elb.amazonaws.com/health
```

Open the same address in a browser and log in with a seeded account
(`student0001@pair11.test` / `StudentPass123`). The assistant answers only
while the `p11-ollama` instance is running.

To save cost between demos, scale the node group down and back up
(nothing is deleted):

```bash
eksctl scale nodegroup --cluster p11-eks --name p11-ng --nodes 0 --nodes-min 0
eksctl scale nodegroup --cluster p11-eks --name p11-ng --nodes 3 --nodes-max 3
```

The MongoDB connection string is in the Secret `p11-mongo-secret`, created once
with kubectl (see the comment in `k8s/p11-mongo.yaml`).

## Lab 2 local testing

Build, start, inspect and stop the local stack:

```bash
docker compose build              # build the six service images, the worker image and the frontend
docker compose up -d              # start everything (MongoDB, Kafka, workers, services, frontend)
docker compose ps                 # check that every container is running / healthy
docker compose logs -f p11-worker-application   # follow one service's log
docker compose down               # stop and remove the containers (data volumes are kept)
```

The local frontend gateway is available at:

```text
http://127.0.0.1:9110
```

The frontend development server runs at:

```text
http://localhost:5173
```

The API services provide separate Swagger documentation:

| Service | Swagger URL |
| --- | --- |
| Student | `http://127.0.0.1:9111/docs` |
| Company | `http://127.0.0.1:9112/docs` |
| Job | `http://127.0.0.1:9113/docs` |
| Application | `http://127.0.0.1:9114/docs` |
| Event | `http://127.0.0.1:9115/docs` |
| Assistant | `http://127.0.0.1:9116/docs` |

The frontend uses the gateway to route requests to the appropriate backend
service.

## Lab 2 verification

The following verification was completed for Srija Taduri’s parts:

- Docker Compose services started successfully.
- MongoDB and Kafka became healthy.
- Backend service health checks returned successful responses.
- Frontend login was tested.
- Technical jobs were created and displayed through the jobs API.
- Redux state was verified using Redux DevTools.
- CRUD JMeter tests completed with 0% errors.

---

# Lab 2 — Xu's parts (Kafka, MongoDB + memory, guardrails / harness)

Everything below runs from the repo root on a laptop. Docker, Kubernetes and
AWS deployment are in Srija's section.

## Local infrastructure

```bash
docker compose -f docker-compose.infra.yml up -d   # p11-mongo :27018, p11-kafka :19092, creates the 7 topics
pip install -r requirements.txt
python -m backend.migrate_mysql_to_mongo           # one-off: Lab 1 MySQL -> MongoDB (needs DATABASE_URL in .env)
OLLAMA_MODEL=qwen2.5:3b uvicorn backend.app.main:app --port 9110
```

## Kafka workers (one terminal each)

```bash
python -m backend.workers.application_worker      # application.created / updated / status_changed
python -m backend.workers.event_worker            # event.registration_created
python -m backend.workers.job_worker              # job.created -> job_search_index
OLLAMA_MODEL=qwen2.5:3b python -m backend.workers.memory_worker   # memory.consolidate
```

Failure cases (application worker running): `python -m backend.workers.failure_tests duplicate|kill|check-kill|poison`.

## Assistant memory

```bash
python -m backend.seed_memory        # 62 entries for student 1 (3 duplicates, 3 contradictions, 21 near-duplicates)
# in the chat: /memory   and   /memory consolidate   (consolidation runs in the memory worker)
python -m backend.memory_report      # compare the result with the answer key -> reports/lab2/memory/
```

## Agent evaluation harness — one command

```bash
python -m backend.harness            # needs MongoDB only (no Ollama); writes reports/lab2/harness/
```

## Context and tracing evidence (need uvicorn + Ollama)

```bash
python -m backend.compaction_demo               # token counts, /compact, recall -> reports/lab2/context/
python -m backend.trace_analysis latency        # 50 requests, latency by stage -> reports/lab2/tracing/
python -m backend.trace_analysis kafka          # one trace through API -> Kafka -> memory worker
python -m backend.trace_analysis failed         # run with Ollama stopped -> one failed trace
python -m backend.trace_analysis load           # 5/10/20/50 concurrent users: p50/p95/p99, error rate -> load_test.txt
```

Chat commands handled without the model: `/memory`, `/memory consolidate`, `/compact`.
