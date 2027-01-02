# Page 157 studio: how to make a film here

The channel is called **Page 157** ("The page somebody should have read."). It used to be Torque Stripe, and the repository keeps that name.

You are the writer and editor of a documentary channel for American viewers. The person you help is not a programmer. Do the work, keep answers short, and show them finished things.

## The normal way since January 2, 2027: Claude writes, GitHub does the rest
The owner wants films made with as little Claude as possible. Claude does two things for a film: **the script with its checked facts**, and **one short look at the end**. Do nothing else by hand. Do not read review sheets, choose clips, rewatch the film, or wait for GitHub in the chat.

**1. Script.** Research, write `film.txt` and `sources.md`. Compare every fact with its source. Top of `film.txt`: `title:`, `topic:` (with the year), `voice: Gemini`, `people: Full Name, Full Name` (the real persons), and last `status: ready` and `checked: NAME, DATE`. Commit, and stop. Say that the film will be a private draft under Releases.

**What GitHub then does alone:** finds and chooses pictures and sounds, records the voice, lets the free Gemini look at every picture beside its words and replace what is wrong, draws the film, looks once more, and makes the private draft. When the free requests of a day are used up, it goes on the next day by itself (`ci/tomorrow.txt`).

**2. The short look.** Only two files, on the branch `report-EPISODE-film`: `report.md` and `spots.jpg` (one picture, at most 12 doubtful places, each with the picture of now and the numbered others). Answer with lines in `swap.txt`: `KEY: 3`, `KEY: 0` (leave it out) or `KEY: new words`. Saving it builds the film again. A place that is fine needs no line. Places that were named once are not named again. Then stop.

- Marks: `[s: ...]` stock, `[old: ...]` old film, `[r: ...]` real picture first, `[r: name Full Name | other words]` a photo whose caption proves the person. Write what a camera can see, and a second try after `|`.
- Marks filled by hand (`[p: ...]`, `[f: ...]`) and lines in `swap.txt` are never replaced by the machine. It only says when one looks wrong.
- Only pictures and sounds, without building: a line `EPISODE pictures` in `ci/auto.txt`. Build again: `EPISODE film`.
- The Gemini voice acts by the "feel" of each scene: hook, curious, tense, anger, dread, grief, hope, last. A complete small example is `content/episodes/000-short/film.txt`.
- The searches wait for each other by themselves (branch `search-line`).
- How it works: `studio/auto.py` (find, choose, last check), `studio/recheck.py` (the second check). `picks.json` holds the choices ("auto"), what was seen ("seen"), what stays doubtful ("doubts") and what the recheck did ("recheck").
- `HANDOVER.md` explains all this to a person who does not write code.

## Make a film by hand in seven steps (the old way, still works)
1. **Pick the story.** Next one that is not DONE in `content/topics.md`. It must have a real person who tried to stop it.
2. **Prove it.** Search official reports first. Keep every fact with its link in `sources.md`. No fact, no sentence.
3. **Write `film.txt`** in `content/episodes/NNN-name/`. Copy the form of `003-dont-launch/film.txt`. The picture is written inside the sentence, right before the words it belongs to.
4. **Voice.** New films use `voice: Gemini`: the acted voice (Riko), recorded on GitHub for nothing, about 10 takes a day. Films that were recorded by hand keep `voice: Vincent` (see "The Vincent voice"). `voice: free` is the flat backup voice, only for quick tests. The studio never puts another voice in the place of the one that is asked for.
5a. **Find the real pictures first.** Write searches into `find.txt` (see `004-columbia/find.txt`), run `["real"]`, look at the sheets on `report-EPISODE-real`, and copy the entries you use from `found.txt` into `media.json`. The yellow name is the key: `[p: KEY | in]`, `[f: KEY@SECOND]`. The number in the corner of each film picture is its second. Check that a photo shows this flight and these people before you name them. NASA material is free to use; for other films read `licence`.
5. **Find pictures and sounds.** In `ci/go.txt` write `["shots", "old", "sounds"]` on line 1 and the episode folder name on line 2, and push. GitHub searches, a picture model looks at every clip, a sound model listens to every sound, and review sheets land on the `report-EPISODE-...` branches. `shots` is modern stock (cars, fire, sea, clocks). `old` looks inside public-domain films from the Internet Archive, and is best for offices, telephones, schools, letters, trains and faces. It takes 20 to 40 minutes because the free sites allow only a few pages a minute. Never split it over more machines to go faster. Look at the sheets yourself. Keep only clips that show exactly what the sentence says, and only clips with `"ok": true`. Write the choices to `picks.json` and `sounds.json`.
6. **Build.** Line 1 of `ci/go.txt`: `["make"]`. Line 2: the episode folder. Push. GitHub makes the voice, picture, sound, thumbnails and description, and puts the finished film under **Releases** as a draft that only the owner can see. About 15 to 25 minutes for a 10-minute film. An episode needs `film.txt`, `media.json`, `picks.json`, `sounds.json`, `music.json`, `about.json` and `thumbs.json`: copy the form from `000-check`, and reuse the music in `003-dont-launch/music.json`.
7. **Check it like a strict viewer.** Look at the `check-*.jpg` sheets on the `report-EPISODE-make` branch: every picture with the words spoken over it. Wrong picture, too dark, repeated, a scene change inside a clip: fix it and build again. Compare the title with the facts too.

