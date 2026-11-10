# Unknown-type onboarding samples

Parse-artifact JSON for the staged unknown-document loop (Resume / `curriculum_vitae`).

1. Upload `resume_train_01.json` with `application/vnd.idp.parse+json`.
2. Studio Classify lens: confirm type **Resume** and the proposed fields.
3. Upload `resume_heldout_01.json`. It should classify as `curriculum_vitae` and extract against the confirmed schema.

These are not added to the platform taxonomy in `document_types.py`.
