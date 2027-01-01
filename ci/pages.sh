# Pages of official reports as pictures. "pages" reads pages.txt in the film's folder (see studio/pages.py). Lines that start with crop, still, film or keep are kept (real/ and media.json).
set -e
pip install -q pymupdf pillow requests
command -v ffmpeg >/dev/null || { sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg >/dev/null 2>&1; }
E=content/episodes/$EPISODE
python -u -m studio.pages "$E" out
if grep -qE '^(crop|still|film|keep)' "$E/pages.txt"; then bash ci/save.sh "$EPISODE: pictures from the official reports" "$E/media.json" "$E"/real/*.jpg; fi
echo "pages: ready"
