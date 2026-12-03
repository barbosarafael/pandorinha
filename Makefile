.PHONY: chat-dev
GIT ?= git
NPM ?= npm

chat-dev:
	$(GIT) switch main
	$(GIT) pull --ff-only origin main
	cd chat && $(NPM) run dev

.PHONY: debug
debug:
	@test -n "$(ID)" || { echo "Informe o ID: make debug ID=<id>" >&2; exit 1; }
	@dir="$$HOME/.local/state/pandorinha/e08/$(ID)"; \
	for f in "$$dir"/tentativa-*.json "$$dir"/resultado.json; do \
		[ -f "$$f" ] || continue; \
		echo "=== $$(basename "$$f") ==="; \
		cat "$$f"; \
		echo; \
	done
