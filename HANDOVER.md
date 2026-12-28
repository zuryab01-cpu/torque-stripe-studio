# How to run this studio

You write a script. GitHub makes the film. You watch it and correct the few spots it names.

## Set it up once (about 20 minutes)

1. **Make your own copy.** Sign in to GitHub, open this page, press **Fork**. In your copy open the **Actions** tab and allow workflows.
2. **Get two or three free keys.** Each site asks for a free account of your own.
   - Pixabay: pixabay.com/api/docs (video clips)
   - Pexels: pexels.com/api (more video clips)
   - Gemini: aistudio.google.com (the second pair of eyes that checks every picture)
3. **Save the keys.** In your copy: **Settings > Secrets and variables > Actions > New repository secret**. The names must be exactly `PIXABAY_API_KEY`, `PEXELS_API_KEY` and `GEMINI_API_KEY`.
4. **Change the channel name** in `config.json` (`channel` and `line`), and `callback_url` to the address of your copy.

Never write a key into a file. Everything in the files can be read by anybody.

## Make a film

1. Make a folder in `content/episodes`, for example `012-my-film`, with two files.
   - `film.txt`: the script. Copy the form of `000-auto/film.txt`.
   - `sources.md`: every fact with its link.
2. Compare every fact with its source. This is the one thing the studio never does for you.
3. Put these lines at the top of `film.txt` and save:

```
status: ready
checked: YOUR NAME, DATE
```

GitHub starts by itself. It finds and chooses the pictures and sounds, takes the voice, builds the film, looks at it once more, and puts it under **Releases** as a draft that only you can see.

## How pictures are asked for

Write the picture in front of the words it belongs to.

- `[s: hand on telephone | office phone]` a stock clip. The words after the line are a second try.
- `[r: Coast Guard helicopter rescue at sea]` a real, free photo or film. Stock only when there is none.
- `[r: name Rick Husband | astronaut helmet]` a photo of that person. It is used only when its own caption names the person.
- `[x: door slam]` a sound.

If you know good official films, write them into `find.txt` in the same folder: `film-id: NAME-ON-ARCHIVE.ORG`, or `film-url: https://... | who made it, year | what it shows`.

## The voice

The films use one voice, recorded in Voice Studio by hand. The studio never puts another voice in its place.

1. The first run stops at the voice and lists the recordings it needs. Their texts are in the film's folder under `record`.
2. Record each text exactly as it is and name the file like the text, without the number in front (`03-rocha-1a2b3c.txt` becomes `rocha-1a2b3c.mp3`).
3. Open **Releases**, open the draft `012-my-film-voice` (make it if it is not there: a draft with exactly that tag), and drop the files in.
4. Write `012-my-film film` into `ci/auto.txt` and save. The pictures are kept, so only the film is built.

**By API, later:** in `config.json` under `voice_api` set `on` to `true`, fill in `voice_id`, and correct `balance` (credits and date). Save the key as the secret `VOICE_API_KEY`. Test it first: **Actions > Voice check > Run workflow**. Each film has a limit of credits (`limit`), a part that is recorded is never paid for twice, and `floor` credits always stay untouched.

`voice: free` is only for tests.

## The last check

Open the draft under **Releases**. Its text lists the few spots to look at, with their time in the film, and `spots.jpg` shows them. To change a picture, write into `swap.txt` in the film's folder and save:

```
open.2.1: 3
rocha.1.4: old wooden door
```

The first line takes picture 3 from the choice sheets (branch `report-012-my-film-choice`). The second searches for something else. The film is then built again.

Watch the whole film once before it goes anywhere. The studio never uploads to YouTube.

## When something stops

Open **Actions** and the red run. The reason stands in plain words on its page. The most common ones:

- *no line "status: ready"* or *Nobody has signed the facts*: see "Make a film", steps 2 and 3.
- *recordings are not in the private draft yet*: see "The voice".
- *is on hold*: the film stands in `ci/hold.txt`. Take its line out and start it again.
- *the search line was busy*: another film was searching for five hours. Press **Re-run jobs**.

Two or three long films a day fit into the free limits. Only one film searches at a time. The others wait by themselves.
