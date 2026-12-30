# What was tried

Kept so nobody repeats a dead end.

| Version | What changed | What we learned |
|---|---|---|
| 1 | Screenshot, edges, strip | It worked, but was too pale to notice in the room |
| 2 | Color boost, and fades end before the next picture | Visible. The boost later turned out to cause a yellow glow |
| 3 | Remembers the earlier look, survives a crash | Too dark |
| 4 | Bright scenes reach 100% | This brightness curve is still in use |
| 5 | Tried to replace the TV's last screenshot with a tiny one | Failed. The TV ignores the size and always sends 960x540 |
| 6 | Boost removed, faint tints ignored, old hue kept on white | White fixed |
| 7 | Position corrected, green rebalanced, blur between zones removed | The current version |

## Dead ends

- **Reading "now playing" from a streaming box.** It describes what is playing, not the colors on screen.
- **A color boost.** It turned a 4% tint into 24%, so white scenes lit the wall yellow.
- **Test images over AirPlay.** Opening the phone's camera ends the AirPlay picture. The TV's own web browser worked.
- **Blurring neighboring zones together.** Narrow blocks of color disappeared.
- **Fitting position and color in one go.** The first calibration solver put the strip in places that contradicted the photos.
