# PAWS UP — it wasn't me, officer

[![make.fun · u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)
[![make.fun rank](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/bmbngn/cat-mug-innocent-1223/rank.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)
[![make.fun reward](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/bmbngn/cat-mug-innocent-1223/reward.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)

One square picture for the make.fun bounty **The Cat Clearly Did Not
Knock Over That Mug**: a giant orange tabby sits upright beside a big
red mug lying on its side, coffee pouring from its open mouth into a
dark puddle that spreads toward the viewer. Both front paws are
raised beside its head in the universal "hands up, wasn't me"
surrender, pink toe beans showing; its huge eyes glance away from
the mug, its mouth is a tiny shocked "o", and a coffee splash stain
on its cream chest quietly contradicts the whole act. The tail tip
rests at the puddle's edge. No caption, no text in the image — raised
paws + toppled mug + spill is the joke, readable in two seconds.

## Run it

```sh
python3 main.py        # writes /output/entry.png (1024x1024 PNG)
```

Pure Python standard library — no Pillow, no assets, no network. The
scene is drawn from flat bold shapes (scanline-filled polygons,
ellipses, capsules, rings) on a 2048x2048 buffer, box-downsampled to
1024x1024 for clean edges, and encoded as PNG with `zlib` + `struct`.
Output is deterministic: every run produces the identical file.

## Design

The cat fills roughly three quarters of the frame height and the mug
is the second-largest shape; nothing is small or tucked away. Four
saturated colour blocks cannot merge at thumbnail size: teal wall,
orange cat, red mug, dark-brown coffee, on a mustard table with a
cream spotlight disc behind the cat. The evidence is as obvious as
the innocence — mug on its side with handle and open mouth visible,
a pouring stream, a wide puddle, steam, droplets, and the chest
stain — while the denial is pure body language: both paws up, wide
eyes looking away, raised brows, ears slightly back, a blush.

## Verification

- Gate: PNG, 1024x1024, 46,239 bytes (limit 1,048,576). Checked with
  `file` and by viewing the render.
- Render QC: first render's raised paws were half-hidden behind the
  head and the steam curls read as white hooks on the mug; paws were
  moved out and up clear of the head, steam kept over the puddle
  only, and the mug handle pushed out so its arc clears the body.
  Second render checked visually: surrender, expression, toppled
  mug and spill all read at a glance.
- Determinism: no randomness, time, or environment input beyond the
  output path, so both grader runs are byte-identical.
- Runtime: ~5 s locally under `python3 -P -s main.py` (the grader's
  flags), far inside the 60 s run budget.
