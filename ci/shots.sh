set -e
[ "$1" = keyed ] && export KEYED=1  # "shots keyed" asks only Pixabay and Pexels: quick
pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -q open_clip_torch pillow requests numpy
sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null 2>&1
python -u -m studio.scout content/episodes/${EPISODE:-003-dont-launch} out
