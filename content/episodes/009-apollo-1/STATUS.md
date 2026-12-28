# Apollo 1 film: where it stands (December 28, 2026)

Read `CLAUDE.md` in the main folder first. Change this file when you finish a step.

## Finished
- **Research.** Every fact with its link is in `sources.md`, with what could not be checked at the first source.
- **Script.** `film.txt`, final: 6,250 words, about 45 minutes, 31 spoken scenes, 23 music pieces planned. Checked against the sources. A changed word means that part must be recorded again.
- **Picture plan.** It is written inside `film.txt`: 503 pictures and 29 quotes on screen, a new one every few seconds.
- **Music and description.** `music.json` (the same pieces as Columbia), `about.json`.
- **Known NASA photos.** `media.json` holds the photos that were found by their NASA number.

## Waits for its turn
1. **Voice.** Vincent, 18 parts, about 33,600 letters, about 40,700 credits.
2. **Real pictures**, `["real"]` with `find.txt`. These keys in `film.txt` are only names for what is needed. Give each one a real source, or swap it:
   - Films (the `@0` seconds must be chosen from the sheets): `a1a-...` from JSC-1592A (crew at the ship, altitude chamber, walk to the pad), `a1b-...` from JSC-1592B (taking the ship apart, funerals), `ap7` from JSC-498, `ap8` from JSC-500, `lb7` from 306-623, `eva` Gemini 4, `trib` from NASA TV 2017.
   - JSC-1592A and B have a part marked "CBS pool footage". Do not use that part.
   - Photos: prayer, jfk-rice, shea1 to shea3, baron to baron3, baron-hearing, phillips, kranz, borman, borman-hearing, collins, collins-2017, mondale, teague, congress-panel, senate-hearing, bondarenko, cosmonauts1960, komarov, treaty-1967, chaffee-family, white-family, grissom-family, sheryl, gleaves, rogers, airmen, padcrew, whiteroom, whiteroom2, blockhouse34, pad34-tower, pad34-day, pad34-now, pad34-plaque, crew-pad34, crew-downey, sc012-factory, cabin-012 to c, cabin-mockup, cabin-panel, cabin-101, couches, chamber-door, hatch-inner, hatch-edge, hatch-three, hatch-window, hatch-new, escape-tower, mercury-cabin, gemini-launch, gemini-pad, board, cm014, parts-table, mockup-burn, a204-floor, a204-wrench, wires-door, beta-cloth, medal, as8-earthrise, as11-ladder, as11-surface, as11-sleeve, patch-apollo1.
   - Baron, Bondarenko, the airmen, Rogers and Gleaves may have no free photo. Then use a document, a place or a stock clip that is clearly nobody.
   - `s65-18058` shows Chaffee at his console during Gemini 3. Look for one from Gemini 4 first.
   - `S67-21294` and `S67-21295` show the cabin after the fire, with nobody in it. Show them short and quiet. No picture of the crew after the fire, ever.
   - Copies from Periscope Film on the Internet Archive carry a mark on the picture. Leave them.
3. **Stock clips and sounds**, `["shots", "old", "sounds"]`, then `picks.json` and `sounds.json`.
4. **Opening first**, then the whole film. Thumbnails: the prayer picture is the first choice.
5. The end card says "The page somebody should have read". Put the name of the next film there when it is known.
