set -e
sudo apt-get install -y -qq ffmpeg >/dev/null
S=https://www.scottbuckley.com.au/library/wp-content/uploads
UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36'
get() { for i in 1 2 3; do curl -sSL -A "$UA" -e https://www.scottbuckley.com.au/library/ -o /tmp/m.mp3 -w '%{http_code} %{size_download}\n' "$4"; ffmpeg -v error -y -ss $2 -t $3 -i /tmp/m.mp3 -c:a libvorbis -q:a 6 out/m_$1.ogg && break; head -c 200 /tmp/m.mp3; sleep 8; done; echo $1; }
get elegy 60 40 $S/2019/07/sb_monomyth_6_thespacesbetween.mp3
get investigation2 60 60 $S/2024/05/Echoes.mp3
get sorrow 40 50 $S/2019/07/sb_monomyth_12_therestoration.mp3
get hope 118 80 $S/2021/01/sb_thistooshallpass.mp3
get last 100 34 $S/2026/05/Unraveling.mp3
