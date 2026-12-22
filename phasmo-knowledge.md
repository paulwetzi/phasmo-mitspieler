# Phasmophobia knowledge (as of 2026-12-22, game version 0.21.1.0)

Based on the Phasmophobia Wiki (pages as of 2026-12-22) and the official patch notes on Steam, summarised in our own words.

**How reliable is this?** The evidence table was checked in game: on 2026-12-22 the number of possible ghosts in the journal matched it for all 21 tested combinations of marks. All other values (thresholds, speeds, chances) come from the wiki and were not measured by us. According to the patch notes, 0.21.0.0 and 0.21.1.0 only fixed bugs and changed no ghost values.

The MCP server reads this file. Keep the structure: a table with three columns, `### Ghost name` for details, `## Topic: Name` for mechanics.

Short names: EMF = EMF Level 5, UV = Ultraviolet (fingerprints and footprints), Orb = Ghost Orb, Writing = Ghost Writing, Freezing = Freezing Temperatures, DOTS = D.O.T.S. Projector

## Evidence table

| Ghost | Evidence | How to recognise it |
|---|---|---|
| Aswang | Freezing, Writing, DOTS | accelerates fastest with line of sight; cannot kill in official hiding spots |
| Banshee | UV, Orb, DOTS | hunts one target only; unique scream on the parabolic microphone; sings often; always female |
| Dayan | EMF, Orb, Spirit Box | within 10 m fast while you walk, slow while you stand still; always female |
| Deildegast | EMF, Writing, DOTS | starts very fast, gets slower with every item you move |
| Demon | Freezing, UV, Writing | hunts early and often; incense only holds it for 60 s |
| Deogen | Spirit Box, Writing, DOTS | always knows where you are; rushes in, then crawls when close |
| Gallu | EMF, Spirit Box, UV | protective equipment enrages it; weakened afterwards |
| Goryo | EMF, UV, DOTS | DOTS only on camera and only with nobody in the room; never changes its room |
| Hantu | Orb, Freezing, UV | fast in the cold, slow in the warmth; freezing breath when the power is off |
| Jinn | EMF, UV, Freezing | with power on, fast when it sees you from afar; never turns the power off directly |
| Kormos | Orb, Spirit Box, UV | nearly blind but hears footsteps; standing still helps |
| Mare | Orb, Spirit Box, Writing | hunts earlier in the dark; turns lights off, never on |
| Moroi | Spirit Box, Writing, Freezing | the lower your sanity, the faster; curses you via Spirit Box and microphone |
| Myling | EMF, UV, Writing | only audible within 12 m during hunts; more frequent sounds on the parabolic microphone |
| Obake | EMF, Orb, UV | six fingers; sometimes leaves no print; briefly changes its model |
| Obambo | UV, Writing, DOTS | switches between calm and aggressive every 2 min |
| Oni | EMF, Freezing, DOTS | visible for long during hunts; never a mist ball; drains double sanity |
| Onryo | Orb, Spirit Box, Freezing | flames prevent hunts; hunts after blowing out the third flame |
| Phantom | Spirit Box, UV, DOTS | invisible for long during hunts; vanishes when photographed |
| Poltergeist | Spirit Box, UV, Writing | throws many things at once, and far |
| Raiju | EMF, Orb, DOTS | fast next to active electronics; disrupts devices up to 15 m |
| Revenant | Orb, Freezing, Writing | creeps at 1 m/s, races at 3 m/s once it notices you |
| Shade | EMF, Freezing, Writing | does nothing while you are in its room; hunts only from 35% |
| Spirit | EMF, Spirit Box, Writing | no hunts for 180 s after incense; otherwise unremarkable |
| Thaye | Orb, Writing, DOTS | fast and very active at first, ages while you are near |
| The Mimic | Spirit Box, Freezing, UV (+ fake Orb) | imitates other ghosts; always shows orbs on top |
| The Twins | EMF, Spirit Box, Freezing | two base speeds; acts in two places almost at once |
| Wraith | EMF, Spirit Box, DOTS | never steps in salt; teleports to you |
| Yokai | Orb, Spirit Box, DOTS | talking in its room provokes it (80%); hears only 2.5 m during hunts |
| Yurei | Orb, Freezing, DOTS | slams doors and drains 15% sanity; incense traps it in its room |

## Ghosts in detail

