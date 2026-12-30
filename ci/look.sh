# Shows free official films as numbered little pictures, so that somebody can write [f: KEY@SECOND]. Reads "KEY ADDRESS" lines from look.txt in the film's folder. Keeps no film.
sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null 2>&1
one() {
  K=$1; U=$2; F=/tmp/$K.mp4
  curl -sfL --max-time 1500 "$U" -o "$F" || { echo "$K did not load"; return; }
  D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$F" | cut -d. -f1); W=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate -of csv=p=0 "$F")
  S=$(( D / 60 + 1 )); [ $S -lt 2 ] && S=2
  echo "$K $D s, $W, one picture every $S s"
  ffmpeg -v error -nostdin -y -i "$F" -an -vf "fps=1/$S:round=up,scale=196:110:force_original_aspect_ratio=decrease,pad=198:112:(ow-iw)/2:(oh-ih)/2,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='%{eif\\:n*$S\\:d}':x=3:y=3:fontsize=17:fontcolor=yellow:box=1:boxcolor=black,tile=10x7" -frames:v 1 -q:v 4 "out/$K.jpg"; rm -f "$F"
}
export -f one
grep -v '^#' "content/episodes/$EPISODE/look.txt" | grep . | xargs -P 3 -L 1 bash -c 'one $0 $1'
echo "look: ready"
