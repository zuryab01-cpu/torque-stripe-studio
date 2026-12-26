set -e
sudo apt-get install -y -qq ffmpeg >/dev/null
K=https://incompetech.com/music/royalty-free/mp3-royaltyfree
S=https://www.scottbuckley.com.au/library/wp-content/uploads
get() { curl -sSL -A 'Mozilla/5.0' -o /tmp/m.mp3 "$4"; ffmpeg -v error -y -ss $2 -t $3 -i /tmp/m.mp3 -c:a libvorbis -q:a 6 out/m_$1.ogg; echo $1; }
get mystery 0 60 $K/Decisions.mp3
get investigation 45 110 $K/Interloper.mp3
get pressure 10 70 $K/Crypto.mp3
get pressure2 45 80 $K/Echoes%20of%20Time%20v2.mp3
get cold 0 72 $K/Deep%20Noise.mp3
get elegy 60 40 $S/2019/07/sb_monomyth_6_thespacesbetween.mp3
get investigation2 60 60 $S/2024/05/Echoes.mp3
get sorrow 40 50 $S/2019/07/sb_monomyth_12_therestoration.mp3
get hope 118 80 $S/2021/01/sb_thistooshallpass.mp3
get last 100 34 $S/2026/05/Unraveling.mp3