Unless stated otherwise the standard applies: hunts from 50% sanity, 1.7 m/s, up to 2.8 m/s with line of sight.

### Aswang
- Hunt: from 50%. If it finds you in an official hiding spot (closet, locker, tent) the hunt ends at once and it does not kill. In the next hunt it heads straight for that spot, even during the grace period.
- Speed: 1.53 m/s, with line of sight up to 2.53 m/s in 8.7 s (others need 13 s).
- Test: let it find you in an official hiding spot. Change the spot afterwards.
- Careful: unofficial spots (behind furniture) do not protect you.
- Easily confused: Obambo and The Twins have similar slow phases but are sometimes faster than normal as well.

### Banshee
- Hunt: from 50% of its target's sanity, not the average. In solo you are always the target, so its hunts look like any other.
- Speed: standard.
- Traits: on the parabolic microphone or sound recorder, 33% of its sounds are a unique scream. Almost every second event is singing (47% instead of 20%). Often walks to its target without leaving EMF.
- Test: listen several times with the parabolic microphone. Touch it while it sings: 15% sanity loss instead of 10%.
- Ruled out if: the name or model is male. Not hearing a scream proves nothing.

### Dayan
- Hunt: from 65% while you move within 10 m, from 45% while you stand still there, otherwise from 50%.
- Speed: within 10 m a fixed 2.25 m/s (you walk) or 1.2 m/s (you stand), across floors too. Further away standard.
- Test: during a hunt stand still in safe cover and listen for footsteps that suddenly slow down.
- Survive: get to cover early and stay still, or use incense and leave the 10 m range.
- Ruled out if: the name or model is male.

### Deildegast
- Hunt: from 50%.
- Speed: fixed, no acceleration. Starts at 3.0 m/s and loses 0.1 m/s per different item you move or use (light switches, taps and the fuse box count; doors, your own equipment and cursed items do not). 13 items give normal speed, 26 the minimum of 0.4 m/s.
- Careful: after every hunt and every burned crucifix the count starts again at 3.0 m/s.
- Traits: rarely touches doors and light switches (10% instead of 25%).
- Test: move about 15 items before a hunt and compare the speed with a hunt without that preparation.

### Demon
- Hunt: from 70%. A rare ability starts a hunt at any sanity. Only 20 s between hunts instead of 25 s.
- Speed: standard.
- Weakness: crucifix range is 50% larger (4.5 / 6 / 7.5 m).
- Incense: prevents hunts for only 60 s instead of 90 s.
- Test: time it after using incense. A hunt between 60 and 90 s later points to it. So does a new hunt attempt after less than 25 s.
- Easily confused: very early hunts can also be Yokai (you talked), Onryo (flames), a young Thaye, Dayan or The Mimic.

### Deogen
- Hunt: only from 40%. Always knows where you are, hiding does not help.
- Speed: 3 m/s from a bit over 5 m walking distance, only 0.4 m/s below 2.4 m. No line-of-sight acceleration.
- Traits: visible for more than half of the hunt. If you stand closer than 1 m while using the Spirit Box, 33% of its answers are heavy breathing. More doors (30%).
- Survive: no closet and no dead end. Find an open area or a table and keep walking in circles.
- Test: Spirit Box right at the ghost, ideally on top of a triggered tier 3 motion sensor.
- With fewer evidence: Spirit Box is always included.

### Gallu
- States: normal, enraged, weakened. A burned crucifix, incense or salt moves it one step towards enraged. If a hunt ends while it is enraged, it becomes weakened.
- Hunt: normal from 50%, enraged from 60%, weakened from 40%.
- Speed: normal 1.7, enraged 1.96, weakened 1.36 m/s, plus acceleration.
- Protection: when enraged the crucifix loses 2 m and incense blinds for only 4 s; when weakened the crucifix gains 1 m and incense lasts 6 s.
- Test: place several salt piles. If it steps in the first and then in none, although it walks through them, that points to it.
- Easily confused: a Wraith never steps in salt, not even in the first pile.

### Goryo
- Hunt and speed: standard.
- DOTS: only visible through a video camera and only while nobody is in the ghost room.
- Traits: roams little and only short distances, never changes its favourite room, not even through the Monkey Paw's sanity wish (since 0.20).
- Test: point a camera at the DOTS projector, leave the room, watch from outside or from the truck.
- Ruled out if: you see DOTS with the naked eye or the favourite room changes.
- With fewer evidence: DOTS is always included.

