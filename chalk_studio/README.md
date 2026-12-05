# WISE-LAB Chalk Motion Studio

An isolated, standalone browser prototype for testing a premium chalkboard / stick-figure visual identity. This experiment does not modify the production video engine or any YouTube publishing workflow.

## Run locally

1. Download the `chalk_studio` folder (or clone this branch).
2. Open `chalk_studio/index.html` in a modern desktop browser.
3. Paste a narration script and choose an aspect ratio and scene pace.
4. Select **Build storyboard**, then use Play / Pause / Previous / Next.
5. Use **Download frame PNG** for a still, or **Record WebM** to capture the animated canvas preview.

No API key, package install, server, or external asset is required.

## Prototype features

- Sentence-based scene segmentation.
- Lightweight keyword-based scene direction (workplace, time pressure, home, relationships, money, digital life, inner thought, journey and transformation).
- Procedurally drawn stick-figure poses and chalkboard props.
- Sequential draw-on reveal of chalk strokes.
- Scene timeline and narration captions.
- 16:9, 9:16 and 1:1 canvas formats.
- PNG still export and browser-supported WebM recording.

## Known limitations

This is a visual-engine prototype, not the final intelligent production renderer. Scene classification is currently heuristic, so unusual scripts may need manual visual direction. Character identity is consistent at the basic stick-figure level, but advanced rigs, rich pose libraries, hand-drawn textured stroke shaders, true per-stroke path animation, camera choreography, narration/audio synchronization, MP4 encoding and production-quality scene validation are future milestones.

WebM recording depends on browser MediaRecorder support. MP4 is not produced by this browser-only prototype.

## Test workflow

The manual GitHub Actions workflow **Chalk Studio · Package Test Build** packages this folder as a downloadable artifact. It is deliberately `workflow_dispatch` only and does not publish videos or touch YouTube credentials.

## Branch

`experiment/chalk-animation-studio`
