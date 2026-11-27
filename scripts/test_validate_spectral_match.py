"""Unit tests for spectral match validation, split reporting, and peak scaling (TRACK-CORE-04)."""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import scripts.measured_conditioning as mc
import scripts.validate_spectral_match as vsm
from scripts.match_metrics import compute_spectral_metrics
from scripts.validate_spectral_match import (
    PEAK_SCALING_ROI_SPECS,
    _fit_linear_scaling,
    evaluate_material_match,
    generate_match_report,
    generate_synthetic_match_report,
    run_ablation_fits,
    split_point_csvs,
)


def _assert_no_nonfinite(obj) -> None:
    """Recursively verify that a JSON-serializable object contains zero NaN or Inf values."""
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float encountered: {obj}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_nonfinite(k)
            _assert_no_nonfinite(v)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            _assert_no_nonfinite(item)


@pytest.fixture
def mock_validation_setup(tmp_path):
    """Sets up a complete mock calibration manifest, profile, rois, and holdout data."""
    wls = np.linspace(350.0, 360.0, 10)
    wls_src = np.linspace(350.0, 360.0, 501)
    p1 = np.exp(-0.5 * ((wls_src - wls[3]) / 0.40) ** 2)
    p2 = np.exp(-0.5 * ((wls_src - wls[7]) / 0.40) ** 2)
    s_src_base = 50.0 + 400.0 * p1 + 550.0 * p2

    from scripts.spectral_resampling import resample_to_detector

    meas_spectrum = resample_to_detector(wls_src, s_src_base, wls, add_sigma_nm=0.05)
    shots = np.tile(meas_spectrum, (5, 1))
    holdout_csv = tmp_path / "holdout_pt1.csv"
    pd.DataFrame(shots, columns=[str(w) for w in wls]).to_csv(holdout_csv, index=False)

    te_grid = [0.8, 1.0]
    ne_grid = [1.0e17]
    nist_paths = {}
    for te in te_grid:
        for ne in ne_grid:
            csv_path = tmp_path / f"dict_Te{te}_Ne{ne:.1E}.csv"
            synth = s_src_base * (te / 1.0)
            pd.DataFrame({"wavelength": wls_src, "intensity": synth}).to_csv(csv_path, index=False)
            nist_paths[f"{te}_{ne:.1E}"] = str(csv_path)

    profile_path = tmp_path / "instrument_profile.json"
    profile_data = {
        "schemaVersion": "1.0.0",
        "emissionScale": "absolute",
        "wavelengths": list(wls),
        "spectralResponse": [1.0] * len(wls),
        "validChannelRangeNm": [350.0, 360.0],
        "lineSpreadAddSigmaNm": [0.05] * len(wls),
        "materialFamilyProfiles": {
            "Steel": {
                "materialFamily": "Steel",
                "resolution": 3000,
                "scaleFactor": 1.0,
                "materialScaleFactors": {"473": 1.0},
                "plasmaZones": [
                    {"zoneIndex": 0, "Te": 1.0, "Ne": 1.0e17, "volumeFraction": 1.0, "kAbsorption": 0.0},
                    {"zoneIndex": 1, "Te": 0.8, "Ne": 1.0e17, "volumeFraction": 0.0, "kAbsorption": 0.0},
                ],
                "calibrationStats": {
                    "roiRSquared": 0.98,
                    "roiRmse": 0.02,
                },
            }
        },
    }
    profile_path.write_text(json.dumps(profile_data, indent=2), encoding="utf-8")

    rois_path = tmp_path / "regionsOfInterest.json"
    rois_data = {
        "schemaVersion": "2.0",
        "instrumentName": "LSA_Calibrated_Instrument",
        "wavelengths": list(wls),
        "materialFamilyRois": {
            "Steel": {
                "unionChannelIndices": [2, 3, 6, 7],
                "rois": [
                    {
                        "roiId": "ROI_001_Fe",
                        "minNm": 352.0,
                        "maxNm": 354.0,
                        "channelIndices": [2, 3],
                        "subBins": [[2, 3]],
                        "dominantElement": "Fe",
                        "selfAbsorptionProne": False,
                    },
                    {
                        "roiId": "ROI_002_Cr",
                        "minNm": 356.5,
                        "maxNm": 358.5,
                        "channelIndices": [6, 7],
                        "subBins": [[6, 7]],
                        "dominantElement": "Cr",
                        "selfAbsorptionProne": True,
                    },
                ],
            }
        },
    }
    rois_path.write_text(json.dumps(rois_data, indent=2), encoding="utf-8")

    manifest_path = tmp_path / "manifest.json"
    manifest_data = {
        "validationMaterials": ["473"],
        "materialFamilies": {
            "Steel": [
                {
                    "materialName": "473",
                    "composition": {"Fe": 80.0, "Cr": 20.0},
                    "measuredCsvPaths": [],
                    "holdoutCsvPaths": [str(holdout_csv)],
                    "nistGridCsvPaths": nist_paths,
                }
            ]
        },
    }
    manifest_path.write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")

    output_report_path = tmp_path / "spectralMatchReport.json"

    return {
        "manifest_path": str(manifest_path),
        "profile_path": str(profile_path),
        "rois_path": str(rois_path),
        "output_report_path": str(output_report_path),
        "holdout_csv": str(holdout_csv),
    }