### Hantu
- Hunt: from 50%.
- Speed by room temperature, no line-of-sight acceleration: 15 °C and above 1.4 | 12 to 15 °C 1.75 | 9 to 12 °C 2.1 | 6 to 9 °C 2.3 | 3 to 6 °C 2.4 | 0 to 3 °C 2.5 | below 0 °C 2.7 m/s.
- Traits: turns the power off twice as often and never on. With the power off its freezing breath shows every 3 s during a hunt, in any room.
- Test: power off and watch for the breath during a hunt, or power on and listen for footsteps changing speed between cold and warm rooms.
- Survive: keep the power on and get away from the cold ghost room.
- Ruled out if: the ghost turns the power on.
- Easily confused: The Mimic also shows Orb, Freezing and UV. Cross-check with the Spirit Box.
- With fewer evidence: Freezing is always included.

### Jinn
- Hunt: from 50%.
- Speed: a fixed 2.5 m/s while the power is on, it sees you and is more than 3 m away. Otherwise standard.
- Ability: drains 25% sanity at once if you are in its room or within 3 m. Only with the power on. Leaves EMF at the fuse box.
- Test: leave an EMF reader at the powered fuse box. A reading without the power going off points to it. Or let it run at you down a long hallway with incense ready.
- Survive: power off takes its speed away.
- Ruled out if: the ghost turns the power off directly. Careful: an overloaded fuse box trips with a Jinn too, and then all light switches are off.

### Kormos
- Hunt: from 50%, from 70% if you sprint in the same room.
- Speed: 1.7 m/s, 30% faster while heading for a sound (2.21 m/s).
- Senses: only sees you if you move within 5 m. Hears footsteps on the same floor: sprinting 30 m, walking 15 m, crouch-walking 10 m. Hears voice and electronics like any other ghost.
- Survive: stand still away from its paths, no hiding spot needed. Without seeing you it only kills on contact (0.5 m).
- Traits: only standing and singing events.
- Test: during a hunt stand still in the open, but at a distance. If it does not come at you despite a clear view, that points to it. Keep incense ready.
- Ruled out if: there is a mist ball or chasing event.
- Easily confused: The Mimic also shows Orb, Spirit Box and UV. Check for freezing temperatures.

### Mare
- Hunt: from 60% with the lights off in the ghost's room, from 40% with the lights on. Only room lights count, not flashlights or candles.
- Speed: standard.
- Traits: never turns lights on, turns them off more often and breaks lamps more often. If you turn on a light within 4 m, there is a 1 in 7 chance that it goes off again at once. Roams more when the lights are on.
- Test: turn on the light in the ghost room several times, more than 10 s apart.
- Survive: keep the lights on in the ghost room and next to it.
- Ruled out if: the ghost turns on a light.

### Moroi
- Hunt: from 50%.
- Speed by sanity: from 45% only 1.5 m/s, at 25 to 30% 1.83, at 0 to 5% 2.25 m/s, plus line-of-sight acceleration (up to about 3.7 m/s).
- Curse: an answer on the Spirit Box, a sound on the parabolic microphone or a recording with the sound recorder curses you. Sanity then drops twice as fast, even in the light. Sanity medication lifts the curse.
- Incense: blinds it for 7 s instead of 5 s.
- Test: watch your sanity in the light after a Spirit Box answer. Take medication while hidden during a hunt: it audibly slows down.
- Survive: keep sanity high, put the Spirit Box away after the first answer.
- With fewer evidence: Spirit Box is always included.

### Myling
- Hunt and speed: standard.
- Traits: footsteps and voice only audible within 12 m during hunts instead of 20 m. A sound on the parabolic microphone every 64 to 127 s instead of 80 to 127 s.
- Test: leave a switched-on flashlight near your hiding spot. If it flickers (within 10 m) and you hear almost nothing, that points to it. Or measure two sounds less than 80 s apart.
- Easily confused: a Raiju disrupts electronics from 15 m, which looks similar. On other floors every ghost sounds muffled.

