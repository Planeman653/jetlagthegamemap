# Jet Lag: The Game — Hide + Seek map (Sydney)

A phone-friendly map tool for playing the Hide + Seek home game around Sydney.

**Live site:** https://planeman653.github.io/jetlagthegamemap/

## What it does
- **Seekers** log radar, thermometer, matching and measuring answers. The map shades out every area the hider can't be in and rings the hiding zones that are still possible.
- **Hiders** switch the phone to *Hider* mode, set their hiding spot (GPS or tap), and the app works out the correct answer to each question. The log ticks or flags each answer against the hider's spot. The hider's spot never leaves their phone.
- Live GPS for your own location (allow location access when asked).
- Before answering, seekers see how the question splits the map: blue for the first answer, orange for the second, with the number of zones each would leave.
- Paste coordinates or a Google/Apple Maps pin link into any location field (decimal, degrees-minutes-seconds, or full map URLs).
- Kilometres by default (switch to the official miles in **Game**), adjustable hiding-zone radius, transit types and a game area by council.

## Notes
- This GitHub version stores questions on each phone. Live sharing between phones works in the Claude-hosted copy.
- Map data © OpenStreetMap contributors (ODbL), extracted from the BBBike Sydney extract. Some stations or places may be missing or out of date.
- `tools/` holds the Python scripts used to build `data/` from the OpenStreetMap extract.

Not affiliated with Jet Lag: The Game or Nebula.
