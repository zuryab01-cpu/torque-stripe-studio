# Gets everything the studio needs: tools, fonts, the map, instruments and 320 free sounds. Safe to run again.
set -e
sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg fluidsynth fluid-soundfont-gm fonts-dejavu-core >/dev/null 2>&1
pip install -q -r requirements.txt
mkdir -p assets/fonts engine/data out
G=https://raw.githubusercontent.com/google/fonts/main/ofl
font() { [ -s "assets/fonts/$2" ] || curl -sSfgL --retry 3 "$G/$1" -o "assets/fonts/$2"; }
font jost/Jost%5Bwght%5D.ttf Jost.ttf
font playfairdisplay/PlayfairDisplay-Italic%5Bwght%5D.ttf PlayfairDisplay-Italic.ttf
font anton/Anton-Regular.ttf Anton.ttf
font caveat/Caveat%5Bwght%5D.ttf Caveat.ttf
font courierprime/CourierPrime-Regular.ttf CourierPrime-Regular.ttf
font courierprime/CourierPrime-Bold.ttf CourierPrime-Bold.ttf
[ -s engine/data/us.json ] || { (cd /tmp && npm pack us-atlas@3.0.1 >/dev/null 2>&1 && tar xzf us-atlas-3.0.1.tgz); cp /tmp/package/states-10m.json engine/data/us.json; }
[ -s assets/sfx/sounds.json ] || { rm -rf /tmp/kit; git clone -q --depth 1 https://github.com/wyzowl/sfx-kit /tmp/kit; mkdir -p assets/sfx; cp -r /tmp/kit/sounds /tmp/kit/sounds.json /tmp/kit/LICENSE assets/sfx/; }
echo "setup: ready"
