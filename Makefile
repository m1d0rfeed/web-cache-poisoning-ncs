# =============================================================================
# Web Cache Poisoning: Denial of Service Attack and Mitigation
# Shortcuts for the most common laboratory commands.
# =============================================================================

SHELL := /bin/bash
MODE ?= vulnerable

.PHONY: help up up-vulnerable up-secure switch down reset-cache logs ps health \
        test test-vulnerable test-secure test-expiry demo poc-a poc-b diff clean

help:
	@echo "Web Cache Poisoning laboratory"
	@echo ""
	@echo "  make up               deploy the vulnerable environment (default)"
	@echo "  make up-vulnerable    deploy the vulnerable environment"
	@echo "  make up-secure        deploy the secure environment"
	@echo "  make switch MODE=...  switch between vulnerable and secure"
	@echo "  make down             stop and remove the containers"
	@echo "  make reset-cache      clear the Nginx cache"
	@echo "  make ps               show container status and health"
	@echo "  make health           check container health and public endpoints"
	@echo "  make logs             follow container logs"
	@echo "  make poc-a            run the Web Cache Poisoning cURL demonstration"
	@echo "  make poc-b            run the Cache-Poisoned DoS cURL demonstration"
	@echo "  make diff             show the Nginx vulnerable vs secure diff"
	@echo "  make test             run the complete automated test suite"
	@echo "  make test-vulnerable  run tests against the vulnerable environment"
	@echo "  make test-secure      run tests against the secure environment"
	@echo "  make test-expiry      run the short-TTL cache expiry test"
	@echo "  make demo             run the complete end-to-end demonstration"
	@echo "  make clean            stop the stack and remove project volumes"

up: up-vulnerable

up-vulnerable:
	./scripts/deploy.sh vulnerable

up-secure:
	./scripts/deploy.sh secure

switch:
	./scripts/switch-env.sh $(MODE)

down:
	./scripts/stop.sh

reset-cache:
	./scripts/reset-cache.sh

logs:
	docker compose logs -f --tail=100

ps:
	docker compose ps

health:
	./scripts/healthcheck.sh

test:
	./scripts/run-tests.sh

test-vulnerable:
	./scripts/run-tests.sh vulnerable

test-secure:
	./scripts/run-tests.sh secure

test-expiry:
	./scripts/run-expiry-test.sh

demo:
	./scripts/demo.sh

poc-a:
	./scripts/poc_scenario_a.sh

poc-b:
	./scripts/poc_scenario_b.sh

diff:
	./scripts/diff-configs.sh

clean:
	./scripts/stop.sh --volumes
