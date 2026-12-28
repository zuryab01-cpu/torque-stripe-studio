# One of the four searches of the autopilot: real, old, stock, sounds
set -e
sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null 2>&1
if [ "$1" = sounds ]; then pip install -q torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu; pip install -q "transformers<5" librosa pillow requests numpy soundfile
else pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cpu; pip install -q open_clip_torch pillow requests numpy; fi
export KEYED=few  # Pixabay and Pexels first; the slow site is asked in the background
[ -n "$PIXABAY_API_KEY$PEXELS_API_KEY" ] || unset KEYED
python -u -W ignore -m studio.auto find "content/episodes/$EPISODE" found "$1"
rm -rf found/s
