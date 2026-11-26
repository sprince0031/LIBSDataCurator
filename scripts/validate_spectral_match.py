"""Validation of spectral match against hold-out, spatial, and uncalibrated materials.

Evaluates:
1. Model fit, thin/prone residual distributions, element parity, and ablations
   (flat response, no absorption, legacy rendering) from calibration manifest/profile.
2. Post-synthesis dataset validation (--measured-dir + --synthetic-csv + --compositions)
   with split metrics for:
   - calibration points (points 1-4 per material),
   - held-out spatial point (point_5 / last CSV per material), and
   - uncalibrated grades (e.g., 555, 556).
3. Peak-intensity vs. certified wt% scaling validation (peakScalingValidation +
   element_peak_scaling.csv) for Cr, Pb, Cu, Ni, and Mn diagnostic lines.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import json
import logging
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

# Add repo root to path if needed
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

try:
    from scripts.measured_conditioning import (
        DEFAULT_MORPHOLOGICAL_SE_SIZE,
        ConditionedMaterial,
        condition_material,
    )
    from scripts.forward_model import (
        NIST_UNIT_SCALE,
        PlasmaZoneSpec,
        apply_multi_zone_rte,
        apply_response_and_scale,
        resample_to_detector,
    )
    from scripts.roi_joint_calibration import (
        compute_sub_bin_variances,
    )
    from scripts.match_metrics import (
        compute_spectral_metrics,
        calculate_reduced_chi2,
        calculate_roi_metrics,
        calculate_whole_spectrum_metrics,
        calculate_sub_bin_residuals,
        calculate_element_parity_table,
    )
except ImportError:
    from measured_conditioning import (
        DEFAULT_MORPHOLOGICAL_SE_SIZE,
        ConditionedMaterial,
        condition_material,
    )
    from forward_model import (
        NIST_UNIT_SCALE,
        PlasmaZoneSpec,
        apply_multi_zone_rte,
        apply_response_and_scale,
        resample_to_detector,
    )
    from roi_joint_calibration import (
        compute_sub_bin_variances,
    )
    from match_metrics import (
        compute_spectral_metrics,
        calculate_reduced_chi2,
        calculate_roi_metrics,
        calculate_whole_spectrum_metrics,
        calculate_sub_bin_residuals,
        calculate_element_parity_table,
    )

logger = logging.getLogger("validate_spectral_match")

CANONICAL_METRIC_KEYS: Tuple[str, ...] = (
    "rmse",
    "mae",
    "nrmse_max",
    "r2",
    "pearson_r2",
    "cosine_similarity",
    "reduced_chi2",
)

DEFAULT_UNCALIBRATED_GRADES: Tuple[str, ...] = ("555", "556")
DEFAULT_PEAK_HALF_WIDTH_NM: float = 0.60
EPSILON: float = 1e-12

#: Diagnostic elemental emission windows for peak-flux vs. wt% linearity validation.
PEAK_SCALING_ROI_SPECS: Dict[str, List[Dict[str, Any]]] = {
    "Cr": [
        {
            "label": "Cr_425.43",
            "centerNm": 425.43,
            "minNm": 425.43 - DEFAULT_PEAK_HALF_WIDTH_NM,
            "maxNm": 425.43 + DEFAULT_PEAK_HALF_WIDTH_NM,
        },
        {
            "label": "Cr_427.48",
            "centerNm": 427.48,
            "minNm": 427.48 - DEFAULT_PEAK_HALF_WIDTH_NM,
            "maxNm": 427.48 + DEFAULT_PEAK_HALF_WIDTH_NM,
        },
        {
            "label": "Cr_428.97",
            "centerNm": 428.97,
            "minNm": 428.97 - DEFAULT_PEAK_HALF_WIDTH_NM,
            "maxNm": 428.97 + DEFAULT_PEAK_HALF_WIDTH_NM,
        },
        {
            "label": "Cr_520.60",
            "centerNm": 520.60,
            "minNm": 520.60 - DEFAULT_PEAK_HALF_WIDTH_NM,
            "maxNm": 520.60 + DEFAULT_PEAK_HALF_WIDTH_NM,
        },
    ],
    "Pb": [
        {
            "label": "Pb_405.78",
            "centerNm": 405.78,
            "minNm": 405.78 - DEFAULT_PEAK_HALF_WIDTH_NM,
            "maxNm": 405.78 + DEFAULT_PEAK_HALF_WIDTH_NM,
        },
    ],
    "Cu": [
        {
            "label": "Cu_510.55",
            "centerNm": 510.55,
            "minNm": 510.55 - DEFAULT_PEAK_HALF_WIDTH_NM,
            "maxNm": 510.55 + DEFAULT_PEAK_HALF_WIDTH_NM,
        },
        {
            "label": "Cu_515.32",
            "centerNm": 515.32,
            "minNm": 515.32 - DEFAULT_PEAK_HALF_WIDTH_NM,
            "maxNm": 515.32 + DEFAULT_PEAK_HALF_WIDTH_NM,
        },
        {
            "label": "Cu_521.82",
            "centerNm": 521.82,
            "minNm": 521.82 - DEFAULT_PEAK_HALF_WIDTH_NM,
            "maxNm": 521.82 + DEFAULT_PEAK_HALF_WIDTH_NM,
        },
    ],
    "Ni": [
        {
            "label": "Ni_349.30",
            "centerNm": 349.30,
            "minNm": 349.30 - DEFAULT_PEAK_HALF_WIDTH_NM,
            "maxNm": 349.30 + DEFAULT_PEAK_HALF_WIDTH_NM,
        },
        {
            "label": "Ni_352.45",
            "centerNm": 352.45,
            "minNm": 352.45 - DEFAULT_PEAK_HALF_WIDTH_NM,
            "maxNm": 352.45 + DEFAULT_PEAK_HALF_WIDTH_NM,
        },
    ],
    "Mn": [
        {
            "label": "Mn_403.08_403.45",
            "centerNm": 403.265,
            "minNm": 403.08 - DEFAULT_PEAK_HALF_WIDTH_NM,
            "maxNm": 403.45 + DEFAULT_PEAK_HALF_WIDTH_NM,
        },
    ],
}

PEAK_SCALING_CSV_COLUMNS: Tuple[str, ...] = (
    "element",
    "line_label",
    "center_nm",
    "window_min_nm",
    "window_max_nm",
    "material_name",
    "family",
    "split_role",
    "certified_wt_pct",
    "measured_flux",
    "predicted_measured_flux",
    "relative_residual",
    "synthetic_flux",
    "predicted_synthetic_flux",
    "synthetic_relative_residual",
    "slope",
    "intercept",
    "pearson_r2",
    "summary_relative_residual",
    "synthetic_slope",
    "synthetic_intercept",
    "synthetic_pearson_r2",
    "synthetic_summary_relative_residual",
    "n_channels",
    "n_materials",
)


def _finite_float(value: Any, digits: Optional[int] = None, default: Optional[float] = 0.0) -> Optional[float]:
    """Convert value to a finite float (or default if NaN/Inf/None)."""
    if value is None:
        return default
    try:
        fval = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(fval):
        return default
    return round(fval, digits) if digits is not None else fval


def _is_float_column(col_name: Any) -> bool:
    """Return True if a CSV column name parses as a finite numeric wavelength."""
    try:
        val = float(str(col_name).strip())
        return math.isfinite(val)
    except (TypeError, ValueError):
        return False


def _build_conditioning_manifest(se_size: Optional[int] = None) -> Dict[str, Any]:
    """Build manifest overrides for condition_material, deferring to DEFAULT_MORPHOLOGICAL_SE_SIZE."""
    resolved_se = int(DEFAULT_MORPHOLOGICAL_SE_SIZE if se_size is None else se_size)
    return {
        "baselineCorrectionParams": {
            "structuringElementSize": resolved_se,
        }
    }


def _extract_conditioned_arrays(
    conditioned: ConditionedMaterial,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Extract (y_meas, sigma_mean, eval_mask, lit_mask) from ConditionedMaterial."""
    if hasattr(conditioned, "preprocessed_mean"):
        y_meas = np.asarray(conditioned.preprocessed_mean, dtype=np.float64)
    elif hasattr(conditioned, "mean_spectrum"):
        y_meas = np.asarray(conditioned.mean_spectrum, dtype=np.float64)
    else:
        y_meas = np.asarray(conditioned.y_mean, dtype=np.float64)

    lit_mask = np.asarray(
        conditioned.lit_mask if hasattr(conditioned, "lit_mask") else conditioned.lit_channel_mask,
        dtype=bool,
    )
    if hasattr(conditioned, "valid_mask") and conditioned.valid_mask is not None:
        valid_mask = np.asarray(conditioned.valid_mask, dtype=bool)
        eval_mask = valid_mask if np.any(valid_mask) else lit_mask
    else:
        eval_mask = lit_mask

    sigma_mean = np.asarray(conditioned.sigma_mean, dtype=np.float64)
    return y_meas, sigma_mean, eval_mask, lit_mask


