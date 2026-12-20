# Strike Freedom camera index

Recorded through the Home Assistant integration and a connectable Bluetooth proxy using an OsmoVision live view. The camera faced the front of the model. The first active record (record 1) lights the viewer's left, the model's right. Record 2 lights the viewer's right. Each wing has four visible luminous blades. Most sweeps move along all four blades together.

## Reading the index

- R and S identify the RGB and single-color menus in display order. Subtract one to get the byte in mode2 (R) or mode (S). Eyes use record 3 and the zero-based mode. P numbers are the actual DP 104 values. M numbers are the one-based DP 102 values.
- Each wing test used a new scene, both wings linked, direction 0, speed 55, brightness 100 scaled to 60 by the master. The single-color source was orange (#ff8000). The names are translated app labels. The observations describe the visible recording. A bright LED can clip to white and auto exposure changes the apparent brightness. Do not infer the LED byte order from highlight color.
- Each command is followed by about 4.4 seconds of observation for the main sweeps. The first part of each clip can contain the previous pattern while HA and BLE transmit the scene. The local gallery uses elapsed time from the service call. Its two panels show camera left and right. Each panel stacks four blades from top to bottom, with ten sampling locations from root to tip. Time runs left to right. A diagonal edge indicates propagation.
- Repeat estimates use recurring image patterns at this speed. They are approximate and may describe a subcycle. They do not establish firmware timing. Very slow changes can exceed the capture window.
- **Flashing light warning.** The preview is about 30 fps. Brief impulses can be missed, merged or aliased. The visible pulse train does not measure electrical strobe or PWM frequency. S7 and S8 show independent bursts on the two wings. Typical bright runs at the sampled threshold were about nine frames for S7 versus two frames for S8. S27 also has rapid flicker. This list is not exhaustive. See the sampling limitations above.
- Raw footage, event logs and the interactive gallery stay local. The gallery uses captured video, with no simulation based on effect names.

## Power

With a saved scene and the ten-second HA delay, the visible wings faded out by about three seconds after off. On startup the wings began to glow around 1.7 seconds after the call, reached a blue-white plateau around five seconds and returned to the remembered scene around eleven seconds. This measures a single run including transport and HA scheduling. It does not identify a firmware completion signal.

## Controls and DP 103

- Two opposing S12 directions produced opposite streak slopes. With the model facing the camera, direction 0 travelled outwards. Speed 90 produced much closer and faster passes than 15. Pause froze the pattern in place and resume restarted motion.
- A green record 1 at base 100 and blue record 2 at base 35 lit the viewer's left and right respectively. Changing the HA master to 25, 255 and 153 produced visible level changes. Clipping and auto exposure prevent a claim of linear optical output. Independent eye level changes were visible with the wings off.
- The eight rows of the palette are spatial zones. A single red cell in column 1 and green cell in column 3, with all other cells black, produced red on camera right and green on camera left. Moving this pair through rows 1–8 moved the luminous region from the roots toward the tips on all four blades of each wing. Diffusion causes extensive overlap, especially in the first three rows. The center column alone in blue left both wings dark. This does not establish whether an unused connector carries the signal.
- A palette with eight different colors was stationary during the seven-second observation. Label the UI as wing zones, with root and tip anchors. Column 1 is the model's left (record 2 in DIY), column 3 is the model's right (record 1). The wire layouts have different ordering.
- The shelf light came on during the first S13–S24 sweep. The selected recording for those rows is a second pass with that light off.

## Command checks

The numerical preset 22 and its named equivalent produced the same red and blue split. Switching DP 2 alone to white, colour, scene or music did not visibly replace the running preset in the short test windows. A music ID produced a change. The read-status and refresh buttons returned successfully. The library accepted three temporary designs, played a saved design and removed all three. The original library matched the initial snapshot afterwards.

Music was a low-priority check. All six commands and sensitivity values 15 and 80 were accepted. There was no synchronized test sound. No conclusion about microphone sensitivity or audio tracking follows from the images. A return to scene mode alone after M6 left the wings dark in the observation window.

This pass used the controls exposed by the integration. It did not enumerate undocumented numeric IDs, change product configuration, pair devices, or test the app's separate factory power codes. Physical changes, service acceptance and state reported by HA are distinct.

## Cycle failure

The HA service accepted a three-scene red, blue and green table and showed automatic cycling enabled. The previously selected steady red stayed red for the entire 26 s observation. In a separate test, following music and a switch to scene, a two-animation table was accepted. HA showed both scene names and auto on, yet the wings stayed dark for 75 s. The eye lights remained on. Stop cleared the switch. Treat cycle playback as unverified. Investigate DP 106 scene IDs, DP 110 and activation order against a working app capture. Neither test establishes that the firmware cannot cycle.

## RGB wing modes

| ID | mode2 | App name | Observation |
| --- | ---: | --- | --- |
| R1 | 0 | Rainbow | Smooth spectrum sweeps from root to tip. About 1.27 s per repeat. |
| R2 | 1 | Continuous Color | All blades change hue together in a slow continuous fade. |
| R3 | 2 | Color Breathing | Whole wings briefly darken between broad blocks of different hues. |
| R4 | 3 | Flow | Contiguous solid color bands move outward with sharp edges and varying widths. |
| R5 | 4 | Modified Flow | Very dense narrow rainbow ripples with little darkness. About 0.67 s repeat. |
| R6 | 5 | Alternate Flow | Broad single-hue packets run outward, with a thin dim seam between colors. |
| R7 | 6 | Wave | Wide luminous swells with long dark valleys. All blades move together. |
| R8 | 7 | Flash | Fast, tightly spaced multicolor streaks moving outward. No global blackout. |
| R9 | 8 | Chase | Short colored dashes with dim seams. Color sequence repeats in about 2 s. |
| R10 | 9 | Modified Chase | More isolated, wider single-color packets separated by dark cuts. |
| R11 | 10 | Twin Meteor | A short colored head before a much longer streak, followed by darkness. |
| R12 | 11 | Modified Wave | Short accent and separated long wave, with a pronounced dark interval. |
| R13 | 12 | Meteor / green | Broad colored streak with a tail over a green field. |
| R14 | 13 | Meteor / red | Broad colored streak with a tail over a red field. |
| R15 | 14 | Meteor / blue | Broad colored streak with a tail over a blue field. |
| R16 | 15 | Wave / green | Spaced luminous swells over a green field. |
| R17 | 16 | Wave / red | Spaced luminous swells over a red field. |
| R18 | 17 | Wave / blue | Spaced luminous swells over a blue field. |
| R19 | 18 | Chase / green | Rapid small dashes over a green field. |
| R20 | 19 | Chase / red | Rapid small dashes over a red field. |
| R21 | 20 | Chase / blue | Rapid small dashes over a blue field. |
| R22 | 21 | Modified Chase / green | Larger spaced packets over a green field. |
| R23 | 22 | Modified Chase / red | Larger spaced packets over a red field. |
| R24 | 23 | Modified Chase / blue | Larger spaced packets over a blue field. |
| R25 | 24 | Twin Meteor / green | A short head and a long streak over a green field. |
| R26 | 25 | Twin Meteor / red | A short head and a long streak over a red field. |
| R27 | 26 | Twin Meteor / blue | A short head and a long streak over a blue field. |
| R28 | 27 | Modified Wave / green | Narrow accents interleaved with broad swells over a green field. |
| R29 | 28 | Modified Wave / red | Narrow accents interleaved with broad swells over a red field. |
| R30 | 29 | Modified Wave / blue | Narrow accents interleaved with broad swells over a blue field. |
| R31 | 30 | Counterattack | A dark front ripples through each new color before it fills the blades. |
| R32 | 31 | Color Change | Abrupt, synchronous whole-wing color steps, roughly once a second. |

## Single-color wing modes

| ID | mode | App name | Observation |
| --- | ---: | --- | --- |
| S1 | 0 | Steady | Steady illumination after settling. Ambient reflections and clipping affect apparent color. |
| S2 | 1 | Breathing | Slow whole-wing level change. Highlight clipping obscures the depth of the fade. |
| S3 | 2 | Modified Wave | Short lead pulse and a broad wave with a dark gap, repeating about every 1.8 s. |
| S4 | 3 | Twin Meteor | Brief leading glint and a long bright tail, repeating about every 1.23 s. |
| S5 | 4 | Dark Flow | Very shallow moving dips in a bright field. About 0.53 s between ripples. |
| S6 | 5 | Meteor MK2 | Shallow moving variation with a longer root-to-tip delay than S5. About 0.53 s repeat. |
| S7 | 6 | Random Breathing | Independent wing pulses in irregular groups. Typical bright run about nine frames. |
| S8 | 7 | Random Flash | Strobe bursts differ between wings. Many bright runs are just two frames at 30 fps. |
| S9 | 8 | Counterattack | A dark indentation crosses the bright front, followed by a red fade and blackout. |
| S10 | 9 | Meteor | A bright travelling streak with a dim trailing gap, about 1.07 s repeat. |
| S11 | 10 | Wave | Broad bright surge with a wide dark trough, about 1.63 s repeat. |
| S12 | 11 | Chase | Fast close-spaced dashes with a sloping dark seam, about 0.3 s spacing. |
| S13 | 12 | Modified Chase | Larger separated packets with deep dark cuts, about 0.57 s spacing. |
| S14 | 13 | Stacking | Progressively changing illuminated length with abrupt resets, about 2.2 s repeat. |
| S15 | 14 | Meteor / green | Broad repeated streaks over a green field. |
| S16 | 15 | Meteor / red | Broad repeated streaks over a red field. |
| S17 | 16 | Meteor / blue | Broad repeated streaks over a blue field. |
| S18 | 17 | Wave / green | Long smooth waves, about 1.63 s apart over a green field. |
| S19 | 18 | Wave / red | Long smooth waves, about 1.63 s apart over a red field. |
| S20 | 19 | Wave / blue | Long smooth waves, about 1.63 s apart over a blue field. |
| S21 | 20 | Chase / green | Closely spaced dashes, about 0.3 s apart over a green field. |
| S22 | 21 | Chase / red | Closely spaced dashes, about 0.3 s apart over a red field. |
| S23 | 22 | Chase / blue | Closely spaced dashes, about 0.3 s apart over a blue field. |
| S24 | 23 | Modified Chase / green | Wider packets, about 0.57 s apart over a green field. |
| S25 | 24 | Modified Chase / red | Wider packets, about 0.57 s apart over a red field. |
| S26 | 25 | Modified Chase / blue | Wider packets, about 0.57 s apart over a blue field. |
| S27 | 26 | Wings of Light | Very rapid irregular flicker across the blades, with occasional bright peaks. Strobe risk. |
| S28 | 27 | Charge A | Scattered glints build into dense rapid flicker, fade to darkness and start again. |
| S29 | 28 | Charge B | Inward bands accelerate into rapid flicker, fade and repeat after a dark interval. |
| S30 | 29 | Emission | Abrupt step into a bright sustained field. Fine flicker unresolved. |
| S31 | 30 | Barrage A | Scattered glints build into a dense barrage, followed by a brief cut and a bright sustained field. |
| S32 | 31 | Barrage B | Same acceleration as S29, then a short blackout and about six seconds of sustained light. |
| S33 | 32 | Nozzle 1 | Bright near-steady field with small periodic modulation. |
| S34 | 33 | Nozzle 2 | Bright field punctuated by abrupt synchronized dips. |
| S35 | 34 | Electromagnetism | Irregular glints on separate wings build into a prolonged rapid flicker without a sustained solid phase in 14 s. |
| S36 | 35 | Channel Off | Wing blades go dark while the eyes remain independently lit. |

## Eyes

| ID | mode | App name | Observation |
| --- | ---: | --- | --- |
| E1 | 0 | Steady | Constant visor light. |
| E2 | 1 | Breathing | Dips and smooth recovery at about 2.9 s intervals. |
| E3 | 2 | Eye Startup | One initial dip and gradual rise to a plateau. |
| E4 | 3 | Shooting | Groups of brief dips with a longer bright hold. |
| E5 | 4 | Nozzle 1 | High, nearly steady level with low-amplitude fluctuations. |
| E6 | 5 | Nozzle 2 | Uneven dips and recoveries with longer holds. |

## Factory effects

| ID | DP 104 | App name | Observation |
| --- | ---: | --- | --- |
| P21 | 21 | Wing Deployment | Blue shimmer with travelling fine ripples. About 0.57 s pattern repeat. |
| P22 | 22 | Red and Blue Wings | Red on camera left and blue on camera right, pulsing about every 1.73 s. |
| P23 | 23 | Blue-Green Gradient | A moving fill settles into a blue-green field. No clear repeat in nine seconds. |
| P24 | 24 | Red-Purple Gradient | A slow shift into a pink and violet gradient. No clear repeat in nine seconds. |

## Music samples

| ID | DP 102 | App name | Observation |
| --- | ---: | --- | --- |
| M1 | 1 | Spectrum | Brief asymmetric light, then dark. No controlled sound source. |
| M2 | 2 | Random | Alternating color blocks on different wings. |
| M3 | 3 | Flash | Rapid changes with different colors across the two wings. |
| M4 | 4 | Flow | A moving multicolor train across the blades. |
| M5 | 5 | Scroll | Brief residual light, then dark. No distinct scrolling established. |
| M6 | 6 | Meteor | Dark in this sample. Audio response unverified. |
