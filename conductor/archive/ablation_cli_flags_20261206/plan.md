# Implementation Plan: Physics Ablation CLI Flags (`-nsr` / `-nsa`)

## Phase 1: CLI Option Constants, Parser Registration & `UserInputConfig` [checkpoint: 1fad0a6]
- [x] Task: Implement `-nsr` (`--no-spectral-response`) and `-nsa` (`--no-self-absorption`) CLI parsing and configuration flags (`ee1dce3`)
  - [x] Write failing JUnit 5 tests in `src/test/java/com/medals/libsdatagenerator/util/CmdlineParserUtilTest.java` verifying short/long option parsing, default `false` values on `UserInputConfig()` and `UserInputConfig(cmd)`, and combined flag parsing (`-ntz -nsr -nsa -c ... -mt ... -mg ... -v -vm 2`)
  - [x] Run `mvn test -Dtest=CmdlineParserUtilTest` to confirm Red phase failure
  - [x] Add `CMD_OPT_NO_SPECTRAL_RESPONSE_*` and `CMD_OPT_NO_SELF_ABSORPTION_*` constants and help descriptions in `src/main/java/com/medals/libsdatagenerator/controller/LIBSDataGenConstants.java`
  - [x] Register both no-arg boolean options in `src/main/java/com/medals/libsdatagenerator/util/CmdlineParserUtil.java` alongside `-ntz`
  - [x] Add `public boolean noSpectralResponse` and `public boolean noSelfAbsorption` (default `false`) to `src/main/java/com/medals/libsdatagenerator/model/UserInputConfig.java` and wire `cmd.hasOption(...)`
  - [x] Run `mvn test -Dtest=CmdlineParserUtilTest` to confirm Green phase pass and verify `--help` formatting
- [x] Task: Conductor - User Manual Verification 'Phase 1: CLI Option Constants, Parser Registration & UserInputConfig' (Protocol in `workflow.md`)

## Phase 2: Forward Synthesis Ablation Logic in `LIBSDataService` [checkpoint: 72626be]
- [x] Task: Implement non-mutating `-nsa` and `-nsr` synthesis overrides in `LIBSDataService` (`ec81007`)
  - [x] Write failing JUnit 5 tests in `src/test/java/com/medals/libsdatagenerator/service/LIBSDataServiceAblationTest.java` covering default parity, `-nsr` unity response + non-mutation, `-nsa` optically thin superposition + non-mutation, combined `-nsr` + `-nsa` + `-ntz` (`A0`), and multi-variation (`-v -vm 2`) consistency
  - [x] Run `mvn test -Dtest=LIBSDataServiceAblationTest` to confirm Red phase failure
  - [x] Extract a package-private synthesis helper in `src/main/java/com/medals/libsdatagenerator/service/LIBSDataService.java` (`synthesizeZonesWithAblationFlags(...)`) using `new PlasmaZone(zone)` copy-with-zero-`kAbsorption` when `config.noSelfAbsorption` is true and passing `null` spectral response when `config.noSpectralResponse` is true
  - [x] Add `INFO` logging in `LIBSDataService` when `-nsr` and/or `-nsa` overrides are active
  - [x] Run `mvn test` across the full Java test suite to confirm Green phase pass with zero regressions
- [x] Task: Conductor - User Manual Verification 'Phase 2: Forward Synthesis Ablation Logic in LIBSDataService' (Protocol in `workflow.md`)

## Phase 3: Batch Script Documentation & Final Integration Verification [checkpoint: 7f118bd]
- [x] Task: Document ablation flags and per-arm `-o` usage in `scripts/batch_nist_pull.py` (`65b4a4d`)
  - [x] Update the `run_args` header comments in `scripts/batch_nist_pull.py` to document `-nsr`, `-nsa`, the 6-arm ablation matrix (`A0`–`A5`), and the requirement to use a dedicated `-o data/ablation/<arm>` directory (without `-na`) per batch run
  - [x] Run `python3 scripts/batch_nist_pull.py --dry-run --only 469` to confirm script syntax and default behavior remain intact
  - [x] Run full `mvn test` suite and confirm `build/release-package/conf/instrument_profile.json` is untouched
- [x] Task: Conductor - User Manual Verification 'Phase 3: Batch Script Documentation & Final Integration Verification' (Protocol in `workflow.md`)

## Phase: Review Fixes
- [x] Task: Apply review suggestions (`f59fd4c`)