### Obake
- Hunt and speed: standard.
- UV: leaves prints only 75% of the time. One in six is special: six fingers on a door, two fingerprints instead of one on a switch, five instead of four on keyboards. Can halve the remaining time of all prints.
- During hunts: changes its model for a blink, the first time about 6 to 8 s after the grace period.
- Test: check with UV right after every touch. Film it during a hunt, the video camera names the shapeshift on screen. After salt, listen for missing steps in the sequence.
- With fewer evidence: UV is always included.

### Obambo
- States: starts calm, switches 1 min after the front door is first opened and then every 2 min, even in the middle of a hunt.
- Hunt: calm only from 10%, aggressive from 65%. A hunt that starts aggressive is 20% shorter.
- Speed: calm 1.45, aggressive 1.96 m/s, plus acceleration.
- Traits: very active when calm, hardly any interactions when aggressive.
- Test: keep a clock running and look for phases in a 2-minute rhythm. Time the hunts. A speed change in the middle of a hunt for no reason is a strong sign.
- Easily confused: The Twins have almost the same speeds but no phases. A Thaye only gets slower, never faster again.

### Oni
- Hunt and speed: standard.
- Traits: clearly more active while you are in its room or within 6 m. Mostly appears in full form. Events cost 20% instead of 10% sanity if you touch it. Visible for more than half of a hunt.
- Test: compare your sanity before and after touching it during an event. During a hunt look for long visibility.
- Ruled out if: a mist ball flies at you. A hiss alone is not enough, chasing events hiss too.

### Onryo
- Hunt: from 60%, next to a flame (4 m) from 40%. After blowing out the third flame it tries to hunt at any sanity.
- Speed: standard.
- Flames: a flame within 4 m prevents the hunt and gets blown out. It takes priority over the crucifix.
- Test: put a firelight right on or next to the crucifix. If the crucifix burns while the flame is still lit, it is not an Onryo. A newly lit firelight that goes out within the first 30 s proves it. Count the flames it blows out.
- Survive: keep several flames burning at once and relight them immediately.
- Ruled out if: the ghost lights a fire or candle itself.
- Easily confused: The Mimic also shows Orb, Spirit Box and Freezing. Check for UV.

### Phantom
- Hunt: from 50%.
- Speed: standard.
- Traits: visible for only about an eighth of a hunt, with gaps of 1 to 2 s. Hearing your heartbeat costs an extra 0.5% sanity per second. Sometimes walks to you and leaves EMF 2 at head height.
- Test: photograph it during an event or in DOTS. If it vanishes and is missing from the photo, that points to it.
- Easily confused: a Goryo in DOTS is missing from photos too. A Wraith leaves its EMF at floor height.

### Poltergeist
- Hunt and speed: standard.
- Traits: throws more often and further. Can throw everything in range at once, even with the lights on. That costs 2% sanity per item. Throws something every 0.5 s during hunts. Since 0.20 it also simply touches things.
- Test: spread several small piles of items around the ghost room. Several flying at once is a strong sign.
- Weakness: nothing happens in empty rooms.
- Careful: every ghost throws single items.

### Raiju
- Hunt: from 65% next to active electronics, otherwise from 50%.
- Speed: a fixed 2.5 m/s next to active electronics (small map 6 m, medium 8 m, large 10 m), otherwise standard.
- What counts: equipment you brought, also on the floor. Not counted: devices of the house, items in your inventory (except a lit flashlight), cameras and sensors thrown on the ground.
- Traits: disrupts devices and triggers your heartbeat from 15 m instead of 10 m.
- Test: turn everything off except one device near your hiding spot and listen whether the footsteps suddenly speed up there.
- Survive: turn off unneeded devices in the ghost room before a hunt.
- Easily confused: a Hantu speeds up in the cold, a Jinn only while seeing you.

### Revenant
- Hunt: from 50%.
- Speed: 1 m/s while it notices nobody. As soon as it sees or hears you, 3 m/s to your last known position, then it slows down again within about 3 s. No further acceleration.
- Test: listen from your hiding spot for remarkably slow footsteps.
- Survive: hide at once, electronics off, stay quiet. Running away does not work. Keep incense ready.
- Easily confused: a Jinn also speeds up suddenly but does not creep before.

### Shade
- Hunt: only from 35% and never while you are in its room.
- Speed: standard.
- Traits: while you are in the same room it does no interactions and no events. Almost no events at high sanity. Often a shadow or mist ball. Never sings.
- Test: leave the room for a while and compare whether things only happen then. Collect evidence from outside (camera, leave the book there).
- Ruled out if: it starts a hunt in your room, sings, or hunts above 35% (except through cursed items).
- Careful: it can reach through the wall from the next room.

