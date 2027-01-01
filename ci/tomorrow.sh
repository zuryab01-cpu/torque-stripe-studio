# A film that used up today's free requests goes on tomorrow. tomorrow.sh wait | done.  ci/tomorrow.txt: "EPISODE film N", N counts the days.
# The Autopilot looks into that list every day right after the free limits start again. After six days it gives up and says so.
git config user.name studio; git config user.email studio@users.noreply.github.com; F=ci/tomorrow.txt; B=${SAVE_TO:-main}
for i in 1 2 3 4 5; do
  git fetch -q origin "$B" && git show "origin/$B:$F" > /tmp/list 2>/dev/null || : > /tmp/list
  N=$(awk -v e="$EPISODE" '$1 == e {print $3}' /tmp/list); awk -v e="$EPISODE" '$1 != e' /tmp/list > /tmp/new
  if [ "$1" = wait ]; then
    if [ "${N:-0}" -ge 6 ]; then echo "STOPPED: $EPISODE waited six days for free requests. Look at the key GEMINI_API_KEY, then start the film again."; exit 1; fi
    echo "$EPISODE film $((${N:-0} + 1))" >> /tmp/new
  fi
  cmp -s /tmp/list /tmp/new && exit 0
  T=$(mktemp -d); git worktree add -q --detach "$T" "origin/$B" && cp /tmp/new "$T/$F" && git -C "$T" add $F && git -C "$T" commit -qm "$EPISODE: $([ "$1" = wait ] && echo "goes on tomorrow" || echo "no longer waiting") [skip ci]" && git -C "$T" push -q origin "HEAD:$B" && OK=1; git worktree remove --force "$T" 2>/dev/null
  [ -n "$OK" ] && { [ "$1" = wait ] && echo "WAITING: today's free Gemini requests are used up. $EPISODE goes on by itself tomorrow."; exit 0; }; sleep $((i * 6))
done
echo "could not write the waiting list"; exit 1