def _align_synthetic_to_measured(
    wl_meas: np.ndarray,
    wl_synth: np.ndarray,
    y_synth: np.ndarray,
    wavelength_tol: float = 1e-6,
) -> Tuple[np.ndarray, np.ndarray]:
    """Align synthetic spectrum to measured wavelength grid if grids differ."""
    if wl_meas.size == wl_synth.size and wl_meas.size > 0:
        max_diff = float(np.max(np.abs(wl_meas - wl_synth)))
        if max_diff <= wavelength_tol:
            return np.asarray(y_synth, dtype=np.float64), wl_synth
    aligned = np.interp(wl_meas, wl_synth, np.asarray(y_synth, dtype=np.float64), left=0.0, right=0.0)
    return aligned, wl_meas


def _format_canonical_metrics(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Format canonical compute_spectral_metrics payload with finite JSON-safe values."""
    return {
        "rmse": _finite_float(raw.get("rmse"), 6, 0.0),
        "mae": _finite_float(raw.get("mae"), 6, 0.0),
        "nrmse_max": _finite_float(raw.get("nrmse_max"), 6, 0.0),
        "r2": _finite_float(raw.get("r2"), 6, 0.0),
        "pearson_r2": _finite_float(raw.get("pearson_r2"), 6, 0.0),
        "cosine_similarity": _finite_float(raw.get("cosine_similarity"), 6, 0.0),
        "reduced_chi2": _finite_float(raw.get("reduced_chi2"), 6, None),
        "normalization": str(raw.get("normalization", "none")),
        "n_valid": int(raw.get("n_valid", 0)),
    }


def _evaluate_canonical_spectrum_match(
    y_meas: np.ndarray,
    y_synth: np.ndarray,
    sigma_mean: np.ndarray,
    mask: np.ndarray,
    wl_meas: Optional[np.ndarray] = None,
    wl_synth: Optional[np.ndarray] = None,
    num_params: int = 0,
) -> Dict[str, Any]:
    """Evaluate all canonical metrics via match_metrics.compute_spectral_metrics."""
    if not np.any(mask):
        return {
            "rmse": 0.0,
            "mae": 0.0,
            "nrmse_max": 0.0,
            "r2": 0.0,
            "pearson_r2": 0.0,
            "cosine_similarity": 0.0,
            "reduced_chi2": None,
            "normalization": "none",
            "n_valid": 0,
        }

    variance = np.asarray(sigma_mean, dtype=np.float64) ** 2
    raw = compute_spectral_metrics(
        y_meas,
        y_synth,
        wavelengths_ref=wl_meas,
        wavelengths_pred=wl_synth,
        variance=variance,
        mask=mask,
        normalization="none",
        num_params=num_params,
    )
    return _format_canonical_metrics(raw)


def _summarize_metric_records(records: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate canonical metric dictionaries across materials without producing NaNs."""
    n_materials = len(records)
    summary: Dict[str, Any] = {
        "n_materials": n_materials,
        "mean": {},
        "median": {},
        "std": {},
        "min": {},
        "max": {},
    }
    for key in CANONICAL_METRIC_KEYS:
        vals = [
            float(rec[key])
            for rec in records.values()
            if rec.get(key) is not None and math.isfinite(float(rec[key]))
        ]
        if not vals:
            default_val = None if key == "reduced_chi2" else 0.0
            summary[key] = default_val
            summary["mean"][key] = default_val
            summary["median"][key] = default_val
            summary["std"][key] = default_val
            summary["min"][key] = default_val
            summary["max"][key] = default_val
            continue

        arr = np.asarray(vals, dtype=np.float64)
        mean_v = round(float(np.mean(arr)), 6)
        med_v = round(float(np.median(arr)), 6)
        std_v = round(float(np.std(arr, ddof=1)), 6) if arr.size >= 2 else 0.0
        min_v = round(float(np.min(arr)), 6)
        max_v = round(float(np.max(arr)), 6)

        summary[key] = mean_v
        summary["mean"][key] = mean_v
        summary["median"][key] = med_v
        summary["std"][key] = std_v
        summary["min"][key] = min_v
        summary["max"][key] = max_v

    return summary


def split_point_csvs(
    csv_paths: Sequence[str | Path],
    num_calib_points: int = 4,
) -> Tuple[List[Path], List[Path]]:
    """Split sorted per-material CSV paths into calibration points (1-4) and held-out point_5."""
    ordered = sorted((Path(p) for p in csv_paths), key=lambda p: p.name)
    if not ordered:
        return [], []
    if len(ordered) == 1:
        return [ordered[0]], []
    if len(ordered) <= num_calib_points:
        return ordered[:-1], [ordered[-1]]
    return ordered[:num_calib_points], [ordered[-1]]


def parse_composition_values(raw_comp: Dict[str, Any]) -> Dict[str, float]:
    """Resolve numeric, range ('lo:hi'), and balance ('#') element wt% entries."""
    resolved: Dict[str, float] = {}
    balance_elements: List[str] = []

    for elem, raw_val in raw_comp.items():
        el = str(elem).strip()
        if not el:
            continue
        if isinstance(raw_val, (int, float)):
            val = float(raw_val)
            if math.isfinite(val):
                resolved[el] = val
            continue
        txt = str(raw_val).strip()
        if txt == "#":
            balance_elements.append(el)
            continue
        if ":" in txt:
            parts = txt.split(":", 1)
            try:
                lo = float(parts[0].strip())
                hi = float(parts[1].strip())
                resolved[el] = 0.5 * (lo + hi)
                continue
            except ValueError:
                pass
        try:
            val = float(txt)
            if math.isfinite(val):
                resolved[el] = val
        except ValueError:
            pass

    if balance_elements:
        rem = max(0.0, 100.0 - sum(resolved.values()))
        share = rem / len(balance_elements)
        for el in balance_elements:
            resolved[el] = share

    return resolved


def parse_composition_string(comp_str: str) -> Dict[str, float]:
    """Parse synthetic CSV composition strings such as 'Fe-79.211;Cr-15.82_1.0_1e17'."""
    if not comp_str:
        return {}
    # Strip trailing plasma state suffix (_Te_Ne...) when present
    core = str(comp_str).strip()
    tokens = re.split(r"[;,]", core)
    parsed: Dict[str, float] = {}
    for tok in tokens:
        part = tok.strip()
        if "-" not in part:
            continue
        # Handle optional trailing _Te_Ne attached to the last element token
        part_clean = part.split("_")[0]
        el, val_str = part_clean.split("-", 1)
        el_clean = el.strip()
        if not el_clean:
            continue
        try:
            fval = float(val_str.strip())
            if math.isfinite(fval):
                parsed[el_clean] = fval
        except ValueError:
            continue
    return parsed


def load_reference_compositions(comp_path: str | Path) -> List[Dict[str, Any]]:
    """Load reference material metadata and resolved compositions from JSON."""
    p = Path(comp_path)
    raw = json.loads(p.read_text(encoding="utf-8"))
    records: List[Dict[str, Any]] = []
    for group in raw.get("materialCompositions", []):
        family = str(group.get("materialType", "Unknown")).strip()
        is_ref = bool(group.get("referenceMaterial", True))
        for mat in group.get("materials", []):
            name = str(mat.get("materialName", "")).strip()
            if not name:
                continue
            comp = parse_composition_values(mat.get("composition", {}))
            records.append(
                {
                    "materialName": name,
                    "family": family,
                    "referenceMaterial": is_ref,
                    "composition": comp,
                }
            )
    return records


def load_synthetic_master_csv(csv_path: str | Path) -> Dict[str, Any]:
    """Load synthetic master_dataset.csv grouped by material_grade_name."""
    p = Path(csv_path)
    df = pd.read_csv(p)
    if df.shape[1] < 4:
        raise ValueError(f"Synthetic master CSV {p} has too few columns ({df.shape[1]})")

    columns = list(df.columns)
    comp_col = columns[0]
    grade_col = "material_grade_name" if "material_grade_name" in columns else columns[-2]
    type_col = "material_type" if "material_type" in columns else columns[-1]

    wl_cols = [c for c in columns[1:] if _is_float_column(c)]
    if not wl_cols:
        raise ValueError(f"No numeric wavelength columns found in synthetic CSV: {p}")

    wl_set = set(wl_cols)
    meta_cols = {comp_col, grade_col, type_col}
    element_cols = [c for c in columns if c not in wl_set and c not in meta_cols]
    wavelengths = np.asarray([float(c) for c in wl_cols], dtype=np.float64)

    by_grade: Dict[str, Dict[str, Any]] = {}
    for _, row in df.iterrows():
        grade = str(row[grade_col]).strip()
        if not grade or grade.lower() == "nan":
            continue
        spec = row[wl_cols].to_numpy(dtype=np.float64)
        bucket = by_grade.setdefault(
            grade,
            {
                "materialName": grade,
                "family": str(row[type_col]).strip(),
                "spectra": [],
                "composition": {},
            },
        )
        bucket["spectra"].append(spec)
        if not bucket["composition"]:
            comp_from_cols: Dict[str, float] = {}
            for el_col in element_cols:
                try:
                    v = float(row[el_col])
                    if math.isfinite(v) and v > 0.0:
                        comp_from_cols[str(el_col).strip()] = v
                except (TypeError, ValueError):
                    pass
            if comp_from_cols:
                bucket["composition"] = comp_from_cols
            else:
                bucket["composition"] = parse_composition_string(str(row[comp_col]))

    for bucket in by_grade.values():
        stacked = np.vstack(bucket["spectra"])
        bucket["meanSpectrum"] = np.mean(stacked, axis=0)
        bucket["nRows"] = int(stacked.shape[0])

    return {
        "sourcePath": str(p),
        "wavelengths": wavelengths,
        "byGrade": by_grade,
    }


def _match_grade_key(candidates: Dict[str, Any], material_name: str) -> Optional[str]:
    """Match material_name against a dict keyed by grade name."""
    if material_name in candidates:
        return material_name
    low = material_name.lower()
    for key in candidates:
        if key.lower() == low:
            return key
    stripped = re.sub(r"^(ss)", "", low)
    for key in candidates:
        k_low = key.lower()
        if re.sub(r"^(ss)", "", k_low) == stripped:
            return key
        if k_low.startswith(low + "_"):
            return key
    return None


def _resolve_material_dir(measured_dir: Path, material_name: str) -> Optional[Path]:
    """Resolve per-material directory containing measured point CSVs."""
    direct = measured_dir / material_name
    if direct.is_dir():
        return direct
    low = material_name.lower()
    for child in sorted(measured_dir.iterdir()):
        if child.is_dir() and child.name.lower() == low:
            return child
    return None


def _select_window_channels(
    wavelengths: np.ndarray,
    min_nm: float,
    max_nm: float,
    center_nm: float,
    eval_mask: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Select boolean channel mask inside [min_nm, max_nm], respecting eval_mask when valid."""
    wl = np.asarray(wavelengths, dtype=np.float64)
    if wl.size == 0:
        return np.zeros(0, dtype=bool)
    base_mask = (wl >= float(min_nm)) & (wl <= float(max_nm))
    if not np.any(base_mask):
        # Allow nearest-channel match only when spectrum covers the line within 1.5 * half-width
        diffs = np.abs(wl - float(center_nm))
        nearest_idx = int(np.argmin(diffs))
        median_step = float(np.median(np.diff(wl))) if wl.size >= 2 else 1.0
        tol = max(0.5 * (max_nm - min_nm), 1.5 * abs(median_step))
        if diffs[nearest_idx] <= tol:
            base_mask = np.zeros(wl.size, dtype=bool)
            base_mask[nearest_idx] = True

    if eval_mask is not None and np.any(base_mask & eval_mask):
        return base_mask & eval_mask
    return base_mask


def _fit_linear_scaling(
    x_wt: Sequence[float],
    y_flux: Sequence[float],
) -> Dict[str, Any]:
    """Fit ordinary least-squares y_flux = slope * x_wt + intercept with finite edge handling."""
    n_pts = len(x_wt)
    if n_pts == 0:
        return {
            "slope": 0.0,
            "intercept": 0.0,
            "pearson_r2": 0.0,
            "relative_residual": 0.0,
            "predicted": [],
            "point_relative_residuals": [],
        }

    x = np.asarray(x_wt, dtype=np.float64)
    y = np.asarray(y_flux, dtype=np.float64)

    if n_pts < 2 or float(np.ptp(x)) <= EPSILON:
        intercept = float(np.mean(y))
        y_hat = np.full_like(y, intercept)
        rel_res_pts = (y - y_hat) / np.maximum(np.abs(y), EPSILON)
        summary_rel_res = float(np.sqrt(np.mean((y - y_hat) ** 2)) / max(float(np.mean(np.abs(y))), EPSILON))
        r2_val = 1.0 if (n_pts >= 2 and float(np.ptp(y)) <= EPSILON) else 0.0
        return {
            "slope": 0.0,
            "intercept": _finite_float(intercept, 6, 0.0),
            "pearson_r2": r2_val,
            "relative_residual": _finite_float(summary_rel_res, 6, 0.0),
            "predicted": [_finite_float(v, 6, 0.0) for v in y_hat],
            "point_relative_residuals": [_finite_float(v, 6, 0.0) for v in rel_res_pts],
        }

    x_mean = float(np.mean(x))
    y_mean = float(np.mean(y))
    dx = x - x_mean
    dy = y - y_mean
    ss_xx = float(np.sum(dx ** 2))
    ss_yy = float(np.sum(dy ** 2))
    slope = float(np.sum(dx * dy) / ss_xx)
    intercept = float(y_mean - slope * x_mean)
    y_hat = slope * x + intercept

    if ss_yy <= EPSILON:
        pearson_r2 = 1.0 if float(np.max(np.abs(dy))) <= EPSILON else 0.0
    else:
        corr = float(np.sum(dx * dy) / math.sqrt(ss_xx * ss_yy))
        pearson_r2 = float(min(max(corr * corr, 0.0), 1.0))

    rel_res_pts = (y - y_hat) / np.maximum(np.abs(y), EPSILON)
    rms_rel_res = float(np.sqrt(np.mean((y - y_hat) ** 2)) / max(float(np.mean(np.abs(y))), EPSILON))

    return {
        "slope": _finite_float(slope, 6, 0.0),
        "intercept": _finite_float(intercept, 6, 0.0),
        "pearson_r2": _finite_float(pearson_r2, 6, 0.0),
        "relative_residual": _finite_float(rms_rel_res, 6, 0.0),
        "predicted": [_finite_float(v, 6, 0.0) for v in y_hat],
        "point_relative_residuals": [_finite_float(v, 6, 0.0) for v in rel_res_pts],
    }


def compute_peak_scaling_validation(
    material_records: List[Dict[str, Any]],
    roi_specs: Optional[Dict[str, List[Dict[str, Any]]]] = None,
    peak_scaling_csv_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    """Quantify integrated conditioned ROI flux vs. certified wt% across diagnostic lines.

    Each item in ``material_records`` must contain:
      - ``materialName`` (str)
      - ``family`` (str)
      - ``splitRole`` (str, e.g., 'calibrated' or 'uncalibrated')
      - ``composition`` (Dict[str, float])
      - ``wavelengths`` (np.ndarray)
      - ``measuredSpectrum`` (np.ndarray, conditioned preprocessed_mean)
      - ``evalMask`` (Optional[np.ndarray] boolean mask)
      - ``syntheticSpectrum`` (Optional[np.ndarray])
    """
    specs = PEAK_SCALING_ROI_SPECS if roi_specs is None else roi_specs
    ordered_materials = sorted(
        material_records,
        key=lambda r: (str(r.get("family", "")), str(r.get("materialName", ""))),
    )

    elements_out: Dict[str, Any] = {}
    csv_rows: List[Dict[str, Any]] = []

    for element, line_specs in specs.items():
        lines_out: Dict[str, Any] = {}
        per_mat_total_meas: Dict[str, float] = {}
        per_mat_total_synth: Dict[str, float] = {}
        per_mat_meta: Dict[str, Dict[str, Any]] = {}

        for line in line_specs:
            label = str(line["label"])
            center_nm = float(line["centerNm"])
            min_nm = float(line["minNm"])
            max_nm = float(line["maxNm"])

            raw_points: List[Dict[str, Any]] = []
            n_channels_rep = 0

            for rec in ordered_materials:
                comp = rec.get("composition", {})
                wt_pct = float(comp.get(element, 0.0) or 0.0)
                if not math.isfinite(wt_pct) or wt_pct <= 0.0:
                    continue

                wl = np.asarray(rec["wavelengths"], dtype=np.float64)
                y_meas = np.asarray(rec["measuredSpectrum"], dtype=np.float64)
                eval_mask = rec.get("evalMask")
                if eval_mask is not None:
                    eval_mask = np.asarray(eval_mask, dtype=bool)
                chan_mask = _select_window_channels(wl, min_nm, max_nm, center_nm, eval_mask=eval_mask)
                n_ch = int(np.sum(chan_mask))
                if n_ch == 0:
                    continue
                n_channels_rep = max(n_channels_rep, n_ch)

                meas_flux = float(np.sum(y_meas[chan_mask]))
                y_synth_raw = rec.get("syntheticSpectrum")
                synth_flux = float(np.sum(np.asarray(y_synth_raw, dtype=np.float64)[chan_mask])) if y_synth_raw is not None else 0.0

                mat_name = str(rec["materialName"])
                fam_name = str(rec.get("family", "Unknown"))
                split_role = str(rec.get("splitRole", "calibrated"))

                raw_points.append(
                    {
                        "materialName": mat_name,
                        "family": fam_name,
                        "splitRole": split_role,
                        "certifiedWtPct": _finite_float(wt_pct, 6, 0.0),
                        "measuredFlux": _finite_float(meas_flux, 6, 0.0),
                        "syntheticFlux": _finite_float(synth_flux, 6, 0.0),
                        "nChannels": n_ch,
                    }
                )

                per_mat_total_meas[mat_name] = per_mat_total_meas.get(mat_name, 0.0) + meas_flux
                per_mat_total_synth[mat_name] = per_mat_total_synth.get(mat_name, 0.0) + synth_flux
                per_mat_meta[mat_name] = {
                    "materialName": mat_name,
                    "family": fam_name,
                    "splitRole": split_role,
                    "certifiedWtPct": _finite_float(wt_pct, 6, 0.0),
                }

            raw_points.sort(key=lambda pt: (pt["family"], pt["materialName"]))
            x_vals = [float(pt["certifiedWtPct"]) for pt in raw_points]
            y_meas_vals = [float(pt["measuredFlux"]) for pt in raw_points]
            y_synth_vals = [float(pt["syntheticFlux"]) for pt in raw_points]

            meas_fit = _fit_linear_scaling(x_vals, y_meas_vals)
            synth_fit = _fit_linear_scaling(x_vals, y_synth_vals)

            # Per-family regressions for multi-grade within-matrix linearity check
            by_family: Dict[str, Any] = {}
            fam_buckets: Dict[str, List[int]] = {}
            for idx, pt in enumerate(raw_points):
                fam_buckets.setdefault(pt["family"], []).append(idx)
            for fam, idxs in sorted(fam_buckets.items()):
                f_meas = _fit_linear_scaling([x_vals[i] for i in idxs], [y_meas_vals[i] for i in idxs])
                f_synth = _fit_linear_scaling([x_vals[i] for i in idxs], [y_synth_vals[i] for i in idxs])
                by_family[fam] = {
                    "n_materials": len(idxs),
                    "slope": f_meas["slope"],
                    "intercept": f_meas["intercept"],
                    "pearson_r2": f_meas["pearson_r2"],
                    "relative_residual": f_meas["relative_residual"],
                    "synthetic_slope": f_synth["slope"],
                    "synthetic_intercept": f_synth["intercept"],
                    "synthetic_pearson_r2": f_synth["pearson_r2"],
                    "synthetic_relative_residual": f_synth["relative_residual"],
                }

            points_out: List[Dict[str, Any]] = []
            for idx, pt in enumerate(raw_points):
                pred_m = meas_fit["predicted"][idx]
                rel_m = meas_fit["point_relative_residuals"][idx]
                pred_s = synth_fit["predicted"][idx]
                rel_s = synth_fit["point_relative_residuals"][idx]

                pt_entry = {
                    **pt,
                    "predictedMeasuredFlux": pred_m,
                    "relativeResidual": rel_m,
                    "predictedSyntheticFlux": pred_s,
                    "syntheticRelativeResidual": rel_s,
                }
                points_out.append(pt_entry)

                csv_rows.append(
                    {
                        "element": element,
                        "line_label": label,
                        "center_nm": _finite_float(center_nm, 4, 0.0),
                        "window_min_nm": _finite_float(min_nm, 4, 0.0),
                        "window_max_nm": _finite_float(max_nm, 4, 0.0),
                        "material_name": pt["materialName"],
                        "family": pt["family"],
                        "split_role": pt["splitRole"],
                        "certified_wt_pct": pt["certifiedWtPct"],
                        "measured_flux": pt["measuredFlux"],
                        "predicted_measured_flux": pred_m,
                        "relative_residual": rel_m,
                        "synthetic_flux": pt["syntheticFlux"],
                        "predicted_synthetic_flux": pred_s,
                        "synthetic_relative_residual": rel_s,
                        "slope": meas_fit["slope"],
                        "intercept": meas_fit["intercept"],
                        "pearson_r2": meas_fit["pearson_r2"],
                        "summary_relative_residual": meas_fit["relative_residual"],
                        "synthetic_slope": synth_fit["slope"],
                        "synthetic_intercept": synth_fit["intercept"],
                        "synthetic_pearson_r2": synth_fit["pearson_r2"],
                        "synthetic_summary_relative_residual": synth_fit["relative_residual"],
                        "n_channels": pt["nChannels"],
                        "n_materials": len(raw_points),
                    }
                )

            lines_out[label] = {
                "centerNm": _finite_float(center_nm, 4, 0.0),
                "minNm": _finite_float(min_nm, 4, 0.0),
                "maxNm": _finite_float(max_nm, 4, 0.0),
                "nChannels": n_channels_rep,
                "nMaterials": len(raw_points),
                "slope": meas_fit["slope"],
                "intercept": meas_fit["intercept"],
                "pearson_r2": meas_fit["pearson_r2"],
                "relative_residual": meas_fit["relative_residual"],
                "syntheticSlope": synth_fit["slope"],
                "syntheticIntercept": synth_fit["intercept"],
                "syntheticPearsonR2": synth_fit["pearson_r2"],
                "syntheticRelativeResidual": synth_fit["relative_residual"],
                "byFamily": by_family,
                "points": points_out,
            }

        # Element-level summary across summed diagnostic ROI flux per material
        sorted_mats = sorted(
            per_mat_meta.keys(),
            key=lambda m: (per_mat_meta[m]["family"], m),
        )
        sum_x = [float(per_mat_meta[m]["certifiedWtPct"]) for m in sorted_mats]
        sum_y_meas = [float(per_mat_total_meas[m]) for m in sorted_mats]
        sum_y_synth = [float(per_mat_total_synth[m]) for m in sorted_mats]
        elem_meas_fit = _fit_linear_scaling(sum_x, sum_y_meas)
        elem_synth_fit = _fit_linear_scaling(sum_x, sum_y_synth)

        elements_out[element] = {
            "element": element,
            "diagnosticWavelengthsNm": [float(l["centerNm"]) for l in line_specs],
            "summary": {
                "n_materials": len(sorted_mats),
                "n_lines": len(line_specs),
                "slope": elem_meas_fit["slope"],
                "intercept": elem_meas_fit["intercept"],
                "pearson_r2": elem_meas_fit["pearson_r2"],
                "relative_residual": elem_meas_fit["relative_residual"],
                "syntheticSlope": elem_synth_fit["slope"],
                "syntheticIntercept": elem_synth_fit["intercept"],
                "syntheticPearsonR2": elem_synth_fit["pearson_r2"],
                "syntheticRelativeResidual": elem_synth_fit["relative_residual"],
            },
            "lines": lines_out,
        }

    csv_written_path: Optional[str] = None
    if peak_scaling_csv_path is not None:
        csv_written_path = str(write_peak_scaling_csv(csv_rows, peak_scaling_csv_path))

    return {
        "roiSpecs": specs,
        "elements": elements_out,
        "csvPath": csv_written_path,
        "rowCount": len(csv_rows),
    }


def write_peak_scaling_csv(
    rows: List[Dict[str, Any]],
    output_csv_path: str | Path,
) -> Path:
    """Deterministically write element_peak_scaling.csv with fixed schema and ordering."""
    out_p = Path(output_csv_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    sorted_rows = sorted(
        rows,
        key=lambda r: (
            str(r.get("element", "")),
            float(r.get("center_nm", 0.0)),
            str(r.get("family", "")),
            str(r.get("material_name", "")),
        ),
    )
    with out_p.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(PEAK_SCALING_CSV_COLUMNS))
        writer.writeheader()
        for row in sorted_rows:
            clean_row = {col: row.get(col, 0.0) for col in PEAK_SCALING_CSV_COLUMNS}
            writer.writerow(clean_row)
    return out_p


def load_nist_dictionary(
    nist_paths: Dict[str, str],
    detector_wls: np.ndarray,
    legacy_rendering: bool = False,
    line_spread_sigma: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, List[Tuple[float, float]]]:
    """Load and resample NIST dictionary states into a (N_states, N_channels) matrix."""
    states = []
    state_keys = sorted(nist_paths.keys())
    for k in state_keys:
        parts = k.split("_")
        te = float(parts[0])
        ne = float(parts[1])
        states.append((te, ne))

    d_cols = []
    for k in state_keys:
        csv_p = nist_paths[k]
        df = pd.read_csv(csv_p)
        lam_src = df.iloc[:, 0].to_numpy(dtype=np.float64)
        s_src = df.iloc[:, 1].to_numpy(dtype=np.float64) * NIST_UNIT_SCALE

        if legacy_rendering:
            s_res = np.interp(detector_wls, lam_src, s_src, left=0.0, right=0.0)
        else:
            sigma_val = line_spread_sigma if line_spread_sigma is not None else 0.0
            s_res = resample_to_detector(lam_src, s_src, detector_wls, add_sigma_nm=sigma_val)

        d_cols.append(s_res)

    return np.array(d_cols, dtype=np.float64), states


def synthesize_spectrum(
    dictionary: np.ndarray,
    states: List[Tuple[float, float]],
    plasma_zones: List[Dict[str, Any]],
    scale_factor: float,
    spectral_response: np.ndarray,
) -> np.ndarray:
    """Synthesize RTE spectrum from dictionary, zones, scale, and response."""
    p_channels = dictionary.shape[1]
    if len(plasma_zones) == 0:
        return np.zeros(p_channels, dtype=np.float64)

    zone_spectra: List[np.ndarray] = []
    zone_specs: List[PlasmaZoneSpec] = []
    for z in plasma_zones:
        tez = float(z["Te"])
        nez = float(z["Ne"])
        diffs = [abs(s[0] - tez) + abs(np.log10(s[1]) - np.log10(nez)) for s in states]
        idxz = int(np.argmin(diffs))
        zone_spectra.append(dictionary[idxz])
        zone_specs.append(PlasmaZoneSpec.from_dict(z))

    i_rad = apply_multi_zone_rte(zone_spectra, zone_specs)
    i_det = apply_response_and_scale(i_rad, spectral_response, scale_factor, emission_scale="absolute")
    return np.maximum(i_det, 0.0)


def evaluate_material_match(
    conditioned: ConditionedMaterial,
    dictionary: np.ndarray,
    states: List[Tuple[float, float]],
    plasma_zones: List[Dict[str, Any]],
    scale_factor: float,
    spectral_response: np.ndarray,
    rois: List[Dict[str, Any]],
    union_channel_indices: List[int],
) -> Dict[str, Any]:
    """Evaluate spectral match metrics on a conditioned measurement."""
    y_meas, sigma_mean, eval_mask, lit_mask_arr = _extract_conditioned_arrays(conditioned)
    y_synth = synthesize_spectrum(
        dictionary=dictionary,
        states=states,
        plasma_zones=plasma_zones,
        scale_factor=scale_factor,
        spectral_response=spectral_response,
    )

    # Sub-bin sums
    sub_meas = []
    sub_synth = []
    sub_vars = []
    prone_flags = []
    dominant_elements = []

    for r in rois:
        is_prone = bool(r.get("selfAbsorptionProne", False))
        dom_el = str(r.get("dominantElement", ""))
        sub_bins = r.get("subBins") or [r.get("channelIndices", [])]

        for sb in sub_bins:
            if len(sb) == 0:
                continue
            idx = np.array(sb, dtype=np.int64)
            c_meas = float(np.sum(y_meas[idx]))
            c_synth = float(np.sum(y_synth[idx]))

            var_dict = compute_sub_bin_variances(
                channels=list(sb),
                mean_spectrum=y_meas,
                sigma_mean=sigma_mean,
            )
            v_b = float(var_dict.get("sigma_sq", var_dict.get("total_var", 1.0)))

            sub_meas.append(c_meas)
            sub_synth.append(c_synth)
            sub_vars.append(v_b)
            prone_flags.append(is_prone)
            dominant_elements.append(dom_el)

    sub_meas_arr = np.array(sub_meas, dtype=np.float64)
    sub_synth_arr = np.array(sub_synth, dtype=np.float64)
    sub_vars_arr = np.array(sub_vars, dtype=np.float64)

    # Reduced chi2 via canonical compute_spectral_metrics (normalization="none")
    if len(sub_meas_arr) > 0:
        chi2_res = compute_spectral_metrics(
            sub_meas_arr,
            sub_synth_arr,
            variance=sub_vars_arr,
            normalization="none",
            num_params=0,
        )
        chi2_red = float(chi2_res["reduced_chi2"] or 0.0)
    else:
        chi2_red = 0.0

    # ROI R^2 and RMSE (nrmse_max under normalization="none" + raw rmse)
    roi_mask = np.zeros(len(y_meas), dtype=bool)
    if union_channel_indices:
        roi_mask[np.asarray(union_channel_indices, dtype=np.int64)] = True
    if np.any(roi_mask):
        roi_metrics = compute_spectral_metrics(
            y_meas,
            y_synth,
            variance=sigma_mean ** 2,
            mask=roi_mask,
            normalization="none",
        )
        roi_r2 = float(roi_metrics["r2"])
        roi_rmse = float(roi_metrics["nrmse_max"])
        roi_rmse_raw = float(roi_metrics["rmse"])
        roi_canonical = _format_canonical_metrics(roi_metrics)
    else:
        roi_r2, roi_rmse, roi_rmse_raw = 0.0, 0.0, 0.0
        roi_canonical = _evaluate_canonical_spectrum_match(y_meas, y_synth, sigma_mean, roi_mask)

    # Whole-spectrum R^2 and RMSE (nrmse_max under normalization="none" + raw rmse)
    if np.any(lit_mask_arr):
        whole_metrics = compute_spectral_metrics(
            y_meas,
            y_synth,
            variance=sigma_mean ** 2,
            mask=lit_mask_arr,
            normalization="none",
        )
        whole_r2 = float(whole_metrics["r2"])
        whole_rmse = float(whole_metrics["nrmse_max"])
        whole_rmse_raw = float(whole_metrics["rmse"])
    else:
        whole_r2, whole_rmse, whole_rmse_raw = 0.0, 0.0, 0.0

    canonical_metrics = _evaluate_canonical_spectrum_match(
        y_meas=y_meas,
        y_synth=y_synth,
        sigma_mean=sigma_mean,
        mask=eval_mask,
        wl_meas=getattr(conditioned, "wavelengths", None),
        wl_synth=getattr(conditioned, "wavelengths", None),
    )

    residuals_dist = calculate_sub_bin_residuals(sub_meas_arr, sub_synth_arr, prone_flags)
    parity_table = calculate_element_parity_table(dominant_elements, sub_meas_arr, sub_synth_arr)

    return {
        "roiChi2Reduced": round(chi2_red, 4),
        "roiRSquared": round(roi_r2, 6),
        "roiRmse": round(roi_rmse, 6),
        "roiRmseRaw": round(roi_rmse_raw, 6),
        "wholeSpectrumRSquared": round(whole_r2, 6),
        "wholeSpectrumRmse": round(whole_rmse, 6),
        "wholeSpectrumRmseRaw": round(whole_rmse_raw, 6),
        "canonicalMetrics": canonical_metrics,
        "roiCanonicalMetrics": roi_canonical,
        "subBinResiduals": residuals_dist,
        "elementParity": parity_table,
        "syntheticSpectrum": y_synth,
    }


def run_ablation_fits(
    conditioned: ConditionedMaterial,
    dictionary: np.ndarray,
    dict_legacy: np.ndarray,
    states: List[Tuple[float, float]],
    plasma_zones: List[Dict[str, Any]],
    scale_factor: float,
    spectral_response: np.ndarray,
    rois: List[Dict[str, Any]],
    union_channel_indices: List[int],
) -> Dict[str, Dict[str, float]]:
    """Run three ablations: flat response, no absorption, legacy rendering."""
    flat_response = np.ones_like(spectral_response)
    flat_fit = evaluate_material_match(
        conditioned=conditioned,
        dictionary=dictionary,
        states=states,
        plasma_zones=plasma_zones,
        scale_factor=scale_factor,
        spectral_response=flat_response,
        rois=rois,
        union_channel_indices=union_channel_indices,
    )

    zones_no_abs = []
    for z in plasma_zones:
        z_copy = dict(z)
        z_copy["kAbsorption"] = 0.0
        zones_no_abs.append(z_copy)

    no_abs_fit = evaluate_material_match(
        conditioned=conditioned,
        dictionary=dictionary,
        states=states,
        plasma_zones=zones_no_abs,
        scale_factor=scale_factor,
        spectral_response=spectral_response,
        rois=rois,
        union_channel_indices=union_channel_indices,
    )

    legacy_fit = evaluate_material_match(
        conditioned=conditioned,
        dictionary=dict_legacy,
        states=states,
        plasma_zones=plasma_zones,
        scale_factor=scale_factor,
        spectral_response=spectral_response,
        rois=rois,
        union_channel_indices=union_channel_indices,
    )

    return {
        "flatResponse": {
            "roiChi2Reduced": flat_fit["roiChi2Reduced"],
            "roiRSquared": flat_fit["roiRSquared"],
            "roiRmse": flat_fit["roiRmse"],
            "wholeSpectrumRSquared": flat_fit["wholeSpectrumRSquared"],
            "wholeSpectrumRmse": flat_fit["wholeSpectrumRmse"],
        },
        "noAbsorption": {
            "roiChi2Reduced": no_abs_fit["roiChi2Reduced"],
            "roiRSquared": no_abs_fit["roiRSquared"],
            "roiRmse": no_abs_fit["roiRmse"],
            "wholeSpectrumRSquared": no_abs_fit["wholeSpectrumRSquared"],
            "wholeSpectrumRmse": no_abs_fit["wholeSpectrumRmse"],
        },
        "legacyRendering": {
            "roiChi2Reduced": legacy_fit["roiChi2Reduced"],
            "roiRSquared": legacy_fit["roiRSquared"],
            "roiRmse": legacy_fit["roiRmse"],
            "wholeSpectrumRSquared": legacy_fit["wholeSpectrumRSquared"],
            "wholeSpectrumRmse": legacy_fit["wholeSpectrumRmse"],
        },
    }


def _resolve_peak_csv_path(
    output_report_path: Optional[str | Path],
    peak_scaling_csv_path: Optional[str | Path],
) -> Optional[Path]:
    """Determine element_peak_scaling.csv path from explicit flag or --output parent dir."""
    if peak_scaling_csv_path is not None:
        return Path(peak_scaling_csv_path)
    if output_report_path is not None:
        return Path(output_report_path).parent / "element_peak_scaling.csv"
    return None


def _resolve_family_rois(
    fam_rois_obj: Any,
) -> Tuple[List[Dict[str, Any]], List[int]]:
    """Extract (rois_list, union_channel_indices) from a family ROIs entry."""
    if isinstance(fam_rois_obj, dict):
        rois_list = fam_rois_obj.get("rois") or fam_rois_obj.get("regionsOfInterest", [])
        union_chans = fam_rois_obj.get("unionChannelIndices", [])
    else:
        rois_list = fam_rois_obj or []
        union_chans = []

    if not union_chans and rois_list:
        union_set = set()
        for r in rois_list:
            for idx in r.get("channelIndices", []):
                union_set.add(idx)
        union_chans = sorted(union_set)
    return rois_list, union_chans


def generate_match_report(
    manifest_path: str,
    profile_path: str,
    rois_path: str,
    output_report_path: Optional[str] = None,
    peak_scaling_csv_path: Optional[str] = None,
    uncalibrated_grades: Optional[Sequence[str]] = None,
    se_size: Optional[int] = None,
) -> Dict[str, Any]:
    """Generate spectralMatchReport.json covering holdout, splits, ablations, and peak scaling."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    profile = json.loads(Path(profile_path).read_text(encoding="utf-8"))
    rois_json = json.loads(Path(rois_path).read_text(encoding="utf-8"))

    detector_wls = np.array(profile["wavelengths"], dtype=np.float64)
    spectral_response = np.array(profile["spectralResponse"], dtype=np.float64)
    line_spread_sigma = np.array(
        profile.get("lineSpreadAddSigmaNm", [0.0] * len(detector_wls)),
        dtype=np.float64,
    )

    uncal_set = set(str(g) for g in (uncalibrated_grades if uncalibrated_grades is not None else DEFAULT_UNCALIBRATED_GRADES))
    validation_mats = set(str(m) for m in manifest.get("validationMaterials", []))
    uncal_set.update(str(m) for m in manifest.get("uncalibratedGrades", []))

    family_profiles = profile.get("materialFamilyProfiles", {})
    family_rois_map = rois_json.get("materialFamilyRois") or rois_json.get("families") or {}
    cond_manifest = _build_conditioning_manifest(se_size=se_size)

    materials_report: Dict[str, Any] = {}
    family_r2_scores: Dict[str, List[float]] = {}
    family_rmse_scores: Dict[str, List[float]] = {}
    family_legacy_r2: Dict[str, List[float]] = {}

    calib_split_metrics: Dict[str, Dict[str, Any]] = {}
    point5_split_metrics: Dict[str, Dict[str, Any]] = {}
    uncal_split_metrics: Dict[str, Dict[str, Any]] = {}
    peak_scaling_records: List[Dict[str, Any]] = []

    for family_name, mat_list in manifest.get("materialFamilies", {}).items():
        fam_profile = family_profiles.get(family_name, {})
        plasma_zones = fam_profile.get("plasmaZones", [])
        fam_scale = float(fam_profile.get("scaleFactor", 1.0))
        rois_list, union_chans = _resolve_family_rois(family_rois_map.get(family_name, {}))

        for mat in mat_list:
            mat_name = str(mat.get("materialName", ""))
            measured_csvs = list(mat.get("measuredCsvPaths", []))
            holdout_csvs = list(mat.get("holdoutCsvPaths", []))
            is_val = mat_name in validation_mats
            is_uncal = mat_name in uncal_set or (is_val and not measured_csvs)

            # Preserve legacy behavior for primary materials list:
            # process materials with holdout CSVs, validation materials, or measured CSVs
            if not holdout_csvs and not is_val and not measured_csvs:
                continue

            csvs_to_test = holdout_csvs if holdout_csvs else measured_csvs
            if not csvs_to_test:
                continue

            cond_primary = condition_material(csv_paths=csvs_to_test, manifest=cond_manifest)

            nist_paths = mat.get("nistGridCsvPaths", {})
            dictionary, states = load_nist_dictionary(
                nist_paths=nist_paths,
                detector_wls=detector_wls,
                legacy_rendering=False,
                line_spread_sigma=line_spread_sigma,
            )
            dict_legacy, _ = load_nist_dictionary(
                nist_paths=nist_paths,
                detector_wls=detector_wls,
                legacy_rendering=True,
            )

            mat_scale = float(fam_profile.get("materialScaleFactors", {}).get(mat_name, fam_scale))
            primary_eval = evaluate_material_match(
                conditioned=cond_primary,
                dictionary=dictionary,
                states=states,
                plasma_zones=plasma_zones,
                scale_factor=mat_scale,
                spectral_response=spectral_response,
                rois=rois_list,
                union_channel_indices=union_chans,
            )
            synth_primary = primary_eval.pop("syntheticSpectrum")

            ablations = run_ablation_fits(
                conditioned=cond_primary,
                dictionary=dictionary,
                dict_legacy=dict_legacy,
                states=states,
                plasma_zones=plasma_zones,
                scale_factor=mat_scale,
                spectral_response=spectral_response,
                rois=rois_list,
                union_channel_indices=union_chans,
            )

            mat_splits: Dict[str, Any] = {}
            if measured_csvs and not is_uncal:
                cond_calib = (
                    cond_primary
                    if csvs_to_test == measured_csvs
                    else condition_material(csv_paths=measured_csvs, manifest=cond_manifest)
                )
                y_c, sig_c, mask_c, _ = _extract_conditioned_arrays(cond_calib)
                calib_metrics = _evaluate_canonical_spectrum_match(
                    y_meas=y_c,
                    y_synth=synth_primary,
                    sigma_mean=sig_c,
                    mask=mask_c,
                    wl_meas=cond_calib.wavelengths,
                    wl_synth=detector_wls,
                )
                calib_split_metrics[mat_name] = calib_metrics
                mat_splits["calibration_points"] = calib_metrics

            if holdout_csvs and not is_uncal:
                y_h, sig_h, mask_h, _ = _extract_conditioned_arrays(cond_primary)
                hold_metrics = _evaluate_canonical_spectrum_match(
                    y_meas=y_h,
                    y_synth=synth_primary,
                    sigma_mean=sig_h,
                    mask=mask_h,
                    wl_meas=cond_primary.wavelengths,
                    wl_synth=detector_wls,
                )
                point5_split_metrics[mat_name] = hold_metrics
                mat_splits["heldout_point_5"] = hold_metrics

            if is_uncal:
                all_uncal_csvs = measured_csvs + [p for p in holdout_csvs if p not in measured_csvs]
                cond_uncal = (
                    cond_primary
                    if all_uncal_csvs == csvs_to_test
                    else condition_material(csv_paths=all_uncal_csvs, manifest=cond_manifest)
                )
                y_u, sig_u, mask_u, _ = _extract_conditioned_arrays(cond_uncal)
                uncal_metrics = _evaluate_canonical_spectrum_match(
                    y_meas=y_u,
                    y_synth=synth_primary,
                    sigma_mean=sig_u,
                    mask=mask_u,
                    wl_meas=cond_uncal.wavelengths,
                    wl_synth=detector_wls,
                )
                uncal_split_metrics[mat_name] = uncal_metrics
                mat_splits["uncalibrated_grades"] = uncal_metrics

            materials_report[mat_name] = {
                "family": family_name,
                "isValidationMaterial": is_val,
                "isUncalibratedGrade": is_uncal,
                "numHoldoutPoints": len(csvs_to_test),
                "primaryFit": primary_eval,
                "ablations": ablations,
                "splits": mat_splits,
            }

            family_r2_scores.setdefault(family_name, []).append(primary_eval["roiRSquared"])
            family_rmse_scores.setdefault(family_name, []).append(primary_eval["roiRmse"])
            family_legacy_r2.setdefault(family_name, []).append(ablations["legacyRendering"]["roiRSquared"])

            comp_raw = mat.get("composition") or mat.get("compositionMap") or {}
            comp_resolved = parse_composition_values(comp_raw)
            if comp_resolved:
                all_csvs = measured_csvs + [p for p in holdout_csvs if p not in measured_csvs]
                cond_all = (
                    cond_primary
                    if all_csvs == csvs_to_test
                    else condition_material(csv_paths=all_csvs, manifest=cond_manifest)
                )
                y_all, _, mask_all, _ = _extract_conditioned_arrays(cond_all)
                peak_scaling_records.append(
                    {
                        "materialName": mat_name,
                        "family": family_name,
                        "splitRole": "uncalibrated" if is_uncal else "calibrated",
                        "composition": comp_resolved,
                        "wavelengths": cond_all.wavelengths,
                        "measuredSpectrum": y_all,
                        "evalMask": mask_all,
                        "syntheticSpectrum": synth_primary,
                    }
                )

    family_summary = {}
    for fam, r2s in family_r2_scores.items():
        family_summary[fam] = {
            "meanRoiRSquared": round(float(np.mean(r2s)), 6),
            "meanRoiRmse": round(float(np.mean(family_rmse_scores[fam])), 6),
            "meanLegacyRoiRSquared": round(float(np.mean(family_legacy_r2[fam])), 6),
        }

    peak_csv_resolved = _resolve_peak_csv_path(output_report_path, peak_scaling_csv_path)
    peak_scaling_block = compute_peak_scaling_validation(
        material_records=peak_scaling_records,
        peak_scaling_csv_path=peak_csv_resolved,
    )

    report = {
        "schemaVersion": "1.0.0",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "seSize": int(DEFAULT_MORPHOLOGICAL_SE_SIZE if se_size is None else se_size),
        "materials": materials_report,
        "familySummary": family_summary,
        "splits": {
            "calibration_points": {
                "summary": _summarize_metric_records(calib_split_metrics),
                "perMaterial": calib_split_metrics,
            },
            "heldout_point_5": {
                "summary": _summarize_metric_records(point5_split_metrics),
                "perMaterial": point5_split_metrics,
            },
            "uncalibrated_grades": {
                "summary": _summarize_metric_records(uncal_split_metrics),
                "perMaterial": uncal_split_metrics,
            },
        },
        "peakScalingValidation": peak_scaling_block,
    }

    if output_report_path:
        out_p = Path(output_report_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, indent=2), encoding="utf-8")
        logger.info(f"Match report written to {out_p.resolve()}")

    return report


def generate_synthetic_match_report(
    measured_dir: str | Path,
    synthetic_csv: str | Path,
    compositions_path: Optional[str | Path] = None,
    output_report_path: Optional[str | Path] = None,
    peak_scaling_csv_path: Optional[str | Path] = None,
    rois_path: Optional[str | Path] = None,
    uncalibrated_grades: Optional[Sequence[str]] = None,
    se_size: Optional[int] = None,
    num_calib_points: int = 4,
) -> Dict[str, Any]:
    """Validate synthetic master_dataset.csv against measured reference directories.

    Emits canonical metrics across:
      - calibration_points (points 1-4 per material),
      - heldout_point_5 (5th/last spatial point CSV per material), and
      - uncalibrated_grades (555, 556 by default),
    plus peakScalingValidation & element_peak_scaling.csv for Cr, Pb, Cu, Ni, and Mn.
    """
    meas_root = Path(measured_dir)
    if not meas_root.is_dir():
        raise FileNotFoundError(f"Measured directory not found: {meas_root}")

    synth_data = load_synthetic_master_csv(synthetic_csv)
    wl_synth = synth_data["wavelengths"]
    by_grade = synth_data["byGrade"]

    if compositions_path is not None and Path(compositions_path).is_file():
        comp_records = load_reference_compositions(compositions_path)
    else:
        comp_records = [
            {
                "materialName": grade,
                "family": rec["family"],
                "referenceMaterial": True,
                "composition": rec["composition"],
            }
            for grade, rec in sorted(by_grade.items())
        ]

    family_rois_map: Dict[str, Any] = {}
    if rois_path is not None and Path(rois_path).is_file():
        rois_json = json.loads(Path(rois_path).read_text(encoding="utf-8"))
        family_rois_map = rois_json.get("materialFamilyRois") or rois_json.get("families") or {}

    uncal_set = set(
        str(g) for g in (uncalibrated_grades if uncalibrated_grades is not None else DEFAULT_UNCALIBRATED_GRADES)
    )
    cond_manifest = _build_conditioning_manifest(se_size=se_size)

    materials_report: Dict[str, Any] = {}
    calib_split_metrics: Dict[str, Dict[str, Any]] = {}
    point5_split_metrics: Dict[str, Dict[str, Any]] = {}
    uncal_split_metrics: Dict[str, Dict[str, Any]] = {}
    family_r2_scores: Dict[str, List[float]] = {}
    family_rmse_scores: Dict[str, List[float]] = {}
    peak_scaling_records: List[Dict[str, Any]] = []

    for rec in sorted(comp_records, key=lambda r: (r["family"], r["materialName"])):
        mat_name = rec["materialName"]
        family_name = rec["family"]
        grade_key = _match_grade_key(by_grade, mat_name)
        mat_dir = _resolve_material_dir(meas_root, mat_name)
        if grade_key is None or mat_dir is None:
            continue

        csv_files = sorted(mat_dir.glob("*.csv"), key=lambda p: p.name)
        if not csv_files:
            continue

        synth_entry = by_grade[grade_key]
        y_synth_raw = np.asarray(synth_entry["meanSpectrum"], dtype=np.float64)
        # Prefer synthetic CSV's exact element percentages if reference composition used ranges/balance
        comp_resolved = dict(rec["composition"])
        for el, val in synth_entry.get("composition", {}).items():
            if el not in comp_resolved or comp_resolved[el] <= 0.0:
                comp_resolved[el] = val

        is_uncal = mat_name in uncal_set
        calib_csvs, point5_csvs = split_point_csvs(csv_files, num_calib_points=num_calib_points)

        cond_all = condition_material(csv_paths=csv_files, manifest=cond_manifest)
        y_all, sig_all, mask_all, _ = _extract_conditioned_arrays(cond_all)
        y_synth_aligned, wl_synth_aligned = _align_synthetic_to_measured(
            cond_all.wavelengths, wl_synth, y_synth_raw
        )

        overall_metrics = _evaluate_canonical_spectrum_match(
            y_meas=y_all,
            y_synth=y_synth_aligned,
            sigma_mean=sig_all,
            mask=mask_all,
            wl_meas=cond_all.wavelengths,
            wl_synth=wl_synth_aligned,
        )

        mat_splits: Dict[str, Any] = {}
        if not is_uncal and calib_csvs:
            cond_calib = (
                cond_all
                if calib_csvs == csv_files
                else condition_material(csv_paths=calib_csvs, manifest=cond_manifest)
            )
            y_c, sig_c, mask_c, _ = _extract_conditioned_arrays(cond_calib)
            y_sc, wl_sc = _align_synthetic_to_measured(cond_calib.wavelengths, wl_synth, y_synth_raw)
            m_calib = _evaluate_canonical_spectrum_match(
                y_meas=y_c,
                y_synth=y_sc,
                sigma_mean=sig_c,
                mask=mask_c,
                wl_meas=cond_calib.wavelengths,
                wl_synth=wl_sc,
            )
            calib_split_metrics[mat_name] = m_calib
            mat_splits["calibration_points"] = m_calib

        if point5_csvs:
            cond_p5 = condition_material(csv_paths=point5_csvs, manifest=cond_manifest)
            y_5, sig_5, mask_5, _ = _extract_conditioned_arrays(cond_p5)
            y_s5, wl_s5 = _align_synthetic_to_measured(cond_p5.wavelengths, wl_synth, y_synth_raw)
            m_p5 = _evaluate_canonical_spectrum_match(
                y_meas=y_5,
                y_synth=y_s5,
                sigma_mean=sig_5,
                mask=mask_5,
                wl_meas=cond_p5.wavelengths,
                wl_synth=wl_s5,
            )
            mat_splits["heldout_point_5"] = m_p5
            if not is_uncal:
                point5_split_metrics[mat_name] = m_p5

        if is_uncal:
            uncal_split_metrics[mat_name] = overall_metrics
            mat_splits["uncalibrated_grades"] = overall_metrics

        # Optional ROI canonical metrics if regionsOfInterest.json was supplied
        roi_canonical: Optional[Dict[str, Any]] = None
        if family_rois_map:
            fam_key = _match_grade_key(family_rois_map, family_name) or _match_grade_key(
                family_rois_map, family_name.replace(" ", "_")
            )
            if fam_key:
                _, union_chans = _resolve_family_rois(family_rois_map[fam_key])
                if union_chans:
                    roi_mask = np.zeros(len(y_all), dtype=bool)
                    valid_idx = [i for i in union_chans if 0 <= i < len(y_all)]
                    if valid_idx:
                        roi_mask[np.asarray(valid_idx, dtype=np.int64)] = True
                        roi_canonical = _evaluate_canonical_spectrum_match(
                            y_meas=y_all,
                            y_synth=y_synth_aligned,
                            sigma_mean=sig_all,
                            mask=roi_mask & mask_all if np.any(roi_mask & mask_all) else roi_mask,
                            wl_meas=cond_all.wavelengths,
                            wl_synth=wl_synth_aligned,
                        )

        materials_report[mat_name] = {
            "family": family_name,
            "isUncalibratedGrade": is_uncal,
            "isValidationMaterial": is_uncal,
            "numPointCsvs": len(csv_files),
            "numCalibPoints": len(calib_csvs) if not is_uncal else 0,
            "numHoldoutPoints": len(point5_csvs),
            "numSyntheticRows": int(synth_entry["nRows"]),
            "canonicalMetrics": overall_metrics,
            "roiCanonicalMetrics": roi_canonical,
            "splits": mat_splits,
        }

        family_r2_scores.setdefault(family_name, []).append(float(overall_metrics["r2"]))
        family_rmse_scores.setdefault(family_name, []).append(float(overall_metrics["nrmse_max"]))

        peak_scaling_records.append(
            {
                "materialName": mat_name,
                "family": family_name,
                "splitRole": "uncalibrated" if is_uncal else "calibrated",
                "composition": comp_resolved,
                "wavelengths": cond_all.wavelengths,
                "measuredSpectrum": y_all,
                "evalMask": mask_all,
                "syntheticSpectrum": y_synth_aligned,
            }
        )

    family_summary = {}
    for fam, r2s in sorted(family_r2_scores.items()):
        family_summary[fam] = {
            "meanRoiRSquared": round(float(np.mean(r2s)), 6),
            "meanRoiRmse": round(float(np.mean(family_rmse_scores[fam])), 6),
            "meanWholeSpectrumRSquared": round(float(np.mean(r2s)), 6),
            "meanWholeSpectrumNrmseMax": round(float(np.mean(family_rmse_scores[fam])), 6),
        }

    peak_csv_resolved = _resolve_peak_csv_path(output_report_path, peak_scaling_csv_path)
    peak_scaling_block = compute_peak_scaling_validation(
        material_records=peak_scaling_records,
        peak_scaling_csv_path=peak_csv_resolved,
    )

    report = {
        "schemaVersion": "1.0.0",
        "mode": "synthetic_dataset_validation",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "seSize": int(DEFAULT_MORPHOLOGICAL_SE_SIZE if se_size is None else se_size),
        "syntheticCsv": str(synthetic_csv),
        "measuredDir": str(measured_dir),
        "materials": materials_report,
        "familySummary": family_summary,
        "splits": {
            "calibration_points": {
                "summary": _summarize_metric_records(calib_split_metrics),
                "perMaterial": calib_split_metrics,
            },
            "heldout_point_5": {
                "summary": _summarize_metric_records(point5_split_metrics),
                "perMaterial": point5_split_metrics,
            },
            "uncalibrated_grades": {
                "summary": _summarize_metric_records(uncal_split_metrics),
                "perMaterial": uncal_split_metrics,
            },
        },
        "peakScalingValidation": peak_scaling_block,
    }

    if output_report_path:
        out_p = Path(output_report_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, indent=2), encoding="utf-8")
        logger.info(f"Synthetic match report written to {out_p.resolve()}")

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate LIBS Spectral Match Validation Report")
    parser.add_argument("--measured-dir", default=None, help="Directory of per-material measured point CSV folders")
    parser.add_argument("--synthetic-csv", default=None, help="Path to synthetic master_dataset.csv")
    parser.add_argument("--compositions", default=None, help="Path to reference_compositions.json")
    parser.add_argument("--manifest", default="temp/calibration_manifest.json", help="Path to manifest JSON")
    parser.add_argument("--profile", default="conf/instrument_profile.json", help="Path to instrument profile JSON")
    parser.add_argument("--rois", default="data/regionsOfInterest.json", help="Path to ROIs JSON")
    parser.add_argument("--output", default="data/spectralMatchReport.json", help="Output path for match report")
    parser.add_argument(
        "--peak-scaling-csv",
        default=None,
        help="Optional output path for element_peak_scaling.csv (defaults alongside --output)",
    )
    parser.add_argument(
        "--uncalibrated-grades",
        nargs="*",
        default=list(DEFAULT_UNCALIBRATED_GRADES),
        help="Material grades treated as uncalibrated holdouts (default: 555 556)",
    )
    parser.add_argument(
        "--se-size",
        type=int,
        default=None,
        help="Optional morphological structuring element size override (defaults to DEFAULT_MORPHOLOGICAL_SE_SIZE)",
    )
    parser.add_argument(
        "--num-calib-points",
        type=int,
        default=4,
        help="Number of leading point CSVs per material assigned to calibration_points (default: 4)",
    )
    args = parser.parse_args()

    if args.measured_dir or args.synthetic_csv:
        if not args.measured_dir or not args.synthetic_csv:
            parser.error("--measured-dir and --synthetic-csv must both be provided together")
        generate_synthetic_match_report(
            measured_dir=args.measured_dir,
            synthetic_csv=args.synthetic_csv,
            compositions_path=args.compositions,
            output_report_path=args.output,
            peak_scaling_csv_path=args.peak_scaling_csv,
            rois_path=args.rois if args.rois and Path(args.rois).is_file() else None,
            uncalibrated_grades=args.uncalibrated_grades,
            se_size=args.se_size,
            num_calib_points=args.num_calib_points,
        )
    else:
        generate_match_report(
            manifest_path=args.manifest,
            profile_path=args.profile,
            rois_path=args.rois,
            output_report_path=args.output,
            peak_scaling_csv_path=args.peak_scaling_csv,
            uncalibrated_grades=args.uncalibrated_grades,
            se_size=args.se_size,
        )


if __name__ == "__main__":
    main()
