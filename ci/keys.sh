# Says which of the free sites answer. It never prints a key.
set -e
pip install -q requests numpy
python -m studio.scout keys
