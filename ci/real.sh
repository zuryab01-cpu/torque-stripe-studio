set -e
pip install -q requests pillow numpy
sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null 2>&1
python -u -m studio.nasa "content/episodes/$EPISODE" out
