# Autonomous Mode Workflow

## Goal
Run the full thumbnail pipeline without manual prompting.

## Pipeline
1. New image detected in `/inputs`
2. Route workflow using `/routing/thumbnail-router.md`
3. Generate concepts using `/prompts/creative-director.md`
4. Generate headlines using `/prompts/headline-generator.md`
5. Apply client identity safeguards
6. Generate five PNG thumbnail variations
7. Score thumbnails using `/prompts/thumbnail-scorer.md`
8. Improve the best version without changing facial identity
9. Predict likely CTR strength
10. Export final outputs
11. Organize files by workflow, date, project, and best-performing version
12. Log every decision
13. Move processed input to `/inputs/processed`

## Identity Safeguard
AI generation or enhancement must preserve the client's real face. The system may improve lighting, sharpness, background, text, glow, and layout, but must not alter facial identity or make the client look like another person.

## Command
```powershell
python scripts\main.py --watch
```
