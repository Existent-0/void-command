# Reading the Screen (OCR, Experimental)

Void Command can read text on screen: menu items and buttons to click by name, and values
like a mining scanner's readings. Nothing in the app uses it yet. This page covers the
engine, how to try it in the game, and what it costs.

## The Pieces

| Piece | What it does |
|---|---|
| `dudecmd/ocr/engine.py` | `Ocr`: finds lines of text in a picture and reads them. `best_match` picks the line that reads like a phrase. |
| `dudecmd/ocr/capture.py` | Grabs the screen or part of it, opens and saves pictures. Uses Qt. |
| `tools/fetch_models.py ocr` | Downloads the two models into `models/ocr/` (about 13 MB, never committed). |
| `tools/ocr_bench.py` | Accuracy and speed on made-up game text, on this PC. |
| `tools/ocr_try.py` | Reads the real screen, part of it, or saved screenshots. |
| `tests/test_ocr.py` | The pieces, and one real read when the models are there. |

## The Models

PaddleOCR's PP-OCRv5 mobile models, from PaddlePaddle's own ONNX copies on Hugging Face
(Apache-2.0):

- `PP-OCRv5_mobile_det_onnx` (4.8 MB) finds lines of text.
- `en_PP-OCRv5_mobile_rec_onnx` (7.8 MB) reads one line. Its 436 characters cover English,
  digits, punctuation, and symbols like ©, ™, and Ω.

They run on the onnxruntime the app already ships for speech, with numpy around them. There
is no OpenCV, PaddlePaddle, or RapidOCR. RapidOCR alone would add about 75 MB of libraries.

Two things in `engine.py` differ from PaddleOCR's own pipeline:

- Boxes are upright rectangles. The game's text runs left to right, so the slanted boxes
  PaddleOCR handles aren't needed, and the box finding is about 60 lines of numpy.
- `allowed` limits what the reader can answer: `NUMBERS` for scanner values. Each step
  picks the likeliest allowed character, so a smudged 5 can't come back as an S.

## Trying It in the Game

```
python tools/ocr_try.py --delay 10 --shots 6 --every 10
```

That reads the whole screen six times, 10 seconds apart, starting 10 seconds from now.
Each read goes to `out/ocr/<time>/`: the picture, `-marked.png` with every line boxed and
labeled with what was read and its screen position, and a `.json` of the same.

- `--find "request landing"` says where that text is: what a click-by-name command needs.
- `--region x,y,w,h` reads only part of the screen. Take the numbers from a marked picture.
- `--region … --line --numbers --every 0.5 --shots 0` keeps reading one value until Ctrl+C,
  like a scanner reading.
- `--image <file or folder>` reads screenshots instead of the screen, for example the ones
  the game saves in its `ScreenShots` folder.
- `--max-side 1280` makes the finder quicker, at some risk of missing small text.

The game must be in Borderless or Windowed mode. A full-screen game can come back as a black
picture, and the tool says so.

## What It Costs

Measured on the development PC with 2 threads (`tools/ocr_bench.py`):

| | |
|---|---|
| Loading both models | about 0.2 s once, then about 55 MB |
| Reading one known spot | 8 ms typical, 13 ms at worst |
| Finding everything on a 1080p screen | 0.14 s (finder at 960 px) to 0.58 s (1920 px) |
| Reading what was found (about 34 lines) | about 0.25 s |
| Whole 3440 x 1440 screen, about 40 lines | about 1.1 s |
| Grabbing the screen | about 50 ms for 3440 x 1440 |
| Memory after full-screen reads | about 170 MB in all, with the models |

With 4 threads, reads are about a third quicker. Two leave the game more of the CPU.

onnxruntime keeps a scratch pool for speed. Left alone, it stays as big as the largest
picture it has seen, about 700 MB after a 3440 x 1440 screen. The engine asks it to hand
the spare back after each run. Turning the pool off instead keeps memory low, but makes the
first read at each new line width several times slower.

## How Well It Reads

On 680 made-up labels and values (22 game-style labels and 12 numbers, 4 fonts including
two condensed ones, 11 to 28 px, glow, dark noisy backgrounds):

- 97% read exactly right. Numbers were 238 of 240.
- 99% are right if capitals and spaces don't count, which is how a button name is matched.
- The rest mostly drop or change one letter ("TRAVEI"). `best_match` still finds those.
- On made-up 1080p screens, 99% of the labels were found and read.

Real screenshots will tell us more. Things worth checking in the game: small HUD text,
text over bright scenes, and the mining scanner's values.

What didn't help: a margin round each line before reading. It made accuracy much worse,
because the reader scales every line to 48 pixels tall.
