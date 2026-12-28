# One command for each common job. Run from Git Bash on Windows, or any POSIX shell.
API := apps/api
WEB := apps/web
COMPOSE := docker compose
# The API's tools run in a container: some hosts block unsigned native Python modules.
API_TOOL := $(COMPOSE) run --rm api-dev

.PHONY: up down logs migrate migration seed client check check-api check-web check-client \
        test-api test-web test-e2e format figures stills check-player load-test backup restore-test \
        app-files app

up: ## Start database, API, worker and web
	$(COMPOSE) up -d --build --wait

down: ## Stop everything
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f --tail=100

migrate: ## Apply database changes
	$(COMPOSE) run --rm api alembic upgrade head

migration: ## Create a database change: make migration name="add plan version"
	$(API_TOOL) alembic revision -m "$(name)"

seed: ## Sample gym, people and exercises. Development only
	$(COMPOSE) run --rm api python -m app.seed

client: ## Regenerate the TypeScript client from the API
	$(API_TOOL) python -m app.export_openapi /packages/api-client/openapi.json
	cd $(WEB) && npx openapi-typescript ../../packages/api-client/openapi.json -o ../../packages/api-client/schema.d.ts

figures: ## Development only: export the library for the 3D viewing page and /dev/figures
	$(API_TOOL) python -c "import json; from app.modules.training.library import EXERCISES; print(json.dumps(EXERCISES))" > $(WEB)/public/dev-library.json

stills: figures ## Development only: render the still picture of every exercise into public/exercise-stills
	node packages/exercise-3d/scripts/render-stills.mjs

format:
	$(API_TOOL) sh -c "ruff format . && ruff check --fix ." 
	cd $(WEB) && npx prettier --write src tests

check: check-api check-web check-player check-client ## Formatting, lint, types and all fast tests

check-api:
	$(API_TOOL) sh -c "ruff format --check . && ruff check . && mypy app && pytest"

check-web:
	cd $(WEB) && npx prettier --check src tests
	cd $(WEB) && npx eslint
	cd $(WEB) && npx next typegen && npx tsc --noEmit
	cd $(WEB) && npx vitest run

check-player: figures ## The 3D exercise player package: types and tests over the exported library
	cd packages/exercise-3d && npx tsc -p tsconfig.json && npx vitest run --root . src

check-client: ## Fails if the generated client is out of date (B5)
	$(API_TOOL) python -m app.export_openapi --check /packages/api-client/openapi.json

test-api:
	$(API_TOOL) pytest $(args)

test-web:
	cd $(WEB) && npx vitest run

test-e2e: ## Needs `make up` and `make seed` first
	cd $(WEB) && npx playwright test

app-files: ## The screens the phone app carries, as plain files in apps/web/out
	cd $(WEB) && BUILD_FOR=app npx next build && node tools/tidy-app-files.mjs

app: app-files ## The Android app for testing, for the site at APP_BASE_URL. For Google Play: task=bundleRelease
	cd $(WEB) && npx cap sync android
	cd apps/android && ./gradlew $(or $(task),assembleDebug)

load-test: ## NFR-3: 100 gyms, 50,000 members, 20 check-ins a second, in its own database
	$(COMPOSE) run --rm loadtest

backup: ## Copy the local database to backups/ (pg_dump custom format). Production uses the host's backups
	mkdir -p backups && $(COMPOSE) exec -T db pg_dump -U postgres --format=custom gymee > backups/gymee-$$(date +%Y%m%d-%H%M%S).dump

restore-test: ## NFR-4: back up, restore into an empty database, compare every table: make restore-test db=gymee
	$(COMPOSE) exec -T db sh -s -- $(or $(db),gymee) < infra/postgres/restore-test.sh
