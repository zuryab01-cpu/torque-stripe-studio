# Decides which picture goes where
set -e
sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null 2>&1
pip install -q numpy requests pillow opencv-contrib-python-headless google-genai
mkdir -p found out
curl -sfL "https://raw.githubusercontent.com/$GITHUB_REPOSITORY/report-$EPISODE-choice/choices.json" -o found/before.json || rm -f found/before.json
[ -f found/before.json ] && cp found/before.json out/choices.json || true  # a run that is stopped here must not lose the list of choices
E=content/episodes/$EPISODE
python -u -m studio.auto choose "$E" found out
bash ci/save.sh "$EPISODE: pictures and sounds chosen by the autopilot" "$E/picks.json" "$E/media.json" "$E/sounds.json" "$E/music.json" "$E/about.json" "$E/thumbs.json"
