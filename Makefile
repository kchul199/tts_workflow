install:
	pip install -r requirements.txt

test:
	python3 -m unittest tests/test_modern.py

train:
	python3 -m src.train

preprocess:
	python3 -m src.preprocess --wav_dir data/wavs --out_dir data/tokens

infer:
	python3 -m src.infer

serve:
	python3 -m src.serve

evaluate:
	python3 -m src.evaluate --model_path $(MODEL)

deploy:
	chmod +x deploy.sh
	./deploy.sh $(MODEL)

clean:
	rm -rf __pycache__ src/__pycache__ tests/__pycache__
	rm -rf checkpoints
	rm -f *.wav
