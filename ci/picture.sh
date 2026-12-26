set -e
. ci/setup.sh
E=content/episodes/${EPISODE:-003-dont-launch}
if [ -s "$E/span.txt" ]; then export SPAN=$(cat "$E/span.txt"); fi
python -u -m studio.film picture "$E"
split -b 45m "work/$(basename "$E")/picture.mp4" out/picture.part-
