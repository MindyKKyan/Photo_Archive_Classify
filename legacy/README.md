# Photos

Year/month archive for photos transferred from iPhone.

## Flatten AirDrop folders

AirDrop from iPhone to Mac wraps each photo in its own folder, for example:

```
2026/2Feb/IMG_5001/IMG_5001.HEIC
2026/2Feb/IMG_5001/IMG_5001.MOV
```

After dropping new photos into a month folder, flatten them:

```bash
python3 flatten_airdrop.py --dry-run 2026/2Feb
python3 flatten_airdrop.py 2026/2Feb
```

To flatten every year/month folder:

```bash
python3 flatten_airdrop.py --all
```

The script moves files up one level, skips any name collision, and removes empty subfolders.
