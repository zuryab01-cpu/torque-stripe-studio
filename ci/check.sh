for k in PIXABAY_API_KEY PEXELS_API_KEY GEMINI_API_KEY; do [ -n "${!k}" ] && echo "$k: found" || echo "$k: not set (optional)"; done
set -e
pip install -q -r requirements.txt
python -c "from studio import film, look, sound, scout, archive, soundbank, thumb, pack; print('studio: ready')"
