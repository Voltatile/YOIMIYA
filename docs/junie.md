# Work done with Junie

Junie CLI 26.12.2, JetBrains' coding agent, was run on this repository on 31 December 2026 (the first session finished on 2 January 2027). The tasks were written by Claude Code, and the results were checked by running the tests, the build and the app.

Most of the project was written with Claude Code. This file covers only the Junie sessions below.

## Session session-261231-160732-wr4i

Asked to: keep the open tab in shared links, show agents played and plant sites in Stats, make map labels readable on a phone, make the card clock and the map clock round the same way, and add a manually triggered GitHub Pages workflow.

Junie did these, and also: reworded the flash advice so it no longer treats the caster's position as where the flash lands, spelled out which rounds a pattern count is out of, and made the leak test reject duplicate JSON keys.

It reported a bug it had not fixed: a map side without data left the app loading.

## Session session-270102-082749-aypu

Asked to: fix that bug, bring the picked marker into view on a phone, and add the JetBrains section to the README.

After this session two statements in that README section were removed because they were inaccurate. They came from the task text, not from Junie.

## Session session-270102-085203-m7gh

Asked to: make the win chance check give the same numbers on every machine. Claude Code had traced a failing test on GitHub to rounds with equal chances that differed in the last float bit, so they were not counted as ties.

Junie rounded the chances to 12 decimals, made the sorts stable and added a test that fails on the old code. The result was checked on Windows and on Linux with six processor settings: the demo bundle came out the same each time and did not need rebuilding.
