# Makes the sound of escaping gas out of plain noise, so that no file from anybody is needed: content/episodes/EPISODE/own/gas-hiss.mp3
set -e
sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg >/dev/null 2>&1
E=content/episodes/$EPISODE/own; mkdir -p "$E"
ffmpeg -v error -y -f lavfi -i "anoisesrc=d=9:c=white:r=48000:a=0.5:seed=4" -f lavfi -i "anoisesrc=d=9:c=pink:r=48000:a=0.5:seed=9" -filter_complex "[0]highpass=f=2600,lowpass=f=11000,tremolo=f=11:d=0.12[a];[1]highpass=f=300,lowpass=f=1500,volume=0.35[b];[a][b]amix=2:normalize=0,afade=t=in:d=0.7:curve=exp,afade=t=out:st=6:d=3,loudnorm=I=-18:TP=-2[o]" -map "[o]" -ac 2 -b:a 192k "$E/gas-hiss.mp3"
ffprobe -v error -show_entries format=duration,size -of csv=p=0 "$E/gas-hiss.mp3"
bash ci/save.sh "$EPISODE: the hiss of the gas, made from noise" "$E/gas-hiss.mp3"
echo "hiss: ready"
