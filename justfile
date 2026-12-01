# Canon Engine — Dockerized Microservices Runner (Zero Host Dependencies)
# Series data lives outside the repo in CANON_DATA_DIR (default: ~/data/canon-engine)
set shell := ["zsh", "-cu"]

data_dir := env_var_or_default("CANON_DATA_DIR", env_var("HOME") + "/data/canon-engine")
web_port := env_var_or_default("CANON_WEB_PORT", "8100")
canon_api_port := env_var_or_default("CANON_API_PORT", "8101")
schema_port := env_var_or_default("SCHEMA_PORT", "8102")
ingest_port := env_var_or_default("INGEST_PORT", "8103")
phoenix_port := env_var_or_default("PHOENIX_PORT", "6106")
phoenix_grpc_port := env_var_or_default("PHOENIX_GRPC_PORT", "4417")

network := "canon-net"
web_image := "canon-web-ui:latest"
canon_image := "canon-api:latest"
schema_image := "canon-schema-registry:latest"
ingest_image := "canon-ingest-api:latest"

default:
    @just --list

# Ensure external data directories exist
[private]
ensure-dirs:
    mkdir -p "{{data_dir}}/series" "{{data_dir}}/platform/schema" "{{data_dir}}/platform/ingest" "{{data_dir}}/observer/phoenix"

# Create the shared bridge once
[private]
ensure-net:
    docker network inspect {{network}} >/dev/null 2>&1 || docker network create {{network}}

# Build custom microservice Docker images
build:
    docker build -f docker/Dockerfile.canon -t {{canon_image}} .
    docker build -f docker/Dockerfile.schema -t {{schema_image}} .
    docker build -f docker/Dockerfile.ingest -t {{ingest_image}} .
    docker build -f docker/Dockerfile.web -t {{web_image}} .

# Start all four Compose planes
up: ensure-dirs ensure-net build observer-up schemaflow-up ingestflow-up canonflow-up
    @echo "Canon Engine running on {{network}} (data: {{data_dir}}):"
    @echo "  - Web UI:          http://127.0.0.1:{{web_port}}"
    @echo "  - Canon API:       http://127.0.0.1:{{canon_api_port}}/health"
    @echo "  - Schema Registry: http://127.0.0.1:{{schema_port}}/health"
    @echo "  - Ingest API:      http://127.0.0.1:{{ingest_port}}/health"
    @echo "  - Phoenix Traces:  http://127.0.0.1:{{phoenix_port}}"

observer-up: ensure-dirs ensure-net
    CANON_DATA_DIR="{{data_dir}}" PHOENIX_PORT="{{phoenix_port}}" PHOENIX_GRPC_PORT="{{phoenix_grpc_port}}" docker compose -f docker/compose.observer.yml up -d

observer-down:
    docker compose -f docker/compose.observer.yml down

schemaflow-up: ensure-dirs ensure-net
    CANON_DATA_DIR="{{data_dir}}" SCHEMA_PORT="{{schema_port}}" docker compose -f docker/compose.schemaflow.yml up -d

schemaflow-down:
    docker compose -f docker/compose.schemaflow.yml down

ingestflow-up: ensure-dirs ensure-net
    CANON_DATA_DIR="{{data_dir}}" INGEST_PORT="{{ingest_port}}" docker compose -f docker/compose.ingestflow.yml up -d

ingestflow-down:
    docker compose -f docker/compose.ingestflow.yml down

canonflow-up: ensure-dirs ensure-net
    CANON_DATA_DIR="{{data_dir}}" CANON_WEB_PORT="{{web_port}}" CANON_API_PORT="{{canon_api_port}}" PHOENIX_PORT="{{phoenix_port}}" docker compose -f docker/compose.canonflow.yml up -d

canonflow-down:
    docker compose -f docker/compose.canonflow.yml down

down: canonflow-down ingestflow-down schemaflow-down observer-down

restart: down up

status:
    docker ps --filter "network={{network}}" --format "table {{'{{.Names}}'}}\t{{'{{.Status}}'}}\t{{'{{.Ports}}'}}"
    @echo "--- Health Probes ---"
    @curl -fsS http://127.0.0.1:{{canon_api_port}}/health && echo ""
    @curl -fsS http://127.0.0.1:{{schema_port}}/health && echo ""
    @curl -fsS http://127.0.0.1:{{ingest_port}}/health && echo ""

# Run contract and continuity law tests inside canon-api
test:
    docker exec canon-api pytest -q /app/tests

# Launch ephemeral stdio MCP server against canon-api storage
mcp: ensure-dirs
    docker run --rm -i --network {{network}} -v "{{data_dir}}/series:/app/data/series" -v "$(pwd)/ontology:/app/ontology:ro" -v "$(pwd)/shared:/app/shared:ro" -v "$(pwd)/services:/app/services:ro" {{canon_image}} python -m services.canon_api.mcp_server

logs:
    docker compose -f docker/compose.canonflow.yml -f docker/compose.schemaflow.yml -f docker/compose.ingestflow.yml logs -f --tail=50