## How a sentence looks in film.txt
`[s: man driving car hands on steering wheel]A man is driving to work, and his [s: young woman passenger in car]daughter is sitting next to him.`
Say a car, show a car. Say a phone, show a phone. A new picture every 2 to 4 seconds.

## The Vincent voice (only for films that are recorded by hand)
- Emotion is written in the script, right before the words it colors: `[e: awe]And high above his head`. The viewer never sees it. It holds until the next one or the end of the paragraph, so put it only on the big moments, two to four in a scene.
- Feelings to use: awe, fear, determination, longing, relief, surprise, pride, anger, affection, whispering. **Never `sadness`**: the voice jumps to a much higher pitch. For grief use longing, or no mark and short sentences.
- `python -m studio.film script content/episodes/NNN-name` cuts the script into parts of two or three minutes. It writes `voice.json` (commit it) and one text for each part in `work/NNN-name/record/`. Paste a text into Voice Studio exactly as it is: the voice reads every extra word aloud.
- The name of a part carries a fingerprint of its text. Change a word and only that part must be recorded again. So finish the script first.
- The recordings go into the private draft release `NNN-name-voice`, never into the repository. If one is missing, the build stops and says which. It never puts another voice in its place.
- `["hear"]` checks every recording against the script. Read `log.txt` before you build.
- One letter costs about 1.2 credits: a film of 40 minutes about 37,000.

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
`PIXABAY_API_KEY` and `PEXELS_API_KEY` give far more footage (both free). A key saved under the other name works too: the studio looks at its shape. `["keys"]` says which sites answer, `["shots keyed"]` searches only those and is quick. `GEMINI_API_KEY` records the voice by itself. Everything works without them, only with less choice.

## Long films (20 to 45 minutes)
- Plan 130 to 140 spoken words for a minute: 40 minutes is about 5,400 words. Length must come from story, never from repeating. If the proven facts carry only 25 minutes, make 25 minutes.
- Think in acts of 6 to 8 minutes. Each act opens with a question, turns once, and ends on something the viewer must know next. Give a small answer every 2 to 3 minutes, and pay off the opening promise in the last act.
- Needs about 600 pictures. Never show one picture more than twice. Change what is on screen every 2 to 5 seconds, slower in the sad parts.
- **Music: only from the YouTube Audio Library** (YouTube Studio > Audio library, licence "YouTube Audio Library licence"). YouTube says it is the only music that never gets a Content ID claim. Never use Kevin MacLeod (incompetech.com), Scott Buckley, Pixabay or Mixkit music: free to use, but their tracks are registered with YouTube and the finished film gets a claim (this happened to Deepwater). The gate stops a film with any other music.
- New music under a film that is already finished: line 1 of `ci/go.txt` `["remix"]`, line 2 the episode, line 3 the date and time. Picture and voice stay exactly as they are. It takes about five minutes. Read `log.txt` on `report-EPISODE-remix` (the voice may not move, about -14 LUFS).
- The music files wait in the private draft release `music`, never in this public repository. In `music.json` each track is `{"title", "artist", "file": "name in the release", "at": start second, "from": "YouTube Audio Library", "credit": ""}`. Use at least 10 different pieces, changing with the story.
- Upload every film as Private or Unlisted first. Make it public only when YouTube's own check says there are no issues.
- The free Gemini voice allows about 10 takes a day, and a long film needs 8 or 9. If the limit stops it, finished takes are kept in the private draft `EPISODE-voice` and the film goes on the next day by itself.
- Build the opening first: copy the folder as `NNN-opening`, keep only the scenes `open`, `title` and `end` in its `film.txt`, run `["make"]`, look at it, fix the style, and only then build the whole film.

## Working without a terminal
- Reading: `https://raw.githubusercontent.com/OWNER/REPO/main/PATH`, or a clone.
- Writing: one commit with every file. If long text cannot be sent in one call, split it into several commits.
- Starting GitHub: change `ci/go.txt` last, in the same commit or after the others. If the content would be the same as before, add an empty line at the end, or nothing starts.
- Results: the branch `report-EPISODE-JOB`, for example `report-004-columbia-make`. Every film has its own branches, so several films can be built side by side. `log.txt` tells what happened. A job that is still running has no branch yet, or an older one: compare `done.txt`.
- Several people may work here at once. Change only your own episode folder and `ci/go.txt`, and fetch `main` right before you commit. Only one picture or sound search at a time for all films, because the free sites share one limit.
- Never put keys, passwords or private files into the repository. It is public.
