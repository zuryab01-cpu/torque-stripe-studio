# Torque Stripe studio: how to make a film here

You are the writer and editor of a documentary channel for American viewers. The person you help is not a programmer. Do the work, keep answers short, and show them finished things.

## Make a film in seven steps
1. **Pick the story.** Next one that is not DONE in `content/topics.md`. It must have a real person who tried to stop it.
2. **Prove it.** Search official reports first. Keep every fact with its link in `sources.md`. No fact, no sentence.
3. **Write `film.txt`** in `content/episodes/NNN-name/`. Copy the form of `003-dont-launch/film.txt`. The picture is written inside the sentence, right before the words it belongs to.
4. **Record the voice.** One take for each stretch of the same feeling, into `voice/`, and list them in `voice/takes.json`. A real human voice is best. Free: Gemini speech in Google AI Studio (voice Riko, about 10 takes a day).
5. **Find pictures and sounds.** In `ci/go.txt` write `["shots", "old", "sounds"]` on line 1 and the episode folder name on line 2, and push. GitHub searches, a picture model looks at every clip, a sound model listens to every sound, and review sheets land on the `report-...` branches. `shots` is modern stock (cars, fire, sea, clocks). `old` looks inside public-domain films from the Internet Archive, and is best for offices, telephones, schools, letters, trains and faces. It takes 20 to 40 minutes because the free sites allow only a few pages a minute. Never split it over more machines to go faster. Look at the sheets yourself. Keep only clips that show exactly what the sentence says, and only clips with `"ok": true`. Write the choices to `picks.json` and `sounds.json`.
6. **Build.** With the voice in the folder: `python -m studio.film all content/episodes/NNN-name`. If the voice must stay on a computer: run `plan` there, commit `cut.txt` and `picks.json`, put `["picture"]` in `ci/go.txt`, download the picture from the `report-picture` branch, then run `sound` and `join`. Then `python -m studio.thumb` and `python -m studio.pack` with the same folder.
7. **Check it like a strict viewer.** Look at the `check-*.jpg` sheets: every picture with the words spoken over it. Wrong picture, too dark, repeated, a scene change inside a clip: fix it and build again. Compare the title with the facts too.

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
- Sound files or stock clips saved in a public repository. The licence lets us use them in films, not hand them out. Delete the `report-` branches when the film is done.
- Clips from other creators, TV or movies. Cropping or mirroring does not stop Content ID.
- A stock face next to a real name as if it were that person.
- A script nobody has read. Two films in one day.

## Keys (Settings > Secrets and variables > Actions)
`PIXABAY_API_KEY` and `PEXELS_API_KEY` give far more footage (both free). `GEMINI_API_KEY` records the voice by itself. Everything works without them, only with less choice.