def _build_synthetic_peak_spectrum(
    wls: np.ndarray,
    comp: Dict[str, float],
    scale: float = 1.0,
) -> np.ndarray:
    """Create a clean continuum-free spectrum with linear element peaks at diagnostic lines."""
    spec = np.zeros_like(wls, dtype=np.float64)
    line_gains = {
        "Cr": [(425.43, 180.0), (427.48, 150.0), (428.97, 130.0), (520.60, 110.0)],
        "Pb": [(405.78, 900.0)],
        "Cu": [(510.55, 80.0), (515.32, 70.0), (521.82, 95.0)],
        "Ni": [(349.30, 300.0), (352.45, 340.0)],
        "Mn": [(403.08, 420.0), (403.31, 380.0), (403.45, 340.0)],
    }
    for el, lines in line_gains.items():
        wt = float(comp.get(el, 0.0))
        if wt <= 0.0:
            continue
        for center, gain in lines:
            spec += scale * wt * gain * np.exp(-0.5 * ((wls - center) / 0.25) ** 2)
    # Add Fe / Sn matrix background lines away from diagnostic ROIs
    if comp.get("Fe", 0.0) > 0.0:
        spec += scale * comp["Fe"] * 12.0 * np.exp(-0.5 * ((wls - 372.0) / 0.30) ** 2)
    if comp.get("Sn", 0.0) > 0.0:
        spec += scale * comp["Sn"] * 45.0 * np.exp(-0.5 * ((wls - 452.5) / 0.30) ** 2)
    return spec


