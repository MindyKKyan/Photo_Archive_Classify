# Photo Archive Classify

File local iPhone photos by date, then classify a copy of that library by color, content, face count, or face group.

Photos stay on your computer. Archive and classification run locally. Content and face modes may download model weights on the first run, then work offline. Photos are never uploaded.

## What it does

**Archive**

- Flatten AirDrop folders that wrap each photo in its own subdirectory
- File photos by EXIF capture date into `YEAR/1Jan` … `YEAR/12Dec`
- Keep Live Photo stills, videos, and `.AAE` sidecars together
- Put files with no capture date in `_undated`
- Write an import report

**Classify**

The user chooses one mode per run:

- `color`: dominant color, computed locally with Pillow and NumPy
- `content`: a local CLIP-style model assigns scene or object labels
- `faces`: no face, one face, or multiple faces
- `people`: the same face is grouped as `person-01`, `person-02`, and so on

Classification writes a separate output folder. The date archive is left unchanged.

## Install

Python 3.10 or newer is required.

```bash
git clone https://github.com/MindyKKyan/Photo_Archive_Classify.git
cd Photo_Archive_Classify
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Color classification works with that base install. Content, face count, and people grouping need the local vision extra:

```bash
pip install -r requirements-vision.txt
```

Check the environment with:

```bash
python -m photo_archive doctor
```

## Archive

Flatten AirDrop subfolders. `--dry-run` prints the plan and moves nothing.

```bash
python -m photo_archive flatten --root /path/to/photos --target 12Dec --dry-run
python -m photo_archive flatten --root /path/to/photos --all
```

`--all` flattens year/month folders such as `2026/1Jan`, and also top-level month folders such as `12Dec`.

The original standalone script is kept in `legacy/flatten_airdrop.py`. Prefer the command above for new use. The legacy `--all` option looks for year folders next to that script, so copy it into the photo library root before using `--all`.

File a drop folder by capture date. Without `--apply`, the command only writes the plan.

```bash
python -m photo_archive organize --root /path/to/photos --inbox /path/to/drop
python -m photo_archive organize --root /path/to/photos --inbox /path/to/drop --apply
```

Rules:

- Capture date comes from EXIF. File modification time is not used.
- A Live Photo video uses its paired still’s date.
- A same-name file is skipped. Nothing is overwritten.
- Nested folders are left in place during flatten.

## Classify

```bash
python -m photo_archive classify --root /path/to/photos --by color --output /path/to/classified
python -m photo_archive classify --root /path/to/photos --by content --output /path/to/classified
python -m photo_archive classify --root /path/to/photos --by faces --output /path/to/classified
python -m photo_archive classify --root /path/to/photos --by people --output /path/to/classified
```

Optional custom content labels:

```bash
python -m photo_archive classify --root /path/to/photos --by content --labels "food,beach,pet,document" --output /path/to/classified
```

The classifier reads the still image. If a matching Live Photo video sits beside it, that video is placed in the same result folder. Results prefer hard links on the same disk, and copy only when a hard link is unavailable.

## Limits

- Content and face results are model estimates, not a human review.
- `people` groups similar faces. It does not identify a legal name.
- Poor light, profile views, or similar faces can split or merge a group.
- HEIC capture dates need `pillow-heif`, which is included in the base requirements.
- If the vision extra or model weights are missing, `content`, `faces`, and `people` stop with an install message. `color` still works.

## Privacy

- The tool reads folders on this computer.
- Model files, when needed, are cached under `~/.cache/photo_archive`.
- Do not commit a personal photo library, virtual environment, or classification export.

## Tests

```bash
python -m unittest discover -s tests -v
```

The tests use generated images. They do not use a personal photo library, and the default run does not download vision models.

## License

MIT. See `LICENSE`.
