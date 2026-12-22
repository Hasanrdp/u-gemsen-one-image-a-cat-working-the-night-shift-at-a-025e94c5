# Mochi on the Night Shift

[![make.fun](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5.svg)](https://make.fun/bounty/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)
[![rank](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/Hasanrdp/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/rank.svg)](https://make.fun/bounty/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)
[![reward](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/Hasanrdp/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/reward.svg)](https://make.fun/bounty/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)

One square picture for the make.fun bounty "One Image: A Cat Working the
Night Shift at a Convenience Store": Mochi, a tired orange tabby in a tiny
teal uniform with a name tag, works the till at 3:00 a.m. — one paw on the
scanner, a milk carton under the red beam, coffee going cold beside him,
snack shelves and a moonlit OPEN window behind.

`main.py` draws the whole scene as flat vector shapes on a 2x supersampled
buffer using only the Python standard library, averages it down to
1024x1024, verifies the pinned pixel hash and byte count, and writes
`/output/entry.png` (30,160 bytes, well under the 1 MiB gate).

Run it with:

```sh
python3 main.py
```
