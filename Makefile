PY ?= python

.PHONY: install test demo eval app fixtures compare

install:
	$(PY) -m pip install -r requirements.txt

test:
	$(PY) -m pytest

demo:
	bash scripts/demo.sh

eval:
	$(PY) -m eval.run_eval

fixtures:
	$(PY) -m eval.generate_fixtures --scales 5 20

compare:
	$(PY) -m playtestanalyzer compare --preset strategy
	$(PY) -m playtestanalyzer compare --preset minecraft

app:
	streamlit run app.py
