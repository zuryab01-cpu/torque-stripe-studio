# Shows a free film from archive.org as numbered little pictures, so that somebody can write [f: KEY@SECOND]. "peek STEP" reads the items in peek.txt of the film's folder (or ci/peek.txt), one in each line, and takes one picture every STEP seconds. A line may have its own step and a file ending: ITEM 3 .webm
sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg jq fonts-dejavu-core >/dev/null 2>&1
P=content/episodes/$EPISODE/peek.txt; [ -f "$P" ] || P=ci/peek.txt
one() {
  I=$1; S=${2:-5}; X=${3:-}; T=$(echo "$I" | tr -c 'A-Za-z0-9\n' _ | cut -c1-40)
  N=$(curl -sfL "https://archive.org/metadata/$I" | jq -r --arg x "$X" '[.files[] | select(.name | test("\\.(mp4|m4v|mov|mpg|mpeg|ogv|webm|mkv)$"; "i")) | select($x == "" or (.name | endswith($x)))] | sort_by(.size | tonumber) | .[-1].name // empty')
  [ -n "$N" ] || { echo "$I: no film"; return; }
  U="https://archive.org/download/$I/$(jq -rn --arg n "$N" '$n | split("/") | map(@uri) | join("/")')"
  curl -sfL --max-time 1500 "$U" -o "/tmp/$T.bin" || { echo "$I did not load"; return; }
  echo "$I: $U: $(ffprobe -v error -show_entries format=duration:stream=width,height -of csv=p=0 "/tmp/$T.bin" | tr '\n' ' ') one picture every $S s"
  ffmpeg -v error -nostdin -y -i "/tmp/$T.bin" -an -vf "fps=1/$S:round=up,scale=232:130:force_original_aspect_ratio=decrease,pad=236:134:(ow-iw)/2:(oh-ih)/2,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='%{eif\\:n*$S\\:d}':x=4:y=4:fontsize=20:fontcolor=yellow:box=1:boxcolor=black,tile=8x9" -frames:v 10 -q:v 5 "out/$T-%02d.jpg"; rm -f "/tmp/$T.bin"
}
export -f one
grep -v '^#' "$P" | grep . | while read -r I S X; do echo "$I ${S:-${1:-5}} $X"; done | sed 's/ *$//' | xargs -P 3 -L 1 bash -c 'one "$@"' _
echo "peek: ready"
