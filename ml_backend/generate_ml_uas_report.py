"""
Slinga Flood EWS — ML UAS & Journal Evaluation Script (Final Polished Version)
Generates:
  1. Complete text & CSV evaluation report (MAE, RMSE, R², LOGO CV, per-cycle variance,
     ablation study, 3x3 confusion matrices, per-class Precision/Recall/F1, tree depth study)
  2. Publication-ready 300-DPI figures saved to ./journal_outputs/
"""

from pathlib import Path
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.linear_model import LinearRegression
from sklearn.tree import DecisionTreeClassifier, plot_tree
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    confusion_matrix,
    classification_report,
    accuracy_score,
    f1_score,
)

warnings.filterwarnings("ignore")

# =============================================================================
# 1. CONFIGURATION
# =============================================================================
OFFICIAL_CSV = Path("slinga_dataset_official.csv")
RAW_WITH_C7_CSV = Path("slinga_dataset_raw_with_faulty_c7.csv")
OUT_DIR = Path("journal_outputs")
OUT_DIR.mkdir(exist_ok=True)

SHIFT_STEPS = 15          # 30 seconds at 2-second intervals
HORIZON_SEC = 30.0
TIME_TOL_SEC = 3.0
TANK_HEIGHT_CM = 21.8     # Calibrated tabletop tank height for baseline clipping
THRESH_MEDIUM = 10.0      # >= 10.0 cm -> MEDIUM
THRESH_HIGH = 15.0        # >= 15.0 cm -> HIGH
LABELS = ["LOW", "MEDIUM", "HIGH"]

plt.rcParams.update({
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})


# =============================================================================
# 2. HELPER FUNCTIONS
# =============================================================================
def rmse(y_true, y_pred) -> float:
    return float(np.sqrt(mean_squared_error(y_true, y_pred)))


def height_to_risk(values: np.ndarray) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    out = np.full(arr.shape, "LOW", dtype=object)
    out[(arr >= THRESH_MEDIUM) & (arr < THRESH_HIGH)] = "MEDIUM"
    out[arr >= THRESH_HIGH] = "HIGH"
    return out


def compute_time_target(df: pd.DataFrame, cycle_col: str, time_col: str, h_col: str) -> pd.Series:
    """Match each row to the closest reading +30s later within the same cycle."""
    result = pd.Series(np.nan, index=df.index, dtype=float)
    for _, grp in df.groupby(cycle_col, sort=False):
        t = grp[time_col].values.astype(float)
        h = grp[h_col].values.astype(float)
        targets = np.full(len(grp), np.nan)
        for i in range(len(t)):
            t_future = t[i] + HORIZON_SEC
            idx = np.searchsorted(t, t_future)
            best_j = None
            best_diff = TIME_TOL_SEC + 1.0
            for j in (idx - 1, idx):
                if 0 <= j < len(t):
                    diff = abs(t[j] - t_future)
                    if diff < best_diff:
                        best_diff = diff
                        best_j = j
            if best_j is not None and best_diff <= TIME_TOL_SEC:
                targets[i] = h[best_j]
        result.loc[grp.index] = targets
    return result


