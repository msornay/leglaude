IMAGE := leglaude-test

.PHONY: test lint deploy docker-build

docker-build:
	docker build -t $(IMAGE) .

test: docker-build lint
	docker run --rm $(IMAGE) python3 test_leglaude.py -v

lint: docker-build
	docker run --rm $(IMAGE) ruff check leglaude.py test_leglaude.py

deploy:
	@echo "Symlink into PATH:"
	@echo "  ln -sf $$(pwd)/leglaude.py ~/bin/leglaude"
