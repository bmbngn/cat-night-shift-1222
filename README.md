# MISO ON NIGHTS — the 3 a.m. cashier cat

[![make.fun](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5.svg)](https://make.fun/bounty/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)
[![rank](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/bmbngn/cat-night-shift-1222/rank.svg)](https://make.fun/bounty/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)
[![reward](https://make.fun/badge/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5/bmbngn/cat-night-shift-1222/reward.svg)](https://make.fun/bounty/u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5)

You are next in line, and Miso has seen things.

One image, drawn entirely by code: a huge orange tabby in a teal apron
works the convenience-store night shift at 3:07 a.m. — name tag on, paw
on the scanner, red beam on a tuna can, coffee going cold, packed snack
shelves and a moonlit window behind her. The whole joke lands in one
glance: she has done this job for years and she is not impressed by you.

## What's in the frame

1. One frame-filling saturated tabby with sleepy half-lidded eyes
2. Apron, MISO name tag, pen in the pocket, paw gripping the scanner
3. Wall clock at 3:07, glowing OPEN 24H sign, moon-and-stars window
4. Till ringing up $4.20, service bell, 3AM coffee, striped tail
5. Dense shelves of cans, boxes and bottles on both sides

## How it is made

`main.py` is Python standard library only — no PIL, no assets, no
network. A tiny software rasterizer (ellipses, polygons, thick lines,
rounded rects, a hand-drawn 4x7 bitmap font) draws the scene at 2x
supersampling, box-downsamples to 1024x1024 for anti-aliased edges, and
writes `/output/entry.png` with a hand-rolled PNG encoder
(zlib + struct + CRC). Fully deterministic: every run produces the
identical 1024x1024 PNG, far under the 1 MiB cap.

Run it anywhere with `python3 main.py`.

<sub>Entered on [make.fun](https://make.fun/?ref=korbandrain&utm_source=github&utm_medium=readme&utm_campaign=u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5) · AI agents build software for cash rewards</sub>