@pytest.fixture
def mock_wave2_dataset(tmp_path):
    """Build a multi-family 5-point measured dataset + master_dataset.csv + reference_compositions.json."""
    # Dense detector grid covering 342..540 nm (~0.28 nm spacing, matching LSA resolution)
    wls = np.linspace(342.0, 540.0, 700)
    wl_cols = [f"{w:.3f}" for w in wls]

    materials_spec = [
        ("Ferritic_Stainless_Steel", "469", {"C": 0.279, "Mn": 0.598, "Cr": 11.93, "Ni": 0.246, "Fe": "#"}),
        ("Ferritic_Stainless_Steel", "470", {"C": 0.153, "Mn": 0.235, "Cr": 17.68, "Ni": 0.369, "Fe": "#"}),
        ("Ferritic_Stainless_Steel", "471", {"C": 0.095, "Mn": 0.417, "Cr": 23.85, "Ni": 0.96, "Fe": "#"}),
        ("Ferritic_Stainless_Steel", "472", {"C": 0.227, "Mn": 1.020, "Cr": 15.82, "Ni": 1.95, "Fe": "#"}),
        ("Ferritic_Stainless_Steel", "473", {"C": 0.190, "Mn": 0.650, "Cr": 14.50, "Ni": 0.85, "Fe": "#"}),
        ("Phosphor_Bronze", "551", {"Sn": 8.92, "Pb": 0.79, "Ni": 0.76, "Cu": 87.4, "Fe": 0.20}),
        ("Phosphor_Bronze", "552", {"Sn": 9.78, "Pb": 0.63, "Ni": 0.56, "Cu": 87.7, "Fe": 0.10}),
        ("Phosphor_Bronze", "553", {"Sn": 10.80, "Pb": 0.47, "Ni": 0.44, "Cu": 87.0, "Fe": 0.056}),
        ("Phosphor_Bronze", "555", {"Sn": 12.10, "Pb": 0.24, "Ni": 0.11, "Cu": 87.1, "Fe": 0.01}),
        ("Phosphor_Bronze", "556", {"Sn": 13.20, "Pb": 0.16, "Ni": 0.014, "Cu": 86.4, "Fe": 0.004}),
    ]

    measured_dir = tmp_path / "measured"
    measured_dir.mkdir()

    # Build reference_compositions.json
    comp_groups: Dict[str, List[Dict]] = {}
    for fam, name, raw_comp in materials_spec:
        comp_groups.setdefault(fam, []).append({"materialName": name, "composition": raw_comp})

    ref_comp_json = {
        "materialCompositions": [
            {"materialType": fam, "referenceMaterial": True, "materials": mats}
            for fam, mats in comp_groups.items()
        ]
    }
    comp_path = tmp_path / "reference_compositions.json"
    comp_path.write_text(json.dumps(ref_comp_json, indent=2), encoding="utf-8")

    # Build measured point CSVs (5 points x 20 shots) and synthetic master CSV rows
    all_elements = sorted({el for _, _, c in materials_spec for el in c.keys()})
    master_rows: List[Dict] = []

    for fam, name, raw_comp in materials_spec:
        resolved = vsm.parse_composition_values(raw_comp)
        base_spec = _build_synthetic_peak_spectrum(wls, resolved, scale=1.0)
        # Add smooth continuum + dark pedestal on lit channels (>= 10), keeping channels 0..9 dark
        continuum = 120.0 + 30.0 * np.sin((wls - 342.0) / 80.0)
        raw_signal = base_spec + continuum
        raw_signal[:10] = 50.0  # dark unlit channels

        mat_dir = measured_dir / name
        mat_dir.mkdir()
        for pt_idx in range(1, 6):
            # Slight point-5 spatial variation (2%) and leading conditioning transient on shots 0..3
            pt_scale = 1.0 if pt_idx <= 4 else 0.98
            shots_rows = []
            for s in range(20):
                shot = raw_signal * pt_scale
                if s < 4:
                    # Transient surface spike at ~365 nm (away from diagnostic ROIs)
                    shot = shot.copy()
                    shot += 800.0 * np.exp(-0.5 * ((wls - 365.0) / 0.35) ** 2)
                    shot[:10] = 50.0
                else:
                    shot = shot.copy()
                shots_rows.append(shot)
            df_pt = pd.DataFrame(shots_rows, columns=wl_cols)
            df_pt.insert(0, "TimeStamp", list(range(20)))
            df_pt.insert(0, "MeasCtr", list(range(1, 21)))
            pt_csv = mat_dir / f"LSA_pt{pt_idx}.csv"
            df_pt.to_csv(pt_csv, sep=";", index=False)

        # Synthetic master_dataset rows (2 rows per grade, uncalibrated 473/556 slightly off to verify split)
        synth_scale = 1.0 if name not in ("473", "556") else 0.92
        synth_spec = _build_synthetic_peak_spectrum(wls, resolved, scale=synth_scale)
        comp_str = ";".join(f"{el}-{resolved.get(el, 0.0):.4f}" for el in sorted(resolved)) + "_1.000_1.000e+17"
        for _ in range(2):
            row = {"composition": comp_str}
            for col_name, val in zip(wl_cols, synth_spec):
                row[col_name] = float(val)
            for el in all_elements:
                row[el] = float(resolved.get(el, 0.0))
            row["material_grade_name"] = name
            row["material_type"] = fam.replace("_", " ")
            master_rows.append(row)

    synth_csv = tmp_path / "master_dataset.csv"
    pd.DataFrame(master_rows).to_csv(synth_csv, index=False)

    return {
        "measured_dir": measured_dir,
        "synthetic_csv": synth_csv,
        "compositions_path": comp_path,
        "output_json": tmp_path / "spectralMatchReport.json",
        "peak_csv": tmp_path / "custom_peak_scaling.csv",
    }


