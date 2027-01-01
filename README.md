# Page 157 studio

Makes documentary films about American disasters that someone could have stopped. Claude writes and directs. GitHub does the heavy work for free. You press upload.

## Set it up once (about 10 minutes)

1. **GitHub.** Sign up at github.com. On this page press **Fork**. In your copy open the **Actions** tab and press the green button that allows it to run. Keep it public: then the running time is free.
2. **Claude.** Connect GitHub in Claude and give it your copy. It reads `CLAUDE.md` by itself, and that file holds everything it must know: how a story is told, how a picture is chosen, how the film is built and checked. This works best with a paid Claude plan.
3. **Free keys (worth it).** In your repository: **Settings > Secrets and variables > Actions > New repository secret**.
   - `PIXABAY_API_KEY` from pixabay.com/api/docs, `PEXELS_API_KEY` from pexels.com/api. Much more footage to choose from, and sharper.
   - `GEMINI_API_KEY` from aistudio.google.com. Do not turn on billing.

4. **Test it.** Say to Claude: "Run the setup check." It writes `["check"]` and `000-check` into `ci/go.txt`. After about 3 minutes a 24-second film waits under **Releases**.

## Make a film

Say to Claude: **"Make the next film."** It picks the story, proves every fact, writes the script, finds the pictures and sounds, builds the film on GitHub and checks it. You do three things:

1. **Read the script** before the voice is recorded. Every fact has its link in `sources.md`.
2. **Voice.** Record it yourself (best), or let Claude use the free Google voice.
3. **Watch the film once,** then upload it with the title, description, captions and thumbnails that come with it.

## What each part does

| Part | What it is |
|---|---|
| `content/topics.md` | The next films, best first |
| `content/episodes/003-dont-launch/film.txt` | A finished script. The pictures, texts and sounds are written inside the sentences |
| `studio/scout.py`, `studio/archive.py`, `studio/soundbank.py` | Find stock clips, old public-domain films and sounds, then look at and listen to every one |
| `studio/look.py` | The look: old-TV reconstructions, clear real footage, photo cards, documents, maps, 17 moves between pictures |
| `studio/sound.py` | Voice, places, effects and music. No sound comes back within two minutes |
| `ci/go.txt` | Tells GitHub what to do. Line 1: the jobs. Line 2: the episode folder |

## Rules that keep the channel alive

- One strong film a week. YouTube removes ads from channels that mass-produce.
- Never use clips from other creators, TV or movies. Cropping or mirroring does not stop Content ID.
- Never publish a script you have not read.
- Copy the whole `youtube.txt` into the description: it holds the credits.
- Upload as Private first. Wait for YouTube's check, then publish.

## Made with

Mixkit footage and sounds, public-domain films from the Prelinger Archives, NASA film and photos (public domain), music from the YouTube Audio Library (films before January 2027: Kevin MacLeod and Scott Buckley, CC BY 4.0, both registered with Content ID), wyzowl/sfx-kit (CC0), Depth Anything V2 Small (Apache 2.0), CLIP and CLAP (open models that look and listen), fonts under the OFL, FFmpeg.
