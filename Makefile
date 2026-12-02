.PHONY: chat-dev
GIT ?= git
NPM ?= npm

chat-dev:
	$(GIT) switch main
	$(GIT) pull --ff-only origin main
	cd chat && $(NPM) run dev
