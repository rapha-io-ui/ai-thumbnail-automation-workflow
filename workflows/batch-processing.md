# Batch Processing Workflow

## Goal
Automatically process every new image added to /inputs.

## Read first
- AGENTS.md
- /brand
- /skills
- /prompts
- selected workflow file

## Process
1. Watch /inputs for new images
2. Detect image type:
   - single person
   - two people
   - product
   - gaming screenshot
   - podcast/interview image
   - cinematic scene
3. Select the best matching skill
4. Create 3 thumbnail versions
5. Export to /outputs
6. Save review notes
7. Move processed image to /inputs/processed

## Output folders
Save results like this:

```txt
outputs/
  workflow-type/
    yyyy-mm-dd/
      project/
        versions/
        best-performing/
        reviewed/
```

Automatically organize outputs by:
- workflow type
- date
- project
- best-performing version

## Naming format
Use this format:

```txt
project_skill_version_size.png
```

Example:

```txt
episode12_podcast_quote_1280x720.png
```

## Auto-skill selection
Use:
- `podcast-style` for interviews, talking heads, microphones, studio shots
- `gaming-style` for gameplay, streamers, game screenshots
- `luxury-style` for premium brands, products, fashion, real estate
- `cinematic-style` for dramatic scenes, storytelling, trailers
- `mrbeast-style` for bold challenge, reaction, shock, and high-energy thumbnails
