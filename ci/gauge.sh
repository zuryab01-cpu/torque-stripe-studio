# Draws the film of the pressure gauges (studio/gauge.py) and keeps it in the repository, as content/episodes/EPISODE/own/gauge.mp4
set -e
sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null 2>&1; pip install -q pillow
E=content/episodes/$EPISODE/own; mkdir -p "$E"
python -m studio.gauge out/gauge.jpg 1.5 9 16 24 36 46 58 66 76 92 104 116 121
python -m studio.gauge "$E/gauge.mp4"
bash ci/save.sh "$EPISODE: the pressure gauges, our own drawing" "$E/gauge.mp4"
echo "gauge: ready"
