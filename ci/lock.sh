# The search line. Only one film searches the free sites at a time, because they share one speed limit. Every search on GitHub waits here by itself.
# lock.sh take | free      The branch "search-line" says who is searching. Git itself makes sure that only one can take it.
R="https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}"; B=search-line; ME="${GITHUB_RUN_ID}"
D=$(mktemp -d); cd "$D"; git init -q .; git config user.name studio; git config user.email studio@users.noreply.github.com
now() { git fetch -q --depth 1 "$R" "$B" 2>/dev/null && { OLD=$(git rev-parse FETCH_HEAD); WHO=$(git log -1 --format=%s FETCH_HEAD); } || { OLD=""; WHO=free; }; }
put() { C=$(git commit-tree "$(git mktree </dev/null)" -m "$1"); git push -q "$R" "$C:refs/heads/$B" --force-with-lease="refs/heads/$B:$OLD" 2>/dev/null; }
if [ "$1" = free ]; then now; [ "$WHO" = "$ME" ] && put free; echo "search line: free"; exit 0; fi
for i in $(seq 1 310); do
  now
  [ "$WHO" = "$ME" ] && { echo "search line: mine"; exit 0; }
  if [ "$WHO" != free ]; then S=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$WHO" --jq .status 2>/dev/null); [ "$S" = completed ] && WHO=free; fi
  if [ "$WHO" = free ] && put "$ME"; then echo "search line: mine"; exit 0; fi
  [ $((i % 10)) = 1 ] && echo "$(date -u +%H:%M) another film is searching (run $WHO), waiting"
  sleep 60
done
echo "STOPPED: the search line was busy for five hours. Start this film again later."; exit 1
