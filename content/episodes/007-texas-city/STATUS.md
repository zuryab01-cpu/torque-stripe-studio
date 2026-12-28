# 007 Texas City: state of the film

**Now:** script, sources and picture plan are finished. Nothing is searched, recorded or built yet. It waits for its turn.

- Script: `film.txt`, about 5,950 spoken words, about 31,400 letters. At the pace of the Columbia film that is about 43 minutes. `voice: Vincent`.
- Title: He Showed BP the Faces of Its Dead. Five Months Later, 15 More Died. (London meeting October 2004, explosion March 23, 2005.)
- We follow: Don Parus (plant manager) and Eva Rowe (daughter of James and Linda Rowe). Ralph Dean, Dave Leining and Kristof Harris in the rescue.
- Not told here: the Deepwater Horizon story. One short bridge in `paid`.

## Before recording
- Check how "Parus" should sound. The `say:` line has a guess.
- After recording, don't change a spoken word.

## Before building
1. Run `["real"]`. Then replace every `[real: what we must see | where it is]` mark in `film.txt` (51 of them, scene by scene) with `[f: KEY@SECOND | .5]` or `[p: KEY | in]`. The studio skips `[real: ...]` marks, so a film built with them would miss pictures.
2. Only after that run `["shots", "old", "sounds"]`, because the numbers of the pictures change when marks are added.
3. The plan has about 330 pictures. A film this long needs about 600: split the long ones with more safety board film and close-ups while choosing.
4. `cards: gauge alarm backup window` needs four photos with those keys (safety board report pages 329 to 331, or stills from its film).
5. `picks.json`, `sounds.json`, `media.json` and `thumbs.json` do not exist yet.

## Where the real pictures come from
- **Safety board films** (U.S. government, free): archive.org `gov.csb.2005.explosion` (6 minutes, marked public domain) and `2008-06-02-csb-safety-video-anatomy-of-a-disaster` (55 minutes). These hold the animation of the tower, film from the site and the public meeting. News shots inside them may belong to a TV station: leave those out.
- **Safety board report pictures** (PDF in `sources.md`): page 57 gauge against real level, 58 heating, 60 relief valves, 63 geyser, 65 burned ground, 66 the pickup truck, 69 destroyed trailers, 124 trailer map, 329 to 331 the broken gauge, the alarm and the float with the hole. Use only pictures with no other owner named.
- **1947 and old refineries**: Prelinger films on archive.org, public domain.
- **No free photo found** of Don Parus, Eva Rowe or the fifteen. They are told with names on screen and quiet objects (glasses, a cap, a wooden spoon), never with a stock face. Do not take news photos.

## Thumbnail ideas
1. The tower from the safety board animation, filled red to the top. Words: "The gauge said 8 feet". Ring on the tiny gauge at the bottom.
2. A dark room, a projector beam, an empty white screen. Words: "23 faces" and "Then 15 more".
3. The line "Texas City kills someone", underlined in red. Words: "8 days before".
