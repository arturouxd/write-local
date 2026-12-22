# Write Local by Arturo Gárate • learning audit
22 December 2026

V87 integrates Minga's learning_audit code, tests and synthetic fixtures
after independent review and Arturo's approval. Generated reports and
private snapshot outputs stay outside the public repo/site in shared Drive.
It adds no scheduler, remote fetch, credential, paid service or write to
the evidence registry. The existing automation workflow only runs its
tests; it does not run the audit or publish outputs.

## Reproduce

From the write-local directory, using Python 3.10 or later, run

    python3 -B -m unittest discover -s learning_audit
    python3 -B learning_audit/plan.py --as-of 2026-12-22

The second command uses source metadata and derived records, never a protected benchmark. It emits a source inventory, coverage, priorities, nine dimensions for each of 37 city senses and 111 pending rechecks. Only dates and decisions are frozen in the private forecast file retained in Drive. Baseline decisions all abstain. Save later results separately outside the public repo and preserve original snapshots. No grade can be inferred before independent observations arrive. No jobs have been scheduled for these dates.

## Offline intake

    python3 -B learning_audit/origins.py learning_audit/fixtures/demo.json

The example is synthetic. Its labels have no evidentiary value. Use local, explicitly permitted caption or text files named after opaque source IDs. Keep the manifest in a private directory outside the repository for real inputs. Do not include names, raw reviewer data, credentials or private links. Requires individual permissions, declared split, linked family checks, source access and consent. A supplied approval reference must be checked upstream. This local reader cannot verify a license. Missing fields are reported conservatively. Existing v86 routes have not been migrated to these fields.

Define speaker ID for the actual voice, creator ID for the producer, publisher ID and channel ID separately, and origin ID for the original utterance across reposts. Different guests should have distinct utterance IDs. Supply a shared script or duplicate group for common origins. Same-speaker repetition contributes dates and audience variety. It cannot increase the speaker count. Alias maps use the opaque tokens emitted by the reader. Linked groups are investigation leads only. A correct identity map still needs source verification. No biometric inference.

Timed caption locators use milliseconds. Untimed media are reported as blocked for this stage. Files labelled film, music or TV are performances. Optional phrase mining emits short phrase fingerprints and locators from eligible, distinct supplied origins for reinspection. Fingerprints are not anonymization. The policy is conservative and does not infer permission from public availability. Unknown speaker locations stay unknown. The sample corpus cannot establish real recall or precision.

## Feedback and next tests

Pass --feedback private-file.json to plan.py for a list of authorized aggregate feedback events. Each requires a stable id, sense_id in the pilot, split research, aggregate_consent true and a supported kind such as correction, disagreement or abstention. Use complete event history for each replay. These signals can change research priority only. Keep corrected records under new IDs. The comparison and strategy functions are offline experiments. Neither applies rules or changes a model.

Field validation still required for media access, caption quality, original speakers, relationships, sarcasm, shifts in meaning, cost, generalization and strategy decisions. The context flags are Spanish cues and supplied metadata. The comparison test uses matched exposure and synthetic records. No continuous service, independent score or customer recommendation is claimed.

Rollback by removing `learning_audit/` and its workflow test step while retaining the evidence archive and checklist record. Content and release rules stay with the approved Constitution and protocol.

## v88 additions

    python3 -B learning_audit/rights.py
    python3 -B learning_audit/challenges.py

Both print private JSON. `rights.py` classifies every registry source and
configured input without clearing any of them: a licensing note, public
URL or prior inspection is not permission. Actual licence/consent
verification (task 08) remains open. `learning.py` mechanisms are
synthetic/preview-tested only; reviewer sampling, correction ledgers,
proof cards, scorecard, benchmark reserve, unattended proof and privacy
retention still need field evidence before any accuracy, autonomy or
public claim. The intake gate now also rejects AI-generated/synthetic
speech as evidence before any file is opened.
