.PHONY: install data results test

install:
	python -m pip install -r requirements.txt

data:
	python scripts/download_data.py

results:
	python scripts/run_all.py

test:
	python -m pytest -q
