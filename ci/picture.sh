set -ex
pip install -q opencv-contrib-python-headless onnxruntime numpy scipy pillow soundfile requests
sudo apt-get install -y -qq ffmpeg >/dev/null 2>&1
G=https://raw.githubusercontent.com/google/fonts/main/ofl
mkdir -p assets/fonts engine/data
get() { curl -sSfgL --retry 3 "$1" -o "$2"; }
get "$G/jost/Jost%5Bwght%5D.ttf" assets/fonts/Jost.ttf
get "$G/playfairdisplay/PlayfairDisplay-Italic%5Bwght%5D.ttf" assets/fonts/PlayfairDisplay-Italic.ttf
get "$G/caveat/Caveat%5Bwght%5D.ttf" assets/fonts/Caveat.ttf
get "$G/courierprime/CourierPrime-Regular.ttf" assets/fonts/CourierPrime-Regular.ttf
get "$G/courierprime/CourierPrime-Bold.ttf" assets/fonts/CourierPrime-Bold.ttf
(cd /tmp && npm pack us-atlas@3.0.1 >/dev/null 2>&1 && tar xzf us-atlas-3.0.1.tgz) && cp /tmp/package/states-10m.json engine/data/us.json
E=content/episodes/${EPISODE:-003-dont-launch}
if [ -s "$E/span.txt" ]; then export SPAN=$(cat "$E/span.txt"); fi
nproc; date; python -u -m studio.film picture "$E"; date
F=work/$(basename "$E")/picture.mp4; ls -la "$F"; split -b 45m "$F" out/picture.part-
