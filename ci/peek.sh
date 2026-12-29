# Shows a free film from archive.org as numbered little pictures, so that somebody can write [f: KEY@SECOND]. "peek STEP" reads the items in ci/peek.txt, one in each line, and takes one picture every STEP seconds.
sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg jq fonts-dejavu-core >/dev/null 2>&1
S=${1:-5}
grep -v '^#' ci/peek.txt | while read -r I; do [ -n "$I" ] || continue
  N=$(curl -sfL "https://archive.org/metadata/$I" | jq -r '[.files[] | select(.name | test("\\.(mp4|m4v|mov|mpg|mpeg|ogv|webm)$"; "i"))] | sort_by(.size | tonumber) | .[-1].name // empty')
  echo "$I: file: $N"; [ -n "$N" ] || continue
  U="https://archive.org/download/$I/$(jq -rn --arg n "$N" '$n | split("/") | map(@uri) | join("/")')"
  curl -sfL --max-time 1500 "$U" -o /tmp/f.bin || { echo "$I did not load"; continue; }
  echo "$I: $U"; ffprobe -v error -show_entries format=duration:stream=width,height -of csv=p=0 /tmp/f.bin
  ffmpeg -v error -nostdin -y -i /tmp/f.bin -vf "fps=1/$S:round=up,scale=232:130:force_original_aspect_ratio=decrease,pad=236:134:(ow-iw)/2:(oh-ih)/2,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='%{eif\\:n*$S\\:d}':x=4:y=4:fontsize=20:fontcolor=yellow:box=1:boxcolor=black,tile=8x9" -frames:v 6 -q:v 5 "out/$(echo "$I" | tr -c 'A-Za-z0-9\n' _)-%d.jpg"
done
echo "peek: ready"
