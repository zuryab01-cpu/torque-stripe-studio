# Puts the folder out/ on its own branch, where anybody can look at it. report.sh NAME
cd out && rm -rf .git && date > done.txt && git init -q -b r && git config user.name studio && git config user.email studio@users.noreply.github.com && git add -A && git commit -qm "$1 $GITHUB_RUN_ID" && git push -qf "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}" "r:report-${1//\//-}"
