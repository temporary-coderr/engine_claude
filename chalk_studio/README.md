# WISE-LAB Chalk Motion Studio

Standalone experimental chalkboard animation studio.

## Browser preview
Open `index.html` in Chrome or another modern browser. Build a storyboard, preview it, download a PNG, or record the preview as WebM (browser support required).

## Create an actual MP4 with GitHub Actions

1. Open the **Actions** tab in this repository.
2. Select **Chalk Studio - Render MP4**.
3. Click **Run workflow** on branch `experiment/chalk-animation-studio`.
4. Paste your complete narration into the Script field and choose seconds per scene.
5. Run the workflow and wait for it to finish.
6. Open the completed run and download the `wiselab-chalk-animation-mp4` artifact. It contains `wiselab-chalk-story.mp4`.

This MP4 renderer currently creates a silent 16:9 chalkboard animation with sentence-based scene changes, simple stick-figure poses, scene-specific props, draw-on reveals and narration captions. It does not synthesize or attach voice yet.

## Files
- `index.html`: browser storyboard and preview.
- `render_video.py`: deterministic frame renderer and FFmpeg MP4 encoder.
- `.github/workflows/chalk-studio-render.yml`: manual MP4 rendering workflow.
- `.github/workflows/chalk-studio-test.yml`: manual package validation workflow.

This experiment is isolated from the production WISE-LAB video pipeline and does not publish to YouTube.