### Spirit
- Hunt and speed: standard, no special strength.
- Incense: prevents hunts for 180 s instead of 90 s.
- Test: use incense below 50% sanity and time it. If it hunts before 180 s are over, it is not a Spirit. Using incense again during that time does not reset the clock.
- Tip: a Spirit is often only found through evidence or because everything else is ruled out.

### Thaye
- Ageing: first 1 min after the front door is first opened, then every 1 to 2 min, but only while you are in its room or within 3 m. Up to 10 steps.
- Hunt: from 75% at first, 6 points less per step, from 15% in the end.
- Speed: 2.75 m/s at first, 0.175 less per step, 1 m/s in the end. No line-of-sight acceleration. From step 4 slower than your average sprinting speed, from step 7 slower than your walking speed.
- Traits: twice as active at first, half as active later. The Ouija Board gives a higher age after a while.
- Test: ask the Ouija Board for the age twice, or compare speeds over several hunts.
- Survive: have a hiding spot ready early on, then let it age by staying in the ghost room.

### The Mimic
- Imitates another ghost every 30 s to 2 min, including hunt threshold, speed and abilities. Starts without a disguise and never switches during a hunt or event.
- Orbs: always shows ghost orbs on top, even if the game gives fewer or no evidence. The journal stops counting it once Orb is ticked.
- Test: look for a fourth piece of evidence. Hantu, Kormos and Onryo evidence all fit The Mimic too.
- Strong sign: behaviour that belongs to different ghosts, or a typical trait together with evidence that ghost cannot have.
- Ruled out if: there are certainly no orbs.

### The Twins
- Mechanically a single ghost with two ranges.
- Hunt: from 50%. Half of the time slow from its current position, half of the time fast from the place of its last distant interaction. It can therefore even start right on top of a crucifix.
- Speed: 1.5 or 1.9 m/s, with line of sight up to 2.6 or 3.0 m/s.
- Traits: two interactions within 1 to 2 s, one near, one far away. Other ghosts need at least 2 s in between.
- Test: watch for double interactions. Distant interactions without cold and without motion sensor alerts fit. Compare speeds over several hunts.
- Easily confused: a Moroi also walks at 1.5 m/s at high sanity, an Obambo changes in phases.

### Wraith
- Hunt and speed: standard.
- Traits: never steps in salt, not even tier 3 during hunts. Sometimes teleports to you and leaves EMF 2 or 5 at floor height. It does not float and is not quieter.
- Test: put salt in a narrow doorway with a motion sensor behind it. Sensor goes off, salt untouched: strong sign.
- Ruled out if: a salt pile has been stepped in.
- Easily confused: an enraged Gallu ignores salt too. A Phantom leaves EMF at head height.

### Yokai
- Hunt: from 80% while you talk in its room, otherwise from 50%.
- Speed: standard.
- Traits: talking in the room makes it more active. During hunts it notices voice and electronics only within 2.5 m instead of 9 and 7.5 m. It sees normally.
- Test: during a hunt, briefly turn on a device or speak from your hiding spot, more than 2.5 m away. If it does not come, that points to it.
- Survive: do not talk in the ghost room. Talking to a companion counts too if the game's voice chat is open.

### Yurei
- Hunt and speed: standard.
- Ability: slams an open door in its room completely shut. That costs 15% sanity if you are on the same floor within 7.5 m.
- Doors: outside hunts it always moves them fully open or shut, and you cannot hold them meanwhile. Opens and closes doors during hunts too, faster than others (since 0.20).
- Incense: keeps it in its room for 90 s, no DOTS during that time either.
- Test: open the doors in the ghost room fully and watch them. Or use incense and put motion sensors in the doorway.
- Ruled out if: it moves a door only partly outside a hunt, or leaves the room within 90 s after incense.

