#!/bin/sh
# usage: PAPERCUT_ROOT=<project> make.sh <reel_id>
# needs <project>/work/<id>/plain.mp4 + cut.json, <project>/paper/reels/<id>.py,
#       <project>/assets/sites/*.mp4|jpg, <project>/assets/photos/*.jpg, <project>/sfx/*.mp3
# writes <project>/paper/out/<id>/ (HyperFrames project) and <project>/final/<id>_paper.mp4
set -e
SK=$(cd "$(dirname "$0")/.." && pwd); R=${PAPERCUT_ROOT:-$PWD}; ID=$1; O=$R/paper/out/$ID
HF=${HYPERFRAMES_CLI:-$HOME/.claude/skills/hyperframes/scripts/plugin-cli.mjs}
mkdir -p $O/assets $R/final
cp -R $SK/template/package.json $SK/template/hyperframes.json $SK/template/meta.json $SK/template/compositions $O/
for d in sites photos; do rm -rf $O/assets/$d; cp -RL $R/assets/$d $O/assets/$d; done   # copy, never symlink (symlinks render blank)
rm -rf $O/assets/fonts; cp -R $SK/assets/fonts $O/assets/fonts
ffmpeg -v error -y -i $R/work/$ID/plain.mp4 -an -c:v copy $O/assets/speaker.mp4
ffmpeg -v error -y -i $R/work/$ID/plain.mp4 -vn -c:a aac -b:a 192k $O/assets/voice.m4a
PAPERCUT_ROOT=$R REEL=$ID python3 $SK/scripts/kit.py
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $R/work/$ID/plain.mp4)
PAPERCUT_ROOT=$R uv run -q --python 3.12 --with numpy python $SK/scripts/mixfx.py $O $DUR
cd $O && node $HF render --skill=hyperframes -o renders/raw.mp4 2>&1 | grep -E "MB|rror" || true
python3 $SK/scripts/master.py $O/renders/raw.mp4 $R/final/${ID}_paper.mp4
echo DONE $ID
