# Specification: Physics Ablation CLI Flags (`-nsr` / `-nsa`) for Synthetic LIBS Generation

## 1. Overview
Add two orthogonal boolean CLI flags—`--no-spectral-response` (`-nsr`) and `--no-self-absorption` (`-nsa`)—to the forward synthetic LIBS generation flow (`run.sh` / `run.bat` -> `LIBSDataController` -> `LIBSDataService`) in `LIBSDataCurator`. Combined with the existing `--no-two-zone` (`-ntz`) flag, these toggles enable controlled, factorized 6-arm physics ablation studies (`A0`–`A5`) on the exact same 2048-channel detector wavelength grid and resolving power (`R = 3000`) via `scripts/batch_nist_pull.py`, without modifying `conf/instrument_profile.json` or regressing existing default synthesis behavior.

## 2. Track Type
- **Feature** (`feat`)

## 3. Functional Requirements
- **FR-1 — CLI Constants & Argument Parsing:**
  - Define short/long option constants and descriptive `--help` strings in `LIBSDataGenConstants.java`:
    - `-nsr` / `--no-spectral-response`: Disable `spectralResponse` $R(\lambda)$ multiplication from `instrument_profile.json` (ablation mode; treats $R(\lambda) = 1.0$ across all channels while preserving the detector wavelength grid and calibrated `scaleFactor`).
    - `-nsa` / `--no-self-absorption`: Force `kAbsorption = 0.0` across all plasma zones before radiative transfer combination (ablation mode; disables exponential self-absorption attenuation while preserving multi-zone `(Te, Ne, volumeFraction)` superposition).
  - Register both boolean (no-arg) options in `CmdlineParserUtil.parseCommandLineArgsForLIBSGeneration(...)` alongside `-ntz` / `-nip`.
- **FR-2 — Runtime Configuration (`UserInputConfig`):**
  - Add boolean fields `public boolean noSpectralResponse` and `public boolean noSelfAbsorption` to `UserInputConfig.java`.
  - Default both fields to `false` in the no-arg constructor and when omitted from CLI arguments (100% backward-compatible with all existing invocations).
  - Populate both fields via `cmd.hasOption(...)` in `UserInputConfig(CommandLine cmd)`.
- **FR-3 — Spectral Response Bypass (`-nsr`):**
  - During spectrum synthesis in `LIBSDataService.java`, when `config.noSpectralResponse` is `true`, pass `null` as the `spectralResponse` argument into `SpectrumUtils.applyInstrumentResponseAndNoise(...)` so every channel uses unity response $R(\lambda) = 1.0$.
  - Preserve the calibrated family/default `scaleFactor`, `emissionScale`, `wavelengthGrid` (2048 channels), and `finotelloNoiseBeta` unchanged.
- **FR-4 — Non-Mutating Self-Absorption Bypass (`-nsa`):**
  - During spectrum synthesis in `LIBSDataService.java`, when `config.noSelfAbsorption` is `true`, create a shallow copy of the active `List<PlasmaZone>` using `new PlasmaZone(zone)` with `kAbsorption` set to `0.0` for every zone before calling `SpectrumUtils.combineNZones(...)`.
  - Never mutate the loaded in-memory `InstrumentProfile`, `MaterialFamilyProfile`, or original `PlasmaZone` instances.
- **FR-5 — Uniform Behavior Across Variations & Composition Modes:**
  - Apply `-nsr` and `-nsa` identically across deterministic single-composition runs (`-c`), series runs (`-s`), and stochastic plasma temperature/density variation runs (`-v -vm 2`), as well as in combination with `-ntz` (enabling all 6 ablation arms `A0`–`A5`).
  - Log a clear `INFO`-level message when `-nsr` and/or `-nsa` ablation overrides are active so runs remain auditable in `logs/`.
- **FR-6 — Batch Script Documentation (`scripts/batch_nist_pull.py`):**
  - Document `-nsr` and `-nsa` in the `run_args` configuration comment block of `scripts/batch_nist_pull.py`, including guidance on passing a dedicated `-o <dir>` output folder per ablation arm (and not passing `-na` inside `run_args`).

## 4. Non-Functional Requirements
- **Strict Backward Compatibility:** When neither `-nsr` nor `-nsa` is passed, generated spectra, CSV headers/schemas, and exit behavior MUST remain bit-for-bit identical to current `HEAD`.
- **Testability Without Live Selenium/NIST:** Extract/expose package-private helper logic in `LIBSDataService` so all 6 ablation combinations (`A0`–`A5`) and non-mutation guarantees are verified deterministically via JUnit 5 unit tests (`mvn test`) with zero external network dependencies.
- **Immutability & Safety:** Never overwrite or alter `build/release-package/conf/instrument_profile.json` during testing or development.

## 5. Acceptance Criteria
1. `CmdlineParserUtil.parseCommandLineArgsForLIBSGeneration` parses `-nsr`, `--no-spectral-response`, `-nsa`, and `--no-self-absorption` individually and combined with `-ntz`, `-c`, `-mt`, `-mg`, and `-v -vm 2`, and lists both options in `--help` output.
2. `UserInputConfig` defaults `noSpectralResponse = false` and `noSelfAbsorption = false` when omitted, and sets them to `true` when passed.
3. With `-nsr` enabled on an `InstrumentProfile` having non-uniform `spectralResponse` (e.g., `[0.2, 1.5, 0.8]`), synthesized counts equal `scaleFactor * combinedSpectrum` (unity response) while preserving `instrumentProfile.getSpectralResponse()` unmutated.
4. With `-nsa` enabled on a 2-zone `InstrumentProfile` having `kAbsorption > 0` (e.g., `k = 4.6`), synthesized spectrum equals pure optically thin superposition `V_0 * d_0 + V_1 * d_1` (times `R(λ)` and `scaleFactor`), strictly differing from the attenuated RTE output when `k > 0`, while leaving the profile's original `PlasmaZone.getKAbsorption()` intact.
5. Combining `-nsr` and `-nsa` together (and with `-ntz` for `A0`) produces exact unity-response, zero-absorption synthesis across both base and `-v -vm 2` sampled zone lists.
6. `scripts/batch_nist_pull.py` documents `-nsr`, `-nsa`, and per-arm `-o` usage in its configuration comments without altering default `run_args` execution behavior.
7. Full `mvn test` suite exits 0 with >95% coverage on all new/modified code paths.

## 6. Out of Scope
- Modifying `conf/instrument_profile.json`, `gpu_calibration_engine.py`, or any calibration solver code.
- Changing `-nip` behavior (raw NIST grid / hardcoded `36501.135` scale) or `-res` resolution override behavior.
- Adding `--ablation-arm` orchestration CLI presets to `scripts/batch_nist_pull.py`.
- Rebuilding `build/release-package` automatically (to avoid wiping cached `conf/instrument_profile.json` or `cache/`; documented as a manual verification step with backup reminder).