## Topic: Finding evidence
- EMF: every interaction leaves EMF 2 for 20 s, a throw EMF 3. If the ghost has this evidence, 33% of them are EMF 5. Reader range 1.7 / 2 / 3.5 m. EMF 4 means an event or the start of a hunt. During hunts the readings are random.
- Spirit Box: room lights off, you in the same room as the ghost, ghost within 3 / 4 / 5 m. Flashlights and lights in the next room do not matter. 60 / 70 / 80% chance per question. Some ghosts only answer people who are alone, which does not matter in solo.
- UV: check doors, light switches, windows and keyboards after a touch. Prints last 2 min (Insanity 1 min). Footprints appear after a step in salt and vanish after 10 to 15 s. Doors are worth a look after a hunt.
- Orb: only through a video camera with night vision, the truck feed or tier 1 head gear, always in the favourite room. Turn the room lights off. Orbs move around, so change the angle.
- Writing: put the open book in the ghost room. One try every 45 to 89 s with a 51 / 67 / 76% chance by tier, if the ghost is close enough. If the ghost throws the book, it does not have this evidence (or it is hidden on Nightmare and Insanity).
- Freezing: a thermometer below 1 °C counts (with the tier 1 glass thermometer only below 0 °C to be safe). Without this evidence no room drops below 1 °C. Visible breath is not enough, it already shows at 5 °C. Rooms stay cold after the ghost has left.
- DOTS: a green figure in the laser field, about 4 s at most. Room lights off, best seen through a camera. If you are in the room it usually walks towards you. For a Goryo only on camera and without you in the room.
- Patience: only rule evidence out after a longer search. Freezing is the easiest to rule out (the room stays at 1 °C or more for a long time although the ghost is there).

## Topic: Hunts
- Requirements: sanity at or below the threshold, you are inside, no cooldown active. After each short idle phase of the ghost there is a 10% chance, almost 17% from 25 points below the threshold.
- Cooldown after a hunt or a burned crucifix: 25 s (Demon 20 s).
- Grace period: Amateur 5 s, Intermediate 4 s, Professional 3 s, Nightmare and Insanity 2 s, cursed hunt 1 s.
- Duration (small / medium / large): Amateur 15 / 30 / 40 s, Intermediate 20 / 40 / 50 s, Professional and above 30 / 50 / 60 s. After a cursed hunt all further hunts last 20 s longer.
- Thresholds: Yokai 80 (talking) | Thaye 75 to 15 | Demon 70 | Kormos 70 (sprinting) | Dayan 65 / 50 / 45 | Obambo 65 / 10 | Raiju 65 (electronics) | Mare 60 / 40 | Onryo 60 / 40 (flame) | Gallu 60 / 50 / 40 | Deogen 40 | Shade 35 | all others 50.
- Hunts at any sanity: Demon (ability), Onryo (third flame), cursed items, The Mimic as one of them.
- Signs: front door locked, lights and devices flicker, footsteps and voice up to 20 m (Myling 12 m), heartbeat within 10 m (Raiju 15 m). The ghost uses the same voice in every hunt of a round.
- Death: at once within 1.1 m with line of sight, after 1 s within 1.5 m (Deogen 2 s).
- Remember: with a 50% chance the next hunt starts with the ghost walking to your last known position.

## Topic: Speed
- Standard 1.7 m/s. With continuous line of sight up to 2.8 m/s within 13 s. It only drops slowly afterwards.
- You: walking 1.6 m/s, sprinting 3 m/s for 3 s with 5 s of rest, 2.1 m/s on average.
- Slower than normal: Revenant 1.0 (unnoticed) | Dayan 1.2 (you stand) | Gallu 1.36 (weakened) | Hantu 1.4 (warm) | Obambo 1.45 (calm) | Moroi 1.5 (high sanity) | The Twins 1.5 | Aswang 1.53 | old Thaye | Deogen up close 0.4 | Deildegast after many items.
- Faster than normal: The Twins 1.9 | Gallu and Obambo 1.96 | Kormos 2.21 (hears you) | Moroi up to 2.25 | Dayan 2.25 (you walk) | Jinn and Raiju 2.5 | Hantu up to 2.7 | young Thaye 2.75 | Revenant, Deogen, Deildegast 3.0.
- No line-of-sight acceleration: Deildegast, Deogen, Hantu, Revenant, Thaye. Jinn, Raiju and Dayan have a fixed speed in their fast mode.
- If the speed changes without line of sight, think of Hantu (temperature), Raiju (electronics), Obambo (phase), Dayan (your movement), Moroi (sanity) or Gallu (salt, incense).
- Blood Moon weather makes every ghost 15% faster.