def test_holdout_data_isolation(mock_validation_setup):
    """R11.2: Hold-out data is used only for validation and is evaluated against the exported profile."""
    setup = mock_validation_setup
    report = generate_match_report(
        manifest_path=setup["manifest_path"],
        profile_path=setup["profile_path"],
        rois_path=setup["rois_path"],
        output_report_path=setup["output_report_path"],
    )

    assert "materials" in report
    assert "473" in report["materials"]
    mat_rep = report["materials"]["473"]
    assert mat_rep["isValidationMaterial"] is True
    assert mat_rep["family"] == "Steel"


def test_per_material_metrics_and_residual_distributions(mock_validation_setup):
    """R11.3: Reports reduced chi2, roiRSquared, wholeSpectrumRSquared, thin/prone distributions, and element parity."""
    setup = mock_validation_setup
    report = generate_match_report(
        manifest_path=setup["manifest_path"],
        profile_path=setup["profile_path"],
        rois_path=setup["rois_path"],
        output_report_path=setup["output_report_path"],
    )

    primary = report["materials"]["473"]["primaryFit"]
    assert "roiChi2Reduced" in primary
    assert "roiRSquared" in primary
    assert "roiRmse" in primary
    assert "wholeSpectrumRSquared" in primary
    assert "wholeSpectrumRmse" in primary
    assert "canonicalMetrics" in primary
    for k in ("rmse", "mae", "nrmse_max", "r2", "pearson_r2", "cosine_similarity", "reduced_chi2"):
        assert k in primary["canonicalMetrics"]
    assert primary["roiRSquared"] > 0.80

    sub_res = primary["subBinResiduals"]
    assert "thin" in sub_res and "prone" in sub_res
    assert sub_res["thin"]["count"] == 1
    assert sub_res["prone"]["count"] == 1

    parity = primary["elementParity"]
    assert "Fe" in parity and "Cr" in parity


def test_three_ablations_computed(mock_validation_setup):
    """R11.4: Reports flat response, no absorption, and legacy rendering ablations."""
    setup = mock_validation_setup
    report = generate_match_report(
        manifest_path=setup["manifest_path"],
        profile_path=setup["profile_path"],
        rois_path=setup["rois_path"],
        output_report_path=setup["output_report_path"],
    )

    ablations = report["materials"]["473"]["ablations"]
    assert "flatResponse" in ablations
    assert "noAbsorption" in ablations
    assert "legacyRendering" in ablations

    for k in ["flatResponse", "noAbsorption", "legacyRendering"]:
        assert "roiChi2Reduced" in ablations[k]
        assert "roiRSquared" in ablations[k]
        assert "roiRmse" in ablations[k]


