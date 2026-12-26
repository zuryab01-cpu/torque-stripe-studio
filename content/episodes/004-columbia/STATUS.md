# Columbia film: where it stands (December 26, 2026)

Read `CLAUDE.md` in the main folder first. Change this file when you finish a step.

## Finished
- **Research.** The whole official report, and the people's own words. Every fact with its page or link is in `sources.md`.
- **Script.** `film.txt`, about 4,800 words, about 35 minutes. Checked line by line against the sources. Do not change spoken words without checking `sources.md`.
- **Music, description, thumbnails plan, sounds.** `music.json`, `about.json`, `thumbs.json`, `sounds.json`.
- **Pictures.** About 210 real NASA and accident board pictures (`media.json`) and about 180 stock clips, each chosen by eye (`picks.json`).
- **Voice.** The acted voice (Riko) is recorded for the final words and kept in the private release `004-columbia-voice`. The build uses it again for free. If you change a spoken word, that part must be recorded again.
- **Repairs in the studio.** A transition that stopped long films (`studio/look.py`), a line `say:` in film.txt for the sound of names (`studio/voice.py`), the acted voice, short sounds, and a Pixabay key that sits under the name `PEXELS_API_KEY`.
- **Film.** Built three times. Every check sheet was looked at and weak pictures were swapped. The newest draft called `004-columbia` under Releases is the one to watch. Only the owner can see it.

## Next
- The owner watches it. Nothing goes to YouTube before that.

## Leads. The main ones were found in report.txt, but check the exact words again before they go into the script
- Launch: January 16, 2003, 10:39 AM Eastern. Foam from the tank broke off 81.7 seconds later and hit the left wing.
- The board counts three requests for pictures and at least eight missed chances. https://www.spaceflightnow.com/columbia/report/inflight.html
  1. January 17: Bob Page asks Wayne Hale.
  2. January 21: Bob White asks Lambert Austin, who calls the military office.
  3. January 21, 4:41 PM: Rodney Rocha writes to Paul Shack for his whole team: "Can we petition (beg) for outside agency assistance?"
- January 22: Hale's request is started, then cancelled. About 90 minutes in all. Linda Ham had asked several people if anyone had a "requirement". Nobody named one.
- January 22: Rocha writes a much stronger email, prints it, shows it to a colleague, and does not send it. He did not want to jump the chain of command.
- January 23: mission control writes to the crew that there is no concern for entry.
- January 24: standing room only at the engineers' meeting. The managers' meeting hears there is no danger to the flight.
- The computer tool used for the damage was made for far smaller pieces. The foam was about 400 times bigger.
- January 29: a last military offer is accepted only as low priority. No picture is ever taken.
- The engineers had to prove it was unsafe. The board says it should have been the other way round.
- Rescue: air until about February 15. Atlantis could have been ready about February 10. The board's study calls it "challenging but feasible". Repair in space was high risk. Never say they would surely have been saved. https://spaceflightnow.com/columbia/report/rescue.html
- February 1: minute by minute at https://www.nasa.gov/history/columbia-chronology . Contact lost at 8:59:32 AM Eastern, 16 minutes before landing.
- July 7, 2003: foam is fired at a real wing panel in San Antonio. It leaves a hole of about 16 inches, and people gasp. https://www2.ljworld.com/news/2003/jul/08/foam_called_smoking/ and https://govinfo.library.unt.edu/caib/events/press_briefings/20030707/transcript.html
- Rocha in his own words: https://www.pbs.org/wgbh/nova/space/rocha-space-shuttle.html
- Laurel Clark's last email home, January 31: https://www.nbcnews.com/id/wbna3077592 . Quote a few words only.

## Be fair
- Linda Ham said she never got a formal request, that nobody raised it in her meetings, and that all share responsibility. Say this in the film. https://spaceflightnow.com/shuttle/sts107/030722ham
- "The photo NASA never asked for" is **not true** as a title: requests were made and one was cancelled. Say what happened, for example that engineers asked for a photo and it was stopped.
- No crew remains, no guesses about their last seconds.

## Best real pictures (key, then seconds)
Every film below starts with `HSF-mov-`.
- Strapping in: `sts107fd01a` 20 to 93 (suits), 98 to 115 (closeout crew). On the pad and engines: `sts107fd01b` 1 to 6, 31. Launch: `sts107fd01c` 9, 15, 20 (liftoff), 26 to 38 (close), 49 to 61 (high up), 107.
- Two pilots seen from behind: `sts107fd02b`. Date in the picture, January 17: `sts107fd02a`.
- Crew waves to the camera: `sts107fd03a` 6 to 13. Ilan Ramon with the microphone: `sts107fd06b` 7 to 95. All seven together with the flags: `sts107fd14a` any second (best group film).
- Laurel Clark: `sts107fd08c` 31 to 48, `sts107fd15c` 2, 40 to 47 (smile, thumbs up). Kalpana Chawla: `sts107fd13b`, `sts107fd14b`, childhood photos in `chawla` 15 to 87. David Brown: `sts107fd10a` 2 to 23, `sts107fd11d` 41. Michael Anderson: `sts107fd11c` 147. Rick Husband: `sts107fd14c` 1 to 9. Check names against a photo before you use them.
- Floating and joking: `sts107fd11b` 49, 93. In the sleeping bunk, writing: `sts107fd04b` 18 to 42.
- Sunrise over Earth: `sts107fd05c` any second. Earth with the shuttle: `sts107fd11d` 116 to 153. Israel, Sinai and the Red Sea: `sts107fd11a` 25 to 112. Stars: `sts107fd12a`. City lights: `sts107fd13a`.
- The payload bay and the wing side, for "nobody looked": `STS-107_Flight-Day-Highlights` 82 to 148 (this key has no HSF-mov-).
- Foam test on tiles, slow motion: `mlgd5oblique` 2 to 8. This is the earlier test on the landing gear door, **not** the wing panel test of July 7.
- Photos: crew portrait `0300309`. Suits on launch day: Chawla `KSC-03pp0144`, Clark `KSC-03pp0145`, Brown `KSC-03pp0146`, Anderson `KSC-03pp0147`, McCool `KSC-03pp0148`, Ramon `KSC-03pp0149`. Launch `0300307`, `KSC-03pd0127` (people watching). Sunrise from the cabin `0301002`. Rollout `KSC-02pd1883`, `KSC-02pd1884`. Orange tank `04pd2160`, `04pd2162`, `KSC-04pd2132`. Wing edge panels `KSC-2009-3832`, `KSC-2010-1086` (another shuttle). Debris on the hangar floor `KSC-03pd1820`, `KSC-03pd1826`, `KSC-03pd2573`. Left wing pieces in frames `KSC-03pd2575`, `KSC-03pd2576`. Memorial `jsc2003e05938`, `KSC-04pd0115`, `KSC-04pd0118`.