## Topic: Survival
- The ghost notices you by sight (all around, up to 75 m), voice (9 m) and active electronics in your hand (7.5 m), all on the same floor. A lit flashlight counts even in the inventory.
- Harmless: devices on the floor, firelights, crucifix, incense, closet noises, footsteps (except for the Kormos).
- Hiding: break line of sight, devices off, stay quiet. Glass blocks its view. Hold the door in a closet or locker; if it noticed you, it opens the door anyway.
- It finds you behind open room doors (1.5 m).
- Incense during a hunt: blind for 5 s, it cannot kill meanwhile (Moroi 7 s, Gallu 4 to 6 s). Break line of sight right after.
- Looping around furniture works at normal speed, not with a Revenant, a young Thaye or an unprepared Deildegast. With a Deogen it is the best solution.
- Microphone: if the game's voice chat is set to voice activation, the ghost also hears you talking to a companion (derived from the rules, not tested). Do not talk during hunts or use push to talk.
- Hiding does not help: Deogen. Standing still helps: Kormos, Dayan.

## Topic: Protective equipment
- Crucifix: prevents the start of a hunt if the ghost is in range: 3 / 4 / 5 m, 1 / 2 / 2 charges. Works through walls but not across floors, and not during a running hunt. Place it on the ghost's paths in its room. An unused tier 3 crucifix prevents a cursed hunt.
- Crucifix by ghost: Demon +50% range, Gallu enraged -2 m and weakened +1 m, The Twins can start next to it, for the Onryo a flame takes priority.
- Incense: 3 / 4 / 5 m, then no hunts for 90 s (Demon 60, Spirit 180). Using it again does not extend that. Briefly raises activity. Tier 2 also slows the ghost during hunts, tier 3 stops it.
- Salt: shows whether and where the ghost walks, gives footprints with UV. Tier 3 halves its speed for 2 s during hunts. Wraith and enraged Gallu never step in it.
- Firelights: reduce sanity drain in the dark by 33 / 50 / 66%. Hold tier 1 in your hand, from tier 2 being within 2 m is enough. Every ghost can blow them out, at the earliest 30 s after first lighting (except the Onryo).

## Topic: Sanity
- Drain in the dark, solo on Professional, calculated: small map 0.12% per s (100 to 50% in about 7 min), medium 0.08% (over 10 min), large 0.05% (almost 17 min). Solo halves the rate.
- Room lights stop the drain, flashlights and table lamps do not. Only partly in very large rooms.
- Sudden loss: 10% touching the ghost during an event, 15% Yurei (door slams) or Banshee while singing, 20% Oni, 25% Jinn, 2% per item with a Poltergeist. Gradual: Phantom (heartbeat), Moroi (curse).
- Medication: Amateur 40, Intermediate 35, Professional 30, Nightmare 25, Insanity 20%. Tier 3 gives 10 s of unlimited sprint.
- The average counts for hunts. In solo that is your own sanity.

## Topic: Finding the ghost room
- Thermometer: the ghost's room cools by 0.1 °C per s, slower below the weather temperature. With the power on, empty indoor rooms warm up towards 20 °C, which makes the difference clearer.
- Weather without power (indoors): sunrise 10 to 16 °C, clear and fog 8 to 13, wind and rain 5 to 8, snow 3 to 5 °C.
- Interactions reach about 2 m (large maps 4 m), through walls too. So the room with the interaction is not always the ghost room. With The Twins it can be far away.
- Tools: sound sensor, motion sensor, parabolic microphone, moved doors, blown-out firelights.
- Room changes: rarely on Professional, occasionally on Nightmare, often on Insanity, never up to Intermediate. A Goryo never changes.

## Topic: Ghost events
- Kinds: standing (lights off, red or shattering), singing, chasing, brief appearance, mist ball (hisses on contact).
- You cannot die. Unlike a hunt the front door is not locked and it ends within seconds.
- Fits: lots of singing Banshee, often full form and chasing Oni, shadows and mist balls Shade, shattering lamps Mare, only standing and singing Kormos.
- Rules out: a mist ball rules out Oni and Kormos, chasing rules out Kormos, singing rules out Shade.

