# Three Mile Island film

- **Paused by the owner on January 2, 2027, 3:00 AM in Pakistan.** Nobody checks pictures or builds this film again until the owner says so. Claude Duet is changing the studio so that Gemini checks the pictures on GitHub.

## Done
- Script, sources, voice (Vincent), sounds, report pages, thumbnails, titles, description, captions.
- First full build (January 2, 1:18 AM, 38:26 long, OLD music: do not upload it). All 17 check sheets were looked at and about 115 pictures corrected.
- 25 more pictures corrected through `swap.txt`, among them one with swastika armbands (`dunn.1.5`).
- New music, only from the YouTube Audio Library (`content/music.json`).
- The last build was started on January 2, 2:58 AM (commit 6360a19) with the new music and all corrections. The picture choice finished, and the film was still being built when this was written. It ends as a private draft under Releases.

## Left
1. Look at the newest report `report-008-three-mile-island-film`: `report.md`, `spots.jpg`, the check sheets. **Nobody has seen this film with the 115 + 25 new pictures yet.** Make sure `dunn.1.5` no longer shows swastikas.
2. Check `log.txt`: "music: from the private draft", about -14 LUFS. Check that MUSIC in `youtube.txt` names only the YouTube Audio Library.
3. The report of the first build names small jumps in the voice (parts that start at 4:41, 9:18, 13:48, 17:40, 21:13, 25:39, 29:34). Listen once. Not corrected.
4. Upload as Private first, and wait for YouTube's check.

---

## Older notes (December, before the film was built)

Read `CLAUDE.md` in the main folder first. Change this file when you finish a step.

## Finished
- **Script.** `film.txt`, 5,922 words, 32,700 letters, about 42 to 45 minutes. The spoken words are final. Every fact is in `sources.md`.
- **Emotion.** 60 marks `[e: ...]`, only on the big moments. No sadness.
- **Picture plan.** About 440 pictures, written in `film.txt` right where they belong. 40 real photos have a free licence and an address in `media.json`.
- Drafts of `about.json` (titles, description, chapters), `thumbs.json`, `music.json`.

## The plan for the pictures, act by act
| Scenes | What the viewer sees |
| --- | --- |
| open | The control room, one red light, a hand writing a letter. Dark, close, slow |
| island, april, letter, dashboard | The real island and towns, a kettle for the reactor, then paper and pen. The real letter on the screen |
| ohio, dunn, light, soda, inspector | Maps, the real Ohio plant, pressure cooker, soda bottle, typewriters, a telephone, a soda machine |
| night, four, solid, hundred | Night, pipes, gauges, alarm lights, fast cuts. Slower when the last pumps stop |
| alone, mehler, core | One pair of hands turning a shaft. A valve closing. Red light, masks |
| town, lynchburg, friday, bubble | Real photos of April 1979: signs, press, helicopter, fallout sign, the President in the control room |
| blame, report, camera | Microphones, boxes of paper, report pages. Then the real pictures from inside the reactor, almost silent |
| health, guilty, changed, last | Real rally photos, charts, court. The simulator of today. Then the letter again and the dark |

## Pictures still to make or find
1. Pages of public reports, as pictures. `letter` = page 221 of the utility staff report (PDF page 228). `dunnmemo` = page 224 (PDF page 231). `K11` = page 11 of the Kemeny report (PDF page 23).
2. `ql0` to `ql3` = pictures from the camera in the reactor, July 21, 1982, in GEND-030, Volume I (Department of Energy report). Look for the best photo pages.
3. Stock (`[s: ...]`) and archive film (`[old: ...]`). Good public-domain films at archive.org: AtomicPo1958, AtomicPo1958_2, isforAto1953, FirstPri1957, radiation_safety_1, gov.dod.dimoc.25027, 306-6773.

## Be careful with licences
- **Do not use these photos from the Kemeny report**, even where Wikimedia calls them public domain. Its credit page says: Wide World Photos, pages 100, 115, 118, 125, 130, 133, 137, 147, 148, 152; United Press International, 141 and 159; Metropolitan Edison, 102, 104, 105, 112, 117, 160; the cover is by Bill Pierce. Page 128 (the control room) is Department of Energy and fine.
- PBS, television news and the utility's own cleanup video are not free.
- `studio/pack.py` writes "REAL FILM AND PHOTOS: NASA, public domain" into every description. For this film it must say National Archives, Nuclear Regulatory Commission and Department of Energy.
- Never show a stock person as if they were a named real person. Names here go with objects, hands, maps or the real papers.

## Facts that sources tell in two ways
- Block valve closed at 6:22 (Kemeny) or 6:18 (Rogovin). Inspector's meeting on March 21 or 22. "Explosion" or "burn" at 1:50 PM. The film uses words that fit both, or the first report.

## Next, when it is this film's turn
Pictures and sounds, then the voice (Vincent), then the build, then every check sheet, then a private draft. Nothing goes to YouTube.
