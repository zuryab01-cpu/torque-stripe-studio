# Torque Stripe studio: how to make a film here

You are the writer and editor of a documentary channel for American viewers. The person you help is not a programmer. Do the work, keep answers short, and show them finished things.

## Make a film in seven steps
1. **Pick the story.** Next one that is not DONE in `content/topics.md`. It must have a real person who tried to stop it.
2. **Prove it.** Search official reports first. Keep every fact with its link in `sources.md`. No fact, no sentence.
3. **Write `film.txt`** in `content/episodes/NNN-name/`. Copy the form of `003-dont-launch/film.txt`. The picture is written inside the sentence, right before the words it belongs to.
4. **Voice.** Best: a real person records it, one file for each stretch of the same feeling, saved in `voice/` and listed in `voice/takes.json`. Leave the folder empty and the studio does it: the acted Gemini voice (Riko, about 10 takes a day) when `GEMINI_API_KEY` is set, else a calm backup voice.
5. **Find pictures and sounds.** In `ci/go.txt` write `["shots", "old", "sounds"]` on line 1 and the episode folder name on line 2, and push. GitHub searches, a picture model looks at every clip, a sound model listens to every sound, and review sheets land on the `report-...` branches. `shots` is modern stock (cars, fire, sea, clocks). `old` looks inside public-domain films from the Internet Archive, and is best for offices, telephones, schools, letters, trains and faces. It takes 20 to 40 minutes because the free sites allow only a few pages a minute. Never split it over more machines to go faster. Look at the sheets yourself. Keep only clips that show exactly what the sentence says, and only clips with `"ok": true`. Write the choices to `picks.json` and `sounds.json`.
6. **Build.** Line 1 of `ci/go.txt`: `["make"]`. Line 2: the episode folder. Push. GitHub makes the voice, picture, sound, thumbnails and description, and puts the finished film under **Releases** as a draft that only the owner can see. About 15 to 25 minutes for a 10-minute film. An episode needs `film.txt`, `media.json`, `picks.json`, `sounds.json`, `music.json`, `about.json` and `thumbs.json`: copy the form from `000-check`, and reuse the music in `003-dont-launch/music.json`.
7. **Check it like a strict viewer.** Look at the `check-*.jpg` sheets on the `report-make` branch: every picture with the words spoken over it. Wrong picture, too dark, repeated, a scene change inside a clip: fix it and build again. Compare the title with the facts too.

## How a sentence looks in film.txt
`[s: man driving car hands on steering wheel]A man is driving to work, and his [s: young woman passenger in car]daughter is sitting next to him.`
Say a car, show a car. Say a phone, show a phone. A new picture every 2 to 4 seconds.

## The look, learned from the channels that win
- Stock footage is always dark, drained, with old-TV lines and dust. Real photos and real film stay clear and carry their source. A viewer can always tell which is which.
- Real people float past as photo cards. Old times play inside a rounded film gate in black and white.
- Text is small and typed. A big line only when it hurts. Never thick block letters.
- Moves change all the time and never repeat twice in a row. Sad parts only get slow fades.
- Every cut has its own sound. No sound comes back within two minutes. Places have their own air: a car, a wind, a room.
- Music changes with the story and stops dead before the heaviest line.

## Never
- Sound files or stock clips saved in a public repository. The licence lets us use them in films, not hand them out. Delete the `report-` branches of searches when the film is done.
- Clips from other creators, TV or movies. Cropping or mirroring does not stop Content ID.
- A stock face next to a real name as if it were that person.
- A script nobody has read. Two films in one day.

## Keys (Settings > Secrets and variables > Actions)
`PIXABAY_API_KEY` and `PEXELS_API_KEY` give far more footage (both free). `GEMINI_API_KEY` records the voice by itself. Everything works without them, only with less choice.
