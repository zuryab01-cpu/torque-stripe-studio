# The last check of a finished film by machine: reads the newest private draft and lists silent places, black places, loudness and length. Keeps no film.
sudo apt-get install -y -qq ffmpeg >/dev/null 2>&1 || { sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg >/dev/null 2>&1; }
T=$(gh api "repos/$GITHUB_REPOSITORY/releases?per_page=60" --jq "[.[] | select(.draft and .name == \"$EPISODE\")] | sort_by(.created_at, .id) | last | .id"); echo "draft $T"
gh api "repos/$GITHUB_REPOSITORY/releases/$T" --jq '.created_at, (.assets[] | .name + "  " + (.size|tostring))'
A=$(gh api "repos/$GITHUB_REPOSITORY/releases/$T" --jq '.assets[] | select(.name == "film.mp4") | .id')
curl -sfL -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/octet-stream" "https://api.github.com/repos/$GITHUB_REPOSITORY/releases/assets/$A" -o /tmp/film.mp4
ffprobe -v error -show_entries format=duration,bit_rate:stream=codec_name,width,height,r_frame_rate,channels -of default=nw=1 /tmp/film.mp4
echo "== silent for more than 1.8 s"; ffmpeg -hide_banner -nostats -i /tmp/film.mp4 -vn -af silencedetect=n=-52dB:d=1.8 -f null - 2>&1 | grep -o "silence_end.*"
echo "== loudness"; ffmpeg -hide_banner -nostats -i /tmp/film.mp4 -vn -af ebur128=peak=true -f null - 2>&1 | grep -A14 "Summary" | grep "I:\|LRA:\|Peak:"
echo "== black for more than 2.5 s"; ffmpeg -hide_banner -nostats -i /tmp/film.mp4 -an -vf "fps=6,scale=320:-2,blackdetect=d=2.5:pic_th=0.985:pix_th=0.08" -f null - 2>&1 | grep -o "black_start.*"
