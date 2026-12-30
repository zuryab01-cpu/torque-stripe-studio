# One small picture for every second second of the newest private draft, with the time on it, so that a scene change inside a clip or a black place can be seen. Keeps no film.
sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null 2>&1
T=$(gh api "repos/$GITHUB_REPOSITORY/releases?per_page=60" --jq "[.[] | select(.draft and .name == \"$EPISODE\")] | sort_by(.created_at, .id) | last | .id"); echo "draft $T"
A=$(gh api "repos/$GITHUB_REPOSITORY/releases/$T" --jq '.assets[] | select(.name == "film.mp4") | .id')
curl -sfL -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/octet-stream" "https://api.github.com/repos/$GITHUB_REPOSITORY/releases/assets/$A" -o /tmp/film.mp4
ffmpeg -v error -nostdin -y -i /tmp/film.mp4 -an -vf "fps=1/2:round=down,scale=196:110,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='%{eif\:n*2\:d}':x=3:y=3:fontsize=15:fontcolor=yellow:box=1:boxcolor=black,tile=10x18" -q:v 4 "out/frames-%02d.jpg"
rm -f /tmp/film.mp4; ls out; echo "frames: ready"
