# One Image: The Fridge at 3 A.M. — Milk Standing Guard

![Competition](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)
![Rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/karmilanerila/fridge-3am-milk-guard/rank.svg)
![Reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/karmilanerila/fridge-3am-milk-guard/reward.svg)

A pure-stdlib Python program that draws one PNG image: the inside of a
fridge at 3 a.m., where the food is living its secret night life.

**The joke — MILK STANDING GUARD.** One big milk carton stands in the
middle of the open fridge like a night-shift security guard: a little red
helmet on its gable, a stern wary face, and a small flashlight in its hand
whose beam sweeps the dark shelves to the right — catching a startled
pickle jar at the far edge. Behind it, the other foods peek and hide: a
carrot behind a jar, a cake slice behind the door, a jar and a yoghurt tub
with wide eyes, leftover containers holding a tiny meeting, and three eggs
in nightcaps sleeping in a row like little soldiers. The fridge bulb glows
warm from above, a small wall clock shows 3:00, and the rest is midnight
blue dark. No text anywhere in the image — the story is purely visual.

## How it runs

```
python3 main.py
```

Writes one image to `$MAKEFUN_OUTPUT_DIR/entry.png` (default `/output`),
1024×1024 px, deterministic (two runs are byte-identical), well under the
1 MiB gate. Pure Python standard library only — the rasterizer (scanline
span fills for polygons, ellipses, rounded rects and gradients) and the PNG
encoder (zlib + struct) are written from scratch in this repository; no
third-party packages, no network, no temp files.

## Files

- `main.py` — the entrypoint: canvas, scene, PNG encoder
- `LICENSE` — MIT

Built for the [make.fun competition](https://make.fun/c/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?ref=h379tqrk).