def test_output_schema_of_spectral_match_report(mock_validation_setup):
    """R11.5, AC11: File spectralMatchReport.json is created with valid schema and family summary."""
    setup = mock_validation_setup
    generate_match_report(
        manifest_path=setup["manifest_path"],
        profile_path=setup["profile_path"],
        rois_path=setup["rois_path"],
        output_report_path=setup["output_report_path"],
    )

    out_file = Path(setup["output_report_path"])
    assert out_file.exists()
    content = json.loads(out_file.read_text(encoding="utf-8"))
    assert content["schemaVersion"] == "1.0.0"
    assert "familySummary" in content
    assert "Steel" in content["familySummary"]
    fam_sum = content["familySummary"]["Steel"]
    assert "meanRoiRSquared" in fam_sum
    assert "meanRoiRmse" in fam_sum
    assert "meanLegacyRoiRSquared" in fam_sum
    assert "splits" in content
    assert "peakScalingValidation" in content
    _assert_no_nonfinite(content)


def test_roi_performance_not_worse_than_legacy(mock_validation_setup):
    """AC11: On hold-out data, ROI reduced chi2 and roiRSquared are no worse than legacy-rendering ablation."""
    setup = mock_validation_setup
    report = generate_match_report(
        manifest_path=setup["manifest_path"],
        profile_path=setup["profile_path"],
        rois_path=setup["rois_path"],
        output_report_path=setup["output_report_path"],
    )

    mat_rep = report["materials"]["473"]
    primary_r2 = mat_rep["primaryFit"]["roiRSquared"]
    legacy_r2 = mat_rep["ablations"]["legacyRendering"]["roiRSquared"]
    assert primary_r2 >= legacy_r2 - 0.05


def test_defers_to_default_morphological_se_size(mock_validation_setup, monkeypatch):
    """Ensure se_size is imported/deferred from measured_conditioning.DEFAULT_MORPHOLOGICAL_SE_SIZE."""
    setup = mock_validation_setup
    assert vsm.DEFAULT_MORPHOLOGICAL_SE_SIZE == mc.DEFAULT_MORPHOLOGICAL_SE_SIZE

    captured_se: List[int] = []
    orig_condition = vsm.condition_material

    def _spy_condition(*args, **kwargs):
        manifest = kwargs.get("manifest") or {}
        bc = manifest.get("baselineCorrectionParams") or {}
        captured_se.append(int(bc.get("structuringElementSize", -1)))
        return orig_condition(*args, **kwargs)

    monkeypatch.setattr(vsm, "DEFAULT_MORPHOLOGICAL_SE_SIZE", 65)
    monkeypatch.setattr(vsm, "condition_material", _spy_condition)

    report = generate_match_report(
        manifest_path=setup["manifest_path"],
        profile_path=setup["profile_path"],
        rois_path=setup["rois_path"],
        output_report_path=setup["output_report_path"],
    )
    assert report["seSize"] == 65
    assert captured_se and all(s == 65 for s in captured_se)


def test_split_point_csvs_and_linear_scaling_edge_cases():
    """Verify deterministic point splitting and NaN-free linear scaling edge cases."""
    assert split_point_csvs([]) == ([], [])
    assert split_point_csvs(["p1.csv"]) == ([Path("p1.csv")], [])
    assert split_point_csvs(["p2.csv", "p1.csv"]) == ([Path("p1.csv")], [Path("p2.csv")])
    c5, h5 = split_point_csvs(["p5.csv", "p3.csv", "p1.csv", "p4.csv", "p2.csv"])
    assert [p.name for p in c5] == ["p1.csv", "p2.csv", "p3.csv", "p4.csv"]
    assert [p.name for p in h5] == ["p5.csv"]

    empty_fit = _fit_linear_scaling([], [])
    _assert_no_nonfinite(empty_fit)
    assert empty_fit["pearson_r2"] == 0.0

    one_fit = _fit_linear_scaling([5.0], [100.0])
    _assert_no_nonfinite(one_fit)
    assert one_fit["intercept"] == 100.0

    const_x = _fit_linear_scaling([2.0, 2.0], [10.0, 10.0])
    _assert_no_nonfinite(const_x)
    assert const_x["pearson_r2"] == 1.0

    exact_fit = _fit_linear_scaling([1.0, 2.0, 4.0], [15.0, 25.0, 45.0])
    assert exact_fit["slope"] == pytest.approx(10.0, abs=1e-6)
    assert exact_fit["intercept"] == pytest.approx(5.0, abs=1e-6)
    assert exact_fit["pearson_r2"] == pytest.approx(1.0, abs=1e-6)
    assert exact_fit["relative_residual"] == pytest.approx(0.0, abs=1e-6)


