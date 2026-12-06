# Piko-HushGram

Source-level integration workspace.

- Base: [Piko](https://github.com/crimera/piko) `v3.12.0-dev.9`
- Feature source: [HushGram](https://github.com/SysAdminDoc/HushGram) `v0.0.23`

## Requested outputs

Build two independently validated Morphe bundles:

| Output | Target Instagram version | Base |
|---|---|---|
| Piko-HushGram-456 | `456.0.0.53.78` | Piko Dev9 |
| Piko-HushGram-457 | `457.0.0.55.73` | Piko Dev9 |

Do not mark either output compatible until its patches have been built and tested against the exact target APK.

## Merge requirements

1. Keep Piko as the base and preserve all Piko patches and extras.
2. Preserve Piko's existing font implementation unchanged; do not overlay HushGram's Font patch.
3. Port only HushGram behavior that Piko does not already provide. Compare implementations, settings, and dependencies, not names alone.
4. Integrate imported settings into Piko's existing settings registry and navigation.
5. Build and validate each target as a separate `.mpp` bundle.

## Initial audit

See [merge-audit.json](merge-audit.json) for release pins, patch-name comparison, source layout, and compatibility risks.

### Important findings

- Piko Dev9 manifest contains **72 Instagram patches** and **130 X patches** (201 total entries, including one shared cross-package entry). This integration is **Instagram-only**: all X/NewX patches and X-only dependencies are excluded.
- HushGram `v0.0.23` contains **212 Instagram patches** and targets `457.0.0.55.73`; Piko Dev9 targets `456.0.0.53.78`.
- First-pass exact-name comparison found 209 HushGram patch names absent from Piko. This is not a claim that all 209 are safe to import: semantic overlap and dependency review is required.
- Piko and HushGram use different patch source package roots and settings/extension namespaces.
- Their Morphe Gradle plugin versions differ (Piko 1.3.4; HushGram 2.0.0), so this is a source port, not a binary archive concatenation.

## Status

- [x] Repository and write access confirmed
- [x] Source tags pinned and manifests compared
- [x] Corrected patch counts and explicitly excluded X/NewX scope
- [x] Two requested target versions recorded
- [ ] Semantic overlap and dependency review
- [ ] Port HushGram-only implementations
- [ ] Preserve and regression-check Piko font implementation
- [ ] Build the 456 target `.mpp`
- [ ] Build the 457 target `.mpp`
- [ ] Validate import and patching against both target APKs

No merged `.mpp` has been built or published yet.