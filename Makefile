.PHONY: all analyze test verify

all: analyze test verify

analyze:
	python3 src/analyze.py

test:
	python3 -m unittest discover -s tests -v

verify:
	python3 src/verify.py

