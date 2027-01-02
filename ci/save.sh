# Saves the automatic choices in the repository. save.sh "message" file...
set -e
git config user.name studio; git config user.email studio@users.noreply.github.com
M=$1; shift; for f in "$@"; do [ -f "$f" ] && git add "$f"; done
git diff --cached --quiet && { echo "nothing new to save"; exit 0; }
git commit -qm "$M"
for i in 1 2 3 4 5 6; do git pull -q --rebase origin "${SAVE_TO:-main}" && git push -q origin "HEAD:${SAVE_TO:-main}" && { echo "saved"; exit 0; }; sleep $((i * 7)); done
echo "could not save the choices"; exit 1
