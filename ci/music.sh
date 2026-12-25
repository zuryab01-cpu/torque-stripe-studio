set -e
pip install -q torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install -q "transformers<5" librosa pillow requests numpy soundfile
sudo apt-get install -y -qq ffmpeg >/dev/null
python -u ci/music_scout.py
