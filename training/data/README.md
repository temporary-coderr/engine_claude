# WISE-LAB director training data

Create `director_train.jsonl` here. It is intentionally not populated with invented labels:
only add scene plans that have been reviewed and approved.

Each line is one JSON object with exactly three chat messages, in this order:

- `system`: the director task and relevant WISE-LAB constraints
- `user`: narration, timing, aspect ratio and any scene-specific context
- `assistant`: the complete, corrected scene-plan JSON that passed the engine validator and human review

Example shape (replace the placeholder strings with real reviewed content):

```json
{"messages":[{"role":"system","content":"You are the WISE-LAB cinematic scene director. Return valid scene-plan JSON only."},{"role":"user","content":"Narration: ...\nDuration: 40 seconds\nFormat: 16:9"},{"role":"assistant","content":"{\"scenes\":[...]}"}]}
```

Do not train on failed renders, unreviewed AI plans, duplicate scene plans, or examples whose story and visuals do not match. Include varied openings, environments, cast sizes, camera shots, object-led scenes, emotions and motion. Keep character identity/clothing consistent inside each story.

Start with 100+ high-quality examples if possible. The trainer enforces a minimum of 8 only to catch accidental empty/tiny datasets; that minimum is not a quality recommendation. Keep private or licensed material out of this public repository.
