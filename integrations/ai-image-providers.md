# AI Image Provider Integration

## Goal
Connect real AI image generation providers for backgrounds, effects, objects, compositions, and lighting.

## Supported provider targets
- GPT-image
- Flux
- Stable Diffusion
- ComfyUI

## Provider responsibilities
Use providers to generate:
- cinematic backgrounds
- lighting passes
- objects
- atmosphere
- composition ideas
- texture overlays
- glow and energy effects

## Face protection requirement
When a client appears in the source image, AI providers must not generate or replace the client's face.

Do not use provider output to:
- change facial structure
- change eye shape
- change nose, mouth, or jaw
- change skin tone
- create a fake expression that changes identity
- face swap
- replace the original face with generated features
- over-smooth skin

Use providers only for:
- backgrounds
- lighting
- effects
- objects
- composition support
- texture overlays
- glow and atmosphere

The original client face must remain recognizable in final exports.

## Required configuration
Add provider credentials or local endpoints before live generation.

Example environment variables:
```txt
OPENAI_API_KEY=
FLUX_API_KEY=
STABLE_DIFFUSION_ENDPOINT=
COMFYUI_ENDPOINT=http://127.0.0.1:8188
```

## Fallback
If no provider is configured, the Python pipeline uses local image editing effects only.
