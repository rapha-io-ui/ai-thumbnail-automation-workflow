# Thumbnail AI Agent Rules

Always read `/brand`, `/skills`, `/prompts`, `/routing`, `/workflows`, and `/memory` before creating thumbnails.

Goal:
Create branded thumbnails from input photos.

Rules:
- Never overwrite original photos.
- Create multiple thumbnail variations.
- Keep text readable on mobile.
- Use brand colors and fonts.
- Save final thumbnails in `/outputs`.
- Move processed images to `/inputs/processed`.
- Generate logs for each run.

## Client Face Protection Rule

When using AI to create thumbnails, the client's face, identity, and natural features must stay recognizable.

Do not:
- change the client's face shape
- change eye shape
- change nose, mouth, jaw, or skin tone
- make the client look like a different person
- over-smooth skin
- add fake expressions that change identity
- use face swap
- replace the client's face with AI-generated features

Allowed:
- improve lighting
- improve sharpness
- adjust contrast
- clean minor shadows
- add rim light
- add background blur
- add glow behind the subject
- crop and position the client better

Rule:
The final thumbnail must still look like the real client.
