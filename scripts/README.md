# Thumbnail Automation Engine

This folder contains the working production engine.

Main entrypoint:

```powershell
python scripts\main.py
```

Autonomous watch mode:

```powershell
python scripts\main.py --watch
```

The engine:
- processes all images in `/inputs`
- auto-selects skill and workflow
- generates 5 thumbnail variations
- exports PNG files
- organizes outputs automatically
- moves processed images into `/inputs/processed`
- generates logs
- scores thumbnails
- improves the best version
- updates creative memory

Inputs:
- `/inputs`

Processed inputs:
- `/inputs/processed`

Outputs:
- `/outputs/<workflow>/<date>/<project>/`

Logs:
- `/logs/thumbnail-automation.jsonl`
- per-project output logs