def filter_telemetry_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Keep valid telemetry rows with active cycle IDs."""
    out = df.copy()
    if "event_type" in out.columns:
        mask_tel = out["event_type"].astype(str).str.lower().str.strip() == "telemetry"
        if mask_tel.any():
            out = out[mask_tel].copy()

    out = out[out["cycle_id"].notna()].copy()
    out["cycle_id_str"] = out["cycle_id"].astype(str).str.strip()
    out = out[~out["cycle_id_str"].isin(["", "nan", "None", "0", "0.0"])].copy()

    try:
        out["cycle_id"] = out["cycle_id"].astype(float).astype(int)
    except ValueError:
        out["cycle_id"] = out["cycle_id_str"]

    for col in ["timestamp_epoch", "water_level_now", "rise_speed", "rain_value", "humidity", "float_alert"]:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")

    if "timestamp_epoch" in out.columns:
        out = out.sort_values(["cycle_id", "timestamp_epoch"]).reset_index(drop=True)
    else:
        out = out.reset_index(drop=True)
    return out


def load_and_prepare_dataset(csv_path: Path) -> tuple[pd.DataFrame, str]:
    if not csv_path.exists():
        raise FileNotFoundError(f"Dataset not found: {csv_path.resolve()}")

    raw = pd.read_csv(csv_path)
    df = filter_telemetry_rows(raw)

    t_step = df.groupby("cycle_id")["water_level_now"].shift(-SHIFT_STEPS)
    req_base = ["cycle_id", "water_level_now", "rise_speed", "rain_value"]
    n_step = df.assign(target_30s=t_step).dropna(subset=req_base + ["target_30s"]).shape[0]

    if "timestamp_epoch" in df.columns and df["timestamp_epoch"].notna().all():
        t_time = compute_time_target(df, "cycle_id", "timestamp_epoch", "water_level_now")
        n_time = df.assign(target_30s=t_time).dropna(subset=req_base + ["target_30s"]).shape[0]
    else:
        t_time, n_time = None, -1

    if n_step == 667:
        df["target_30s"] = t_step
        shift_method = f"within-cycle shift(-{SHIFT_STEPS}) [matched official 667 rows]"
    elif n_time == 667:
        df["target_30s"] = t_time
        shift_method = f"within-cycle timestamp +{HORIZON_SEC:.0f}s (±{TIME_TOL_SEC:.0f}s) [matched official 667 rows]"
    elif t_time is not None and abs(n_time - 667) < abs(n_step - 667):
        df["target_30s"] = t_time
        shift_method = f"within-cycle timestamp +{HORIZON_SEC:.0f}s (n={n_time}; shift gave n={n_step})"
    else:
        df["target_30s"] = t_step
        shift_method = f"within-cycle shift(-{SHIFT_STEPS}) (n={n_step}; time lookup gave n={n_time})"

    df_clean = df.dropna(subset=req_base + ["target_30s"]).reset_index(drop=True)
    df_clean["risk_true"] = height_to_risk(df_clean["target_30s"].values)
    return df_clean, shift_method


# =============================================================================
# 3. MAIN EVALUATION PIPELINE
# =============================================================================
def main():
    df, shift_method = load_and_prepare_dataset(OFFICIAL_CSV)

    c_cycle = "cycle_id"
    c_h = "water_level_now"
    c_rise = "rise_speed"
    c_rain = "rain_value"
    c_hum = "humidity"
    c_target = "target_30s"

    X_main = df[[c_h, c_rise, c_rain]].values.astype(float)
    y_reg = df[c_target].values.astype(float)
    y_cls = df["risk_true"].values
    groups = df[c_cycle].values
    unique_cycles = [
        int(x) if isinstance(x, (int, np.integer)) else x
        for x in sorted(df[c_cycle].unique())
    ]

    has_humidity = c_hum in df.columns and df[c_hum].notna().all()
    if has_humidity:
        X_hum = df[[c_h, c_rise, c_rain, c_hum]].values.astype(float)

    logo = LeaveOneGroupOut()

    oof_lr = np.zeros(len(df))
    oof_lr_hum = np.zeros(len(df)) if has_humidity else None
    oof_pers = df[c_h].values.astype(float)
    oof_extrap = np.clip(
        df[c_h].values.astype(float) + 3.0 * df[c_rise].values.astype(float),
        0.0,
        TANK_HEIGHT_CM,
    )
    oof_dt_cls = np.empty(len(df), dtype=object)

    fold_rows = []

    for train_idx, test_idx in logo.split(X_main, y_reg, groups):
        cyc_id = groups[test_idx][0]

        lr = LinearRegression().fit(X_main[train_idx], y_reg[train_idx])
        pred_lr = lr.predict(X_main[test_idx])
        oof_lr[test_idx] = pred_lr

        mae_hum = np.nan
        if has_humidity:
            lr_h = LinearRegression().fit(X_hum[train_idx], y_reg[train_idx])
            pred_h = lr_h.predict(X_hum[test_idx])
            oof_lr_hum[test_idx] = pred_h
            mae_hum = mean_absolute_error(y_reg[test_idx], pred_h)

        dt = DecisionTreeClassifier(max_depth=4, random_state=42).fit(X_main[train_idx], y_cls[train_idx])
        pred_dt = dt.predict(X_main[test_idx])
        oof_dt_cls[test_idx] = pred_dt

        pred_lr_cls = height_to_risk(pred_lr)
        y_true_fold = y_reg[test_idx]
        y_cls_fold = y_cls[test_idx]

        scen = ""
        if "scenario" in df.columns:
            non_null_scen = df.iloc[test_idx]["scenario"].dropna().astype(str).unique()
            scen = non_null_scen[0] if len(non_null_scen) > 0 else ""

        fold_rows.append({
            "cycle_id": int(cyc_id) if isinstance(cyc_id, (int, np.integer)) else cyc_id,
            "scenario": scen,
            "n_rows": len(test_idx),
            "max_true_cm": round(float(np.max(y_true_fold)), 2),
            "mae_lr": mean_absolute_error(y_true_fold, pred_lr),
            "rmse_lr": rmse(y_true_fold, pred_lr),
            "mae_pers": mean_absolute_error(y_true_fold, oof_pers[test_idx]),
            "rmse_pers": rmse(y_true_fold, oof_pers[test_idx]),
            "mae_extrap": mean_absolute_error(y_true_fold, oof_extrap[test_idx]),
            "rmse_extrap": rmse(y_true_fold, oof_extrap[test_idx]),
            "mae_lr_hum": mae_hum,
            "acc_lr": accuracy_score(y_cls_fold, pred_lr_cls),
            "acc_dt": accuracy_score(y_cls_fold, pred_dt),
        })

    fold_df = pd.DataFrame(fold_rows).sort_values("cycle_id").reset_index(drop=True)
    fold_df.to_csv(OUT_DIR / "per_cycle_logo_metrics.csv", index=False)

    oof_lr_cls = height_to_risk(oof_lr)

    full_lr = LinearRegression().fit(X_main, y_reg)
    full_dt = DecisionTreeClassifier(max_depth=4, random_state=42).fit(X_main, y_cls)

    # Decision tree max_depth sensitivity study
    depth_study = []
    for d in [2, 3, 4, 5, 6, None]:
        oof_d = np.empty(len(df), dtype=object)
        fold_accs = []
        for tr, te in logo.split(X_main, y_cls, groups):
            m = DecisionTreeClassifier(max_depth=d, random_state=42).fit(X_main[tr], y_cls[tr])
            p = m.predict(X_main[te])
            oof_d[te] = p
            fold_accs.append(accuracy_score(y_cls[te], p))
        cm_d = confusion_matrix(y_cls, oof_d, labels=LABELS)
        depth_study.append({
            "max_depth": str(d),
            "fold_acc_mean_%": round(np.mean(fold_accs) * 100, 1),
            "fold_acc_std_%": round(np.std(fold_accs) * 100, 1),
            "pooled_acc_%": round(accuracy_score(y_cls, oof_d) * 100, 1),
            "macro_f1_%": round(f1_score(y_cls, oof_d, labels=LABELS, average="macro") * 100, 1),
            "critical_misses": int(cm_d[2, 0]),
            "extreme_false_alarms": int(cm_d[0, 2]),
        })
    depth_df = pd.DataFrame(depth_study)

    cm_lr = confusion_matrix(y_cls, oof_lr_cls, labels=LABELS)
    cm_dt = confusion_matrix(y_cls, oof_dt_cls, labels=LABELS)

    r2_lr = r2_score(y_reg, oof_lr)
    r2_pers = r2_score(y_reg, oof_pers)
    r2_extrap = r2_score(y_reg, oof_extrap)
    pooled_mae_lr = mean_absolute_error(y_reg, oof_lr)
    pooled_rmse_lr = rmse(y_reg, oof_lr)

    # Text report
    lines = []
    lines.append("=" * 78)
    lines.append("SLINGA FLOOD EWS — COMPLETE ML UAS & JOURNAL EVALUATION REPORT")
    lines.append("=" * 78)
    lines.append(f"Dataset file         : {OFFICIAL_CSV}")
    lines.append(f"Target shift method  : {shift_method}")
    lines.append(f"Clean cycles (LOGO)  : {len(unique_cycles)} ({unique_cycles})")
    lines.append(f"Total valid rows     : {len(df)}")
    dist = pd.Series(y_cls).value_counts().reindex(LABELS, fill_value=0)
    lines.append(
        "Class distribution   : "
        + ", ".join(f"{k}={dist[k]} ({dist[k]/len(df)*100:.1f}%)" for k in LABELS)
    )

    lines.append("\n--- 1. FINAL DEPLOYED REGRESSION EQUATION (FULL CLEAN DATASET) ---")
    lines.append(
        f"pred_30s = {full_lr.intercept_:.4f} "
        f"+ ({full_lr.coef_[0]:.4f} * {c_h}) "
        f"+ ({full_lr.coef_[1]:.4f} * {c_rise}) "
        f"+ ({full_lr.coef_[2]:.6f} * {c_rain})"
    )

    lines.append("\n--- 2. REGRESSION BENCHMARK & ABLATION (15-FOLD LOGO CV) ---")
    m_lr, s_lr = fold_df["mae_lr"].mean(), fold_df["mae_lr"].std(ddof=0)
    r_lr, rs_lr = fold_df["rmse_lr"].mean(), fold_df["rmse_lr"].std(ddof=0)
    m_p, s_p = fold_df["mae_pers"].mean(), fold_df["mae_pers"].std(ddof=0)
    m_e, s_e = fold_df["mae_extrap"].mean(), fold_df["mae_extrap"].std(ddof=0)

    lines.append(f"Baseline 1 (Persistence) : Fold MAE = {m_p:.2f} ± {s_p:.2f} cm | Pooled RMSE = {rmse(y_reg, oof_pers):.2f} cm | Pooled R² = {r2_pers:.4f}")
    lines.append(f"Baseline 2 (3x Extrap.)  : Fold MAE = {m_e:.2f} ± {s_e:.2f} cm | Pooled RMSE = {rmse(y_reg, oof_extrap):.2f} cm | Pooled R² = {r2_extrap:.4f}")
    if has_humidity:
        m_h, s_h = fold_df["mae_lr_hum"].mean(), fold_df["mae_lr_hum"].std(ddof=0)
        lines.append(f"Ablation (LR + Humidity) : Fold MAE = {m_h:.2f} ± {s_h:.2f} cm | ΔMAE = {m_h - m_lr:+.2f} cm | Pooled R² = {r2_score(y_reg, oof_lr_hum):.4f}")
    lines.append(f"Main Model (Unscaled LR) : Fold MAE = {m_lr:.2f} ± {s_lr:.2f} cm | Fold RMSE = {r_lr:.2f} ± {rs_lr:.2f} cm")
    lines.append(f"Main Model (Pooled OOF)  : MAE = {pooled_mae_lr:.2f} cm | RMSE = {pooled_rmse_lr:.2f} cm | R² = {r2_lr:.4f}")
    lines.append(f"Relative MAE Reduction   : {(1 - m_lr/m_p)*100:.1f}% vs. Persistence | {(1 - m_lr/m_e)*100:.1f}% vs. 3x Extrapolation")

    lines.append("\n--- 3. CLASSIFICATION SUMMARY & SAFETY METRICS (POOLED OOF) ---")
    agree = accuracy_score(oof_lr_cls, oof_dt_cls) * 100
    lines.append(f"LR-Threshold : Fold Acc = {fold_df['acc_lr'].mean()*100:.1f}% ± {fold_df['acc_lr'].std(ddof=0)*100:.1f}% | Pooled Acc = {accuracy_score(y_cls, oof_lr_cls)*100:.1f}% | Macro-F1 = {f1_score(y_cls, oof_lr_cls, labels=LABELS, average='macro')*100:.1f}%")
    lines.append(f"DecisionTree : Fold Acc = {fold_df['acc_dt'].mean()*100:.1f}% ± {fold_df['acc_dt'].std(ddof=0)*100:.1f}% | Pooled Acc = {accuracy_score(y_cls, oof_dt_cls)*100:.1f}% | Macro-F1 = {f1_score(y_cls, oof_dt_cls, labels=LABELS, average='macro')*100:.1f}%")
    lines.append(f"Inter-Model Agreement (LR vs DT): {agree:.1f}%")
    lines.append(f"Safety Check — LR Critical Misses (True HIGH -> Pred LOW) : {cm_lr[2, 0]} | Extreme False Alarms (True LOW -> Pred HIGH): {cm_lr[0, 2]}")
    lines.append(f"Safety Check — DT Critical Misses (True HIGH -> Pred LOW) : {cm_dt[2, 0]} | Extreme False Alarms (True LOW -> Pred HIGH): {cm_dt[0, 2]}")

    lines.append("\n--- 4. 3x3 CONFUSION MATRIX: LR-THRESHOLD (Rows=True, Cols=Pred) ---")
    lines.append(pd.DataFrame(cm_lr, index=[f"True_{l}" for l in LABELS], columns=[f"Pred_{l}" for l in LABELS]).to_string())
    lines.append("\nPer-Class Report (LR-Threshold):")
    lines.append(classification_report(y_cls, oof_lr_cls, labels=LABELS, digits=3))

    lines.append("\n--- 5. 3x3 CONFUSION MATRIX: DECISION TREE DEPTH=4 (Rows=True, Cols=Pred) ---")
    lines.append(pd.DataFrame(cm_dt, index=[f"True_{l}" for l in LABELS], columns=[f"Pred_{l}" for l in LABELS]).to_string())
    lines.append("\nPer-Class Report (Decision Tree depth=4):")
    lines.append(classification_report(y_cls, oof_dt_cls, labels=LABELS, digits=3))

    lines.append("\n--- 6. DECISION TREE HYPERPARAMETER STUDY (max_depth) ---")
    lines.append(depth_df.to_string(index=False))
    lines.append("\nDecision Tree Feature Importances (depth=4):")
    for feat, imp in zip([c_h, c_rise, c_rain], full_dt.feature_importances_):
        lines.append(f"  {feat:18s}: {imp:.4f} ({imp*100:.1f}%)")

    lines.append("\n--- 7. PER-CYCLE LOGO BREAKDOWN (EXPLAINS FOLD VARIANCE) ---")
    show_cols = ["cycle_id", "scenario", "n_rows", "max_true_cm", "mae_lr", "rmse_lr", "acc_lr", "acc_dt"]
    lines.append(fold_df[show_cols].to_string(index=False))

    report_text = "\n".join(lines)
    print(report_text)
    (OUT_DIR / "ml_uas_evaluation_report.txt").write_text(report_text, encoding="utf-8")

    # =========================================================================
    # 4. GENERATE PUBLICATION-GRADE FIGURES (300 DPI)
    # =========================================================================

    # --- FIGURE 1: Side-by-Side 3x3 Confusion Matrix Heatmaps (Clean Spacing) ---
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6))
    fig.subplots_adjust(left=0.08, right=0.87, wspace=0.22, top=0.82, bottom=0.14)

    for idx_ax, (ax, cm, title) in enumerate(zip(
        axes,
        [cm_lr, cm_dt],
        [
            f"LR-Threshold (Pooled Acc: {accuracy_score(y_cls, oof_lr_cls)*100:.1f}%)",
            f"Decision Tree Depth=4 (Pooled Acc: {accuracy_score(y_cls, oof_dt_cls)*100:.1f}%)",
        ],
    )):
        row_pct = cm / np.maximum(cm.sum(axis=1, keepdims=True), 1) * 100
        im = ax.imshow(row_pct, cmap="Blues", vmin=0, vmax=100)
        ax.set_xticks(range(3), LABELS)
        ax.set_yticks(range(3), LABELS)
        ax.set_xlabel("Predicted Risk Class")
        if idx_ax == 0:
            ax.set_ylabel("Actual Risk Class (+30 s)")
        ax.set_title(title, pad=10)

        for i in range(3):
            for j in range(3):
                val = cm[i, j]
                pct = row_pct[i, j]
                color = "white" if pct > 55 else "black"
                ax.text(j, i, f"{val}\n({pct:.1f}%)", ha="center", va="center", color=color, fontweight="bold")

    cbar_ax = fig.add_axes([0.90, 0.14, 0.02, 0.68])
    fig.colorbar(im, cax=cbar_ax, label="Row-Normalized Recall (%)")
    fig.suptitle("Out-of-Fold 3×3 Confusion Matrices (15-Fold Leave-One-Group-Out CV)", fontweight="bold", y=0.96)
    fig.savefig(OUT_DIR / "fig1_confusion_matrices.png")
    plt.close(fig)

    # --- FIGURE 2: Baseline & Feature Ablation MAE Comparison ---
    fig, ax = plt.subplots(figsize=(7.8, 4.3))
    names = ["Persistence\n(Baseline 1)", "3× Linear Extrap.\n(Baseline 2)"]
    means = [m_p, m_e]
    stds = [s_p, s_e]
    colors = ["#95a5a6", "#7f8c8d"]

    if has_humidity:
        names.append("Unscaled LR\n+ Humidity (Ablation)")
        means.append(fold_df["mae_lr_hum"].mean())
        stds.append(fold_df["mae_lr_hum"].std(ddof=0))
        colors.append("#e67e22")

    names.append("Unscaled LR\n(Final 3-Feature)")
    means.append(m_lr)
    stds.append(s_lr)
    colors.append("#1f77b4")

    x = np.arange(len(names))
    bars = ax.bar(x, means, yerr=stds, capsize=5, color=colors, edgecolor="black", alpha=0.9)
    ax.set_xticks(x, names)
    ax.set_ylabel("Mean Absolute Error — MAE (cm)")
    ax.set_title("15-Fold LOGO CV Regression Error: Baselines vs. Ablation vs. Final Model")
    ax.grid(axis="y", linestyle="--", alpha=0.4)

    for bar, m, s in zip(bars, means, stds):
        ax.text(bar.get_x() + bar.get_width() / 2, m + s + 0.08, f"{m:.2f} ± {s:.2f}", ha="center", va="bottom", fontweight="bold", fontsize=9)

    ax.set_ylim(0, max(m + s for m, s in zip(means, stds)) + 0.65)
    fig.savefig(OUT_DIR / "fig2_baseline_ablation.png")
    plt.close(fig)

    # --- FIGURE 3: Predicted vs Actual Scatter + Residuals ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.4))
    residuals = oof_lr - y_reg

    ax1.scatter(y_reg, oof_lr, alpha=0.55, s=22, color="#1f77b4", edgecolors="none", label=f"OOF Predictions (n={len(df)})")
    lims = [0, max(y_reg.max(), oof_lr.max()) + 1.5]
    ax1.plot(lims, lims, "k--", lw=1.3, label="Ideal Fit (y = x)")
    ax1.axhline(THRESH_HIGH, color="#d62728", linestyle=":", lw=1.2, label="Danger Threshold (15 cm)")
    ax1.axvline(THRESH_HIGH, color="#d62728", linestyle=":", lw=1.2)
    ax1.set_xlim(lims)
    ax1.set_ylim(lims)
    ax1.set_xlabel("Actual Water Level at t + 30 s (cm)")
    ax1.set_ylabel("Predicted Water Level at t + 30 s (cm)")
    ax1.set_title("Out-of-Fold Predicted vs. Actual Water Level")
    ax1.legend(loc="upper left", fontsize=8.5)
    ax1.grid(True, linestyle="--", alpha=0.35)
    ax1.text(
        0.96, 0.06,
        f"Pooled R² = {r2_lr:.3f}\nMAE = {pooled_mae_lr:.2f} cm\nRMSE = {pooled_rmse_lr:.2f} cm",
        transform=ax1.transAxes, ha="right", va="bottom",
        bbox=dict(boxstyle="round", facecolor="white", alpha=0.9, edgecolor="gray"),
        fontsize=9,
    )

    ax2.hist(residuals, bins=25, color="#2ca02c", edgecolor="black", alpha=0.75)
    ax2.axvline(0, color="black", linestyle="--", lw=1.3)
    ax2.axvline(np.mean(residuals), color="#d62728", linestyle="-", lw=1.3, label=f"Mean Bias = {np.mean(residuals):+.2f} cm")
    ax2.set_xlabel("Prediction Residual: Pred − Actual (cm)")
    ax2.set_ylabel("Frequency (Rows)")
    ax2.set_title("Residual Error Distribution (Unscaled LR)")
    ax2.legend(fontsize=8.5)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)

    fig.savefig(OUT_DIR / "fig3_actual_vs_predicted_scatter.png")
    plt.close(fig)

    # --- FIGURE 4: Held-Out Flood Cycle Time-Series Overlay ---
    flood_cycles = fold_df[fold_df["max_true_cm"] >= THRESH_HIGH].sort_values("max_true_cm", ascending=False)
    sample_cycle = flood_cycles.iloc[0]["cycle_id"] if len(flood_cycles) > 0 else unique_cycles[0]
    mask = groups == sample_cycle
    if "timestamp_epoch" in df.columns and df.loc[mask, "timestamp_epoch"].notna().all():
        t_axis = df.loc[mask, "timestamp_epoch"].values - df.loc[mask, "timestamp_epoch"].values[0]
    else:
        t_axis = np.arange(mask.sum()) * 2

    fig, ax = plt.subplots(figsize=(9, 4.3))
    ax.plot(t_axis, y_reg[mask], color="black", lw=2.2, label="Actual Water Level at t + 30 s")
    ax.plot(t_axis, oof_lr[mask], color="#1f77b4", lw=2.0, linestyle="-", label="Unscaled LR Prediction (Held-Out Fold)")
    ax.plot(t_axis, oof_pers[mask], color="#7f8c8d", lw=1.4, linestyle="--", label="Baseline 1: Persistence (Current h(t))")
    ax.plot(t_axis, oof_extrap[mask], color="#ff7f0e", lw=1.4, linestyle=":", label="Baseline 2: 3× Linear Extrapolation")
    ax.axhline(THRESH_HIGH, color="#d62728", lw=1.4, linestyle="-.", label="Danger Threshold (15.0 cm)")
    ax.axhline(THRESH_MEDIUM, color="#f1c40f", lw=1.2, linestyle="-.", label="Standby Threshold (10.0 cm)")
    ax.set_xlabel("Elapsed Time in Cycle (seconds)")
    ax.set_ylabel("Water Level (cm)")
    ax.set_title(f"Held-Out Flood Cycle Time-Series Forecast Comparison (Cycle {sample_cycle})")
    ax.legend(loc="best", fontsize=8.5)
    ax.grid(True, linestyle="--", alpha=0.35)
    fig.savefig(OUT_DIR / "fig4_timeseries_flood_cycle.png")
    plt.close(fig)

    # --- FIGURE 5: Fitted Decision Tree Visualization (Widened, Zero Clipping) ---
    fig, ax = plt.subplots(figsize=(24, 10))
    plot_tree(
        full_dt,
        feature_names=[c_h, c_rise, c_rain],
        class_names=list(full_dt.classes_),
        filled=True,
        rounded=True,
        precision=2,
        fontsize=9,
        ax=ax,
    )
    ax.set_title("Diagnostic Secondary Model: DecisionTreeClassifier (max_depth=4)", fontsize=14, fontweight="bold")
    fig.savefig(OUT_DIR / "fig5_decision_tree.png")
    plt.close(fig)

    # --- FIGURE 6 (Optional): Cycle 7 Sensor Anomaly Proof ---
    if RAW_WITH_C7_CSV.exists():
        raw_df = filter_telemetry_rows(pd.read_csv(RAW_WITH_C7_CSV))
        c7 = raw_df[raw_df["cycle_id"].astype(str).str.strip().isin(["7", "7.0", "c7", "C7"])].reset_index(drop=True)
        if len(c7) > 0:
            if "timestamp_epoch" in c7.columns and c7["timestamp_epoch"].notna().all():
                t7 = c7["timestamp_epoch"].values - c7["timestamp_epoch"].values[0]
            else:
                t7 = np.arange(len(c7)) * 2

            fig, ax1 = plt.subplots(figsize=(8.5, 4.0))
            ax1.plot(t7, c7["water_level_now"], color="#d62728", lw=2.0, marker="o", markersize=3, label="HC-SR04-P Ultrasonic Reading (cm)")
            ax1.axhline(15.5, color="black", linestyle="--", lw=1.2, label="Float Switch Physical Height (15.5 cm)")
            ax1.set_xlabel("Elapsed Time in Cycle 7 (seconds)")
            ax1.set_ylabel("Reported Water Level (cm)", color="#d62728")
            ax1.set_title("Data Cleansing Audit: Cycle 7 Ultrasonic Splash Anomaly (Excluded & Archived)")
            ax1.grid(True, linestyle="--", alpha=0.35)

            if "float_alert" in c7.columns and c7["float_alert"].notna().any():
                ax2 = ax1.twinx()
                ax2.step(t7, c7["float_alert"], where="post", color="#1f77b4", lw=1.8, linestyle="-.", label="Mechanical Float Switch (0=Dry, 1=Wet)")
                ax2.set_ylabel("Float Switch State (0 / 1)", color="#1f77b4")
                ax2.set_ylim(-0.1, 1.5)
                lines_1, labels_1 = ax1.get_legend_handles_labels()
                lines_2, labels_2 = ax2.get_legend_handles_labels()
                ax1.legend(lines_1 + lines_2, labels_1 + labels_2, loc="upper right", fontsize=8.5)
            else:
                ax1.legend(loc="upper right", fontsize=8.5)

            fig.savefig(OUT_DIR / "fig6_cycle7_anomaly.png")
            plt.close(fig)

    print(f"\n[DONE] All reports and 300-DPI figures saved to: {OUT_DIR.resolve()}")


if __name__ == "__main__":
    main()