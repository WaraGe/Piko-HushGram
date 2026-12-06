# Piko-HushGram

Integration workspace for a source-level merge.

- Base: [Piko](https://github.com/crimera/piko) `v3.12.0-dev.9`
- Feature source: [HushGram](https://github.com/SysAdminDoc/HushGram) `v0.0.23`

## Requirements

1. Keep Piko as the base and preserve every Piko patch and extra feature.
2. Preserve Piko's existing font implementation unchanged; do not overlay HushGram's Font patch.
3. Port only HushGram functionality not already present in Piko. Compare behavior and dependencies, not just names.
4. Integrate imported settings into Piko's existing settings registry.
5. Build and validate a Morphe `.mpp` before publishing.

## Initial audit

See [merge-audit.json](merge-audit.json) for the first-pass patch-name comparison and compatibility risks.

**Important:** Piko's release manifest targets Instagram `456.0.0.53.78`, while HushGram's `v0.0.23` targets `457.0.0.55.73`. The merged bundle must be tested against a specific APK version before claiming compatibility.

## Status

- [x] Repository and write access confirmed
- [x] Source tags pinned and patch manifests compared
- [ ] Semantic overlap and dependency review
- [ ] Port HushGram-only implementations
- [ ] Preserve and regression-check Piko font implementation
- [ ] Build merged `.mpp`
- [ ] Validate import and publish artifact

No merged `.mpp` has been built yet.