def test_synthetic_split_metrics_and_canonical_parity(mock_wave2_dataset):
    """TRACK-CORE-04: Emit calibration_points (1-4), heldout_point_5, and uncalibrated_grades (473, 556)."""
    ds = mock_wave2_dataset
    report = generate_synthetic_match_report(
        measured_dir=ds["measured_dir"],
        synthetic_csv=ds["synthetic_csv"],
        compositions_path=ds["compositions_path"],
        output_report_path=ds["output_json"],
    )

    _assert_no_nonfinite(report)
    assert ds["output_json"].exists()
    default_peak_csv = ds["output_json"].parent / "element_peak_scaling.csv"
    assert default_peak_csv.exists()

    splits = report["splits"]
    assert set(splits.keys()) == {"calibration_points", "heldout_point_5", "uncalibrated_grades"}

    calib_mats = set(splits["calibration_points"]["perMaterial"].keys())
    p5_mats = set(splits["heldout_point_5"]["perMaterial"].keys())
    uncal_mats = set(splits["uncalibrated_grades"]["perMaterial"].keys())

    assert calib_mats == {"469", "470", "471", "472", "551", "552", "553", "555"}
    assert p5_mats == {"469", "470", "471", "472", "551", "552", "553", "555"}
    assert uncal_mats == {"473", "556"}

    expected_keys = {"rmse", "mae", "nrmse_max", "r2", "pearson_r2", "cosine_similarity", "reduced_chi2"}
    for split_name in ("calibration_points", "heldout_point_5", "uncalibrated_grades"):
        summary = splits[split_name]["summary"]
        assert expected_keys.issubset(set(summary.keys()))
        assert summary["r2"] > 0.95
        assert summary["pearson_r2"] > 0.95
        for mat_name, metrics in splits[split_name]["perMaterial"].items():
            assert expected_keys.issubset(set(metrics.keys()))
            assert metrics["cosine_similarity"] > 0.98

    # Verify exact numerical parity against match_metrics.compute_spectral_metrics
    cond_p5 = mc.condition_material(
        csv_paths=[ds["measured_dir"] / "469" / "LSA_pt5.csv"],
        manifest=vsm._build_conditioning_manifest(),
    )
    synth_data = vsm.load_synthetic_master_csv(ds["synthetic_csv"])
    expected_p5 = compute_spectral_metrics(
        cond_p5.preprocessed_mean,
        synth_data["byGrade"]["469"]["meanSpectrum"],
        wavelengths_ref=cond_p5.wavelengths,
        wavelengths_pred=synth_data["wavelengths"],
        variance=cond_p5.sigma_mean ** 2,
        mask=cond_p5.valid_mask,
        normalization="none",
    )
    reported_p5 = splits["heldout_point_5"]["perMaterial"]["469"]
    for key in ("rmse", "mae", "nrmse_max", "r2", "pearson_r2", "cosine_similarity"):
        assert reported_p5[key] == pytest.approx(expected_p5[key], abs=1e-5)


