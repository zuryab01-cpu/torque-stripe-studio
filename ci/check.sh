# Tests the whole studio with a small film. Look for "film: ready" at the end of log.txt.
for k in PIXABAY_API_KEY PEXELS_API_KEY GEMINI_API_KEY; do [ -n "${!k}" ] && echo "$k: found" || echo "$k: not set (optional)"; done
EPISODE=000-check bash ci/make.sh
