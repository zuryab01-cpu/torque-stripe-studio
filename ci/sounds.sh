set -e
pip install -q torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install -q "transformers<5" librosa pillow requests numpy soundfile
sudo apt-get install -y -qq ffmpeg >/dev/null 2>&1
python -u -W ignore -m studio.soundbank content/episodes/${EPISODE:-003-dont-launch} out
