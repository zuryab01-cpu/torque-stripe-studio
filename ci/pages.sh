# Pages of official reports as pictures. "pages" reads pages.txt in the film's folder (see studio/pages.py). Lines that start with crop are kept in the repository, under real/.
set -e
pip install -q pymupdf pillow requests
E=content/episodes/$EPISODE
python -u -m studio.pages "$E" out
if grep -q '^crop' "$E/pages.txt"; then bash ci/save.sh "$EPISODE: pictures from the official reports" "$E/media.json" "$E"/real/*.jpg; fi
echo "pages: ready"
