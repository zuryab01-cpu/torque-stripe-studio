UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36'
t() { curl -sSL -m 40 -A "$UA" -o /tmp/x -w "%{http_code} %{size_download} %{time_total}s $1\n" "$1"; }
for q in driving-car typewriter old-man-window telephone businessman-dark; do t https://mixkit.co/free-stock-video/discover/$q/; grep -o 'href="/free-stock-video/[a-z0-9-]*-[0-9]*/"' /tmp/x | sort -u | wc -l; done
t https://assets.mixkit.co/videos/45312/45312-360.mp4
t https://assets.mixkit.co/videos/45312/45312-1080.mp4
t https://assets.mixkit.co/videos/45312/45312-720.mp4
t 'https://api.openverse.org/v1/audio/?q=typewriter&license=cc0,by&page_size=20&source=freesound'; head -c 300 /tmp/x
t 'https://www.pexels.com/search/videos/driving%20car/'
t 'https://pixabay.com/videos/search/driving%20car/'
t 'https://coverr.co/s?q=driving'
t 'https://www.videezy.com/free-video/driving'
t 'https://freesound.org/search/?q=typewriter'