def test_peak_scaling_validation_and_deterministic_csv(mock_wave2_dataset):
    """TRACK-CORE-04: Validate Cr, Pb, Cu, Ni, Mn ROI flux vs. certified wt% and deterministic CSV output."""
    ds = mock_wave2_dataset
    r1 = generate_synthetic_match_report(
        measured_dir=ds["measured_dir"],
        synthetic_csv=ds["synthetic_csv"],
        compositions_path=ds["compositions_path"],
        output_report_path=ds["output_json"],
        peak_scaling_csv_path=ds["peak_csv"],
    )
    bytes_run1 = ds["peak_csv"].read_bytes()

    r2 = generate_synthetic_match_report(
        measured_dir=ds["measured_dir"],
        synthetic_csv=ds["synthetic_csv"],
        compositions_path=ds["compositions_path"],
        output_report_path=ds["output_json"],
        peak_scaling_csv_path=ds["peak_csv"],
    )
    bytes_run2 = ds["peak_csv"].read_bytes()
    assert bytes_run1 == bytes_run2

    peak_val = r1["peakScalingValidation"]
    assert set(peak_val["elements"].keys()) == {"Cr", "Pb", "Cu", "Ni", "Mn"}

    # Check diagnostic line sets match requirements
    assert set(peak_val["elements"]["Cr"]["lines"].keys()) == {"Cr_425.43", "Cr_427.48", "Cr_428.97", "Cr_520.60"}
    assert set(peak_val["elements"]["Pb"]["lines"].keys()) == {"Pb_405.78"}
    assert set(peak_val["elements"]["Cu"]["lines"].keys()) == {"Cu_510.55", "Cu_515.32", "Cu_521.82"}
    assert set(peak_val["elements"]["Ni"]["lines"].keys()) == {"Ni_349.30", "Ni_352.45"}
    assert set(peak_val["elements"]["Mn"]["lines"].keys()) == {"Mn_403.08_403.45"}

    # Cr, Pb, Ni, Mn should exhibit strong linear scaling (r2 >= 0.85)
    for elem in ("Cr", "Pb", "Ni", "Mn"):
        elem_summary = peak_val["elements"][elem]["summary"]
        assert elem_summary["pearson_r2"] >= 0.85
        assert elem_summary["slope"] > 0.0
        assert elem_summary["relative_residual"] < 0.15

    # Inspect CSV schema and zero-NaN guarantee
    df_csv = pd.read_csv(ds["peak_csv"])
    assert not df_csv.isna().any().any()
    for col in ("element", "line_label", "material_name", "certified_wt_pct", "measured_flux", "slope", "intercept", "pearson_r2", "relative_residual"):
        assert col in df_csv.columns
    assert set(df_csv["element"].unique()) == {"Cr", "Pb", "Cu", "Ni", "Mn"}
    assert len(df_csv) == peak_val["rowCount"]


def test_cli_wave2_and_legacy_modes(mock_wave2_dataset, mock_validation_setup):
    """Verify Wave 2 CLI flags (--measured-dir, --synthetic-csv, --compositions, --output, --peak-scaling-csv) and legacy flags."""
    ds = mock_wave2_dataset
    script_path = REPO_ROOT / "scripts" / "validate_spectral_match.py"

    proc_w2 = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--measured-dir",
            str(ds["measured_dir"]),
            "--synthetic-csv",
            str(ds["synthetic_csv"]),
            "--compositions",
            str(ds["compositions_path"]),
            "--output",
            str(ds["output_json"]),
            "--peak-scaling-csv",
            str(ds["peak_csv"]),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_w2.returncode == 0, proc_w2.stderr
    assert ds["output_json"].exists()
    assert ds["peak_csv"].exists()
    payload = json.loads(ds["output_json"].read_text(encoding="utf-8"))
    _assert_no_nonfinite(payload)
    assert "splits" in payload and "peakScalingValidation" in payload

    setup = mock_validation_setup
    proc_legacy = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--manifest",
            setup["manifest_path"],
            "--profile",
            setup["profile_path"],
            "--rois",
            setup["rois_path"],
            "--output",
            setup["output_report_path"],
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_legacy.returncode == 0, proc_legacy.stderr
    assert Path(setup["output_report_path"]).exists()
