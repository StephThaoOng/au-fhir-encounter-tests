# Probes

Scripts here are **expected to fail**. They prove the profile check really validates
(run with `igPackage=hl7.fhir.au.encounter#0.0.1`). They are not part of the IG build.

- `probe-no-encounter-must-fail.json`: `validateProfileId` against a Composition with
  `Composition.encounter` removed. Expected failure includes
  `Composition.encounter: minimum required = 1, but only found 0`.
