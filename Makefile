.PHONY: install run test lint clean

install:
	python -m venv .venv && .venv\\Scripts\\activate && pip install -r requirements.txt

run:
	python run.py "Analyze ROAS drop"

test:
	pytest -q

lint:
	python -m compileall src

clean:
	rm -rf __pycache__ .pytest_cache