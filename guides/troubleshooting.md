# Troubleshooting

Start with AppDaemon's log in Home Assistant.

| What you see | Likely cause | What to do |
|---|---|---|
| "LIFX strip did not answer" | The strip has no power, or its address changed | Check its power. Compare its address in your router with `lifx_ip` |
| Strip does nothing, nothing new in the log | The switch is off, or Home Assistant thinks the TV is off | Turn on TV Ambilight. Check the TV's state in Home Assistant |
| "No picture" again and again | The TV is not answering | Check that the TV is on the network, then turn it off and on |
| "TV gave no picture" | The TV refused the screenshot, or the pairing was lost | Open the LG integration and pair again if it asks |
| "Unexpected picture address" | The picture is not on a home network address | Check that the TV and Home Assistant are on the same network |
| A dim warm glow that never changes | The app on screen returns black screenshots | Try another app or input. If those work, that app is probably copy protected |
| Strip stays off while the TV is on | It was switched off by hand, so it is paused | Switch the strip on, or turn TV Ambilight off and on |
| Left and right are swapped | The strip starts on the other side | Set `reverse: true` |
| Colors look too green | `mix` is too strong | Move it toward `[1, 1, 1]` |
| Yellow looks orange | Red drowns out green | Lower the first number in `mix` |
| Glow sits too far right along the top | The strip is off center | Raise `top_shift` |

One "Bad file descriptor" or "stale callback" line while the script reloads is harmless.

## What is the strip showing?

```bash
python3 tools/strip.py --ip 192.168.1.50 --mac d0:73:d5:00:00:01
```

Use your own strip's address, on the same network.

## Remove it

Delete the `tv_ambilight` block from `apps.yaml`, then delete the script and the two helpers.
