.PHONY: chat-dev

chat-dev:
	git switch main
	git pull --ff-only origin main
	cd chat && npm run dev
