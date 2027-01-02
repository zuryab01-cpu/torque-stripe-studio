# The numbered choices of a film: from the last choice or from the last finished film, whichever is newer. choices.sh FILE
B=0; for w in choice film; do
  git fetch -q --depth 1 origin "report-$EPISODE-$w" 2>/dev/null || continue
  T=$(git log -1 --format=%ct FETCH_HEAD); [ "$T" -gt "$B" ] && git show FETCH_HEAD:choices.json > /tmp/choices 2>/dev/null && [ -s /tmp/choices ] && { cp /tmp/choices "$1"; B=$T; echo "choices: from the last $w"; }
done; true