## Topic: Interactions
- Power: turning it on rules out Hantu, turning it off directly rules out Jinn. Too many lights (small 9, medium 8, large 7) trip the fuse box.
- Lights: turning one on rules out Mare.
- Doors: moving one only partly rules out Yurei (outside hunts). More doors: Deogen, Thaye. Rarely: Deildegast.
- Throws in a lit room, several at once: Poltergeist.
- Lights off in the ghost room leads to more throws.
- Voice commands since 0.20, within 5 m, 21% chance in solo, then 60 s cooldown: "Show us your presence" (event), "Can you speak to us" (sound), "Give us a sign" (interaction), "Throw something", "Open a door", "Close a door", "Turn this on", "Turn this off". Saying the ghost's name no longer does anything.

## Topic: Cursed items
- General: none on Insanity, otherwise one per round. Cursed hunts start after 1 s, ignore sanity and cooldowns, and all further hunts last 20 s longer.
- Tarot Cards (10 cards): Tower 20%, Wheel of Fortune 20% (±25% sanity), Fool 17%, Devil 10% (event), Death 10% (hunt), Hermit 10% (ghost stays in its room for 90 s), Sun 5% (sanity 100), Moon 5% (sanity 0), High Priestess 2% (revive), Hanged Man 1% (instant death).
- Ouija Board: answers questions for sanity, for example about the room. Always say "Goodbye".
- Haunted Mirror: shows the favourite room, costs at least 20% or 7.5% per s. Below 20% sanity it breaks and a hunt follows.
- Music Box: the ghost sings along and reveals its position (20 / 30 / 40 m). Within 5 m it may appear, usually followed by a hunt. Put it down carefully, do not throw it.
- Summoning Circle: five candles for 16% sanity each, then the ghost stands still for 5 s, then it hunts.
- Voodoo Doll: 5% sanity and one forced interaction per pin, good for EMF and UV. The heart pin costs 10% and starts a hunt.
- Monkey Paw: 3 wishes on Professional. Among others: see the ghost (hunt), activity (power broken), trap the ghost (60 s, then a hunt), sanity to 50% (room changes, except for the Goryo), safety (ghost hears you everywhere), leave (front door opens).

## Topic: Difficulty
- Amateur: 5 min setup, 3 evidence, power on.
- Intermediate: 2 min setup, 3 evidence, power off.
- Professional: no setup, 3 evidence, power off, sanity and activity monitors work, many hiding spots blocked.
- Nightmare: 2 evidence, monitors broken, fuse box not on the map, few hiding spots.
- Insanity: 1 evidence, start at 75% sanity, no cursed item, prints last only 60 s.
- Always shown with fewer evidence: Deogen and Moroi Spirit Box, Goryo DOTS, Hantu Freezing, Obake UV. The Mimic shows its orbs on top.

## Topic: Mix-ups
- Three pieces of evidence found and Orb is one of them: for Hantu, Kormos and Onryo always cross-check The Mimic (fourth evidence: Hantu Spirit Box, Kormos Freezing, Onryo UV).
- Salt untouched: Wraith or enraged Gallu.
- Sudden EMF near you without an interaction: Wraith (floor, EMF 5 possible), Phantom (head height), Poltergeist (head height, with throws).
- Suddenly races off: Revenant (very slow before), Jinn (power on, sees you), Raiju (electronics), Dayan (you move nearby).
- Two different speeds: The Twins (per hunt), Obambo (phases), Gallu (after protective equipment), Moroi (by sanity), Thaye (only slower).
- Hunt above 60%: Yokai, Thaye, Demon, Kormos, Dayan, Obambo, Raiju, Onryo after flames, The Mimic, or a cursed item.
- No hunt for a long time at low sanity: Shade (you are in the room), Obambo (calm), old Thaye, Onryo (flames), or crucifix and incense are still working.
- Invisible in the photo: Phantom, or Goryo in DOTS.

## Sources
Retrieved on 2026-12-22:
- https://phasmophobia.fandom.com/wiki/Hunt, plus the pages of all 30 ghosts and Evidence, Sanity, Activity, Crucifix, Incense, Salt, Temperature, Ghost Event, Interaction, Difficulty, Voice chat and the cursed possessions
- https://store.steampowered.com/news/app/739630 (official patch notes 0.17 to 0.21.1.0)
- Used earlier: https://estnn.com/phasmophobia-ghost-types-and-evidence/ and https://gamerant.com/phasmophobia-ghost-cheat-sheet-evidence-tells/
