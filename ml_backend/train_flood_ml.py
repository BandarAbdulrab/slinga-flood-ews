"""
Desa Slinga Flood EWS (Kelompok 5) — Leak-Free LeaveOneGroupOut ML Trainer (v3 Locked)

Usage:
  1) Phase 0 smoke-test ONLY (generates DEV_SYNTHETIC_ONLY.csv, verifies pipeline, delete CSV right after):
     python train_flood_ml.py --make-smoke-csv
     python train_flood_ml.py --csv DEV_SYNTHETIC_ONLY.csv --out-dir models
     Remove-Item DEV_SYNTHETIC_ONLY.csv

  2) Export Google Colab notebook (ml_backend/train_flood_ml.ipynb):
     python train_flood_ml.py --export-notebook

  3) Hackathon Day 1 official training:
     python train_flood_ml.py --csv slinga_dataset_official.csv --out-dir models
"""

import argparse
import json
import os
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    mean_absolute_error,
    precision_score,
    recall_score,
    root_mean_squared_error,
)
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.tree import DecisionTreeClassifier

RISK_ORDER = ["LOW", "MEDIUM", "HIGH"]


def level_to_risk(level_cm: float) -> str:
    if level_cm >= 15.0:
        return "HIGH"
    if level_cm >= 10.0:
        return "MEDIUM"
    return "LOW"


def make_dev_synthetic_csv(path: str = "DEV_SYNTHETIC_ONLY.csv"):
    """Phase 0 pipeline smoke-test ONLY. Delete before Day 1; NEVER show as results."""
    rng = np.random.default_rng(42)
    rows = []
    # 12 cycles matching Day 1 distribution (2 drizzle, 2 medium, 5 heavy/varied, 3 stable high)
    cycle_specs = [
        (1, "drizzle"), (2, "drizzle"),
        (3, "medium"), (4, "medium"),
        (5, "heavy_steady"), (6, "heavy_steady"), (7, "heavy_steady"),
        (8, "heavy_slow_fast"), (9, "heavy_pause_surge"),
        (10, "stable_high"), (11, "stable_high"), (12, "stable_high"),
    ]

    for cid, scen in cycle_specs:
        levels = []
        rains = []
        n_steps = 40  # 80s at 2s intervals
        for i in range(n_steps):
            noise = rng.normal(0, 0.15)
            if scen == "drizzle":
                h = 2.5 + 0.06 * i + noise
                rain = int(rng.integers(2600, 3200))
            elif scen == "medium":
                h = 3.0 + 0.24 * i + noise
                rain = int(rng.integers(1900, 2500))
            elif scen == "heavy_steady":
                h = 3.0 + 0.44 * i + noise
                rain = int(rng.integers(900, 1450))
            elif scen == "heavy_slow_fast":
                h = (3.0 + 0.15 * i) if i < 15 else (5.25 + 0.62 * (i - 15))
                h += noise
                rain = int(rng.integers(1800, 2400) if i < 15 else rng.integers(850, 1300))
            elif scen == "heavy_pause_surge":
                if i < 10:
                    h = 3.0 + 0.40 * i
                elif i < 18:
                    h = 7.0
                else:
                    h = 7.0 + 0.55 * (i - 18)
                h += noise
                rain = int(rng.integers(1100, 1600))
            else:  # stable_high (Scenario A)
                h = 11.5 + noise
                rain = int(rng.integers(3600, 4050))
            levels.append(float(np.clip(h, 0.0, 21.8)))
            rains.append(rain)

        for i in range(n_steps):
            h_now = round(levels[i], 1)
            h_prev = levels[max(0, i - 5)]  # 5 steps * 2s = 10s ago
            rise_10s = round(h_now - h_prev, 1)
            rows.append(
                {
                    "event_type": "telemetry",
                    "cycle_id": cid,
                    "scenario": scen,
                    "water_level_now": h_now,
                    "rise_speed": rise_10s,
                    "rain_value": rains[i],
                    "humidity": round(float(rng.normal(81.0, 1.5)), 1),
                    "float_alert": 1 if h_now >= 15.5 else 0,
                    "notes": "",
                }
            )

    pd.DataFrame(rows).to_csv(path, index=False)
    print(f"[SMOKE] Created {path} ({len(rows)} rows across 12 synthetic cycles). DELETE BEFORE DAY 1.")


def load_and_prepare(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    if "event_type" in df.columns:
        df = df[df["event_type"] == "telemetry"].copy()

    required = ["cycle_id", "water_level_now", "rise_speed", "rain_value", "humidity"]
    for col in required:
        if col not in df.columns:
            raise ValueError(f"Missing required column '{col}' in {csv_path}")
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=required).reset_index(drop=True)

    # Leak-free target shift strictly within each cycle_id (15 steps * 2s = +30s)
    df["target_level_t30"] = df.groupby("cycle_id")["water_level_now"].shift(-15)
    df = df.dropna(subset=["target_level_t30"]).reset_index(drop=True)
    df["target_risk"] = df["target_level_t30"].apply(level_to_risk)
    return df


def evaluate_logo(df: pd.DataFrame, feature_cols: list[str]) -> dict:
    logo = LeaveOneGroupOut()
    X = df[feature_cols]
    y_reg = df["target_level_t30"].values
    y_cls = df["target_risk"].values
    groups = df["cycle_id"].values

    maes_lr, rmses_lr, accs_lr = [], [], []
    accs_dt, agree_rates = [], []
    maes_b1, rmses_b1 = [], []
    maes_b2, rmses_b2 = [], []

    all_y_true_reg, all_y_pred_lr = [], []
    all_y_true_cls, all_y_pred_lr_cls, all_y_pred_dt_cls = [], [], []
    all_high_true, all_high_lr, all_high_static, all_high_rate = [], [], [], []

    for train_idx, test_idx in logo.split(X, y_reg, groups):
        X_tr, X_te = X.iloc[train_idx], X.iloc[test_idx]
        y_tr_reg, y_te_reg = y_reg[train_idx], y_reg[test_idx]
        y_tr_cls, y_te_cls = y_cls[train_idx], y_cls[test_idx]

        # Authoritative Unscaled Linear Regression
        lr = LinearRegression()
        lr.fit(X_tr, y_tr_reg)
        pred_lr = np.clip(lr.predict(X_te), 0.0, 25.0)
        pred_lr_cls = np.array([level_to_risk(v) for v in pred_lr])

        # Comparative Decision Tree (raw features only, zero pred_30s leakage)
        dt = DecisionTreeClassifier(max_depth=4, random_state=42)
        dt.fit(X_tr, y_tr_cls)
        pred_dt_cls = dt.predict(X_te)

        # Baselines 1 & 2 on identical test fold
        h_now_te = df.iloc[test_idx]["water_level_now"].values
        rise_te = df.iloc[test_idx]["rise_speed"].values
        pred_b1 = h_now_te
        pred_b2 = np.clip(h_now_te + 3.0 * rise_te, 0.0, 25.0)

        maes_lr.append(mean_absolute_error(y_te_reg, pred_lr))
        rmses_lr.append(root_mean_squared_error(y_te_reg, pred_lr))
        accs_lr.append(accuracy_score(y_te_cls, pred_lr_cls) * 100.0)
        accs_dt.append(accuracy_score(y_te_cls, pred_dt_cls) * 100.0)
        agree_rates.append(np.mean(pred_lr_cls == pred_dt_cls) * 100.0)

        maes_b1.append(mean_absolute_error(y_te_reg, pred_b1))
        rmses_b1.append(root_mean_squared_error(y_te_reg, pred_b1))
        maes_b2.append(mean_absolute_error(y_te_reg, pred_b2))
        rmses_b2.append(root_mean_squared_error(y_te_reg, pred_b2))

        all_y_true_reg.extend(y_te_reg)
        all_y_pred_lr.extend(pred_lr)
        all_y_true_cls.extend(y_te_cls)
        all_y_pred_lr_cls.extend(pred_lr_cls)
        all_y_pred_dt_cls.extend(pred_dt_cls)

        # Baseline 3 binary HIGH alert comparison
        all_high_true.extend((y_te_cls == "HIGH").astype(int))
        all_high_lr.extend((pred_lr_cls == "HIGH").astype(int))
        all_high_static.extend((h_now_te >= 15.0).astype(int))
        all_high_rate.extend((pred_b2 >= 15.0).astype(int))

    def high_metrics(y_true, y_pred):
        yt, yp = np.array(y_true), np.array(y_pred)
        fp = int(np.sum((yt == 0) & (yp == 1)))
        tn = int(np.sum((yt == 0) & (yp == 0)))
        far = (fp / (fp + tn) * 100.0) if (fp + tn) > 0 else 0.0
        return {
            "precision": precision_score(yt, yp, zero_division=0) * 100.0,
            "recall": recall_score(yt, yp, zero_division=0) * 100.0,
            "false_alarm_rate": far,
        }

    return {
        "lr_mae_mean": float(np.mean(maes_lr)),
        "lr_mae_sd": float(np.std(maes_lr)),
        "lr_rmse_mean": float(np.mean(rmses_lr)),
        "lr_rmse_sd": float(np.std(rmses_lr)),
        "lr_acc_mean": float(np.mean(accs_lr)),
        "lr_acc_sd": float(np.std(accs_lr)),
        "dt_acc_mean": float(np.mean(accs_dt)),
        "dt_acc_sd": float(np.std(accs_dt)),
        "agreement_mean": float(np.mean(agree_rates)),
        "b1_mae_mean": float(np.mean(maes_b1)),
        "b1_mae_sd": float(np.std(maes_b1)),
        "b1_rmse_mean": float(np.mean(rmses_b1)),
        "b1_rmse_sd": float(np.std(rmses_b1)),
        "b2_mae_mean": float(np.mean(maes_b2)),
        "b2_mae_sd": float(np.std(maes_b2)),
        "b2_rmse_mean": float(np.mean(rmses_b2)),
        "b2_rmse_sd": float(np.std(rmses_b2)),
        "high_lr": high_metrics(all_high_true, all_high_lr),
        "high_static_15cm": high_metrics(all_high_true, all_high_static),
        "high_rate_rule": high_metrics(all_high_true, all_high_rate),
        "cm_lr": confusion_matrix(all_y_true_cls, all_y_pred_lr_cls, labels=RISK_ORDER),
        "cm_dt": confusion_matrix(all_y_true_cls, all_y_pred_dt_cls, labels=RISK_ORDER),
        "y_true_reg": np.array(all_y_true_reg),
        "y_pred_lr": np.array(all_y_pred_lr),
    }


def save_plots(res: dict, out_dir: str):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("[PLOTS] matplotlib not installed locally — skipping PNG export (works automatically in Colab).")
        return

    # 1. Baseline MAE comparison bar chart
    labels = ["No-Change\n(Baseline 1)", "Linear Extrap.\n(Baseline 2)", "Unscaled ML LR\n(Authoritative)"]
    means = [res["b1_mae_mean"], res["b2_mae_mean"], res["lr_mae_mean"]]
    sds = [res["b1_mae_sd"], res["b2_mae_sd"], res["lr_mae_sd"]]
    plt.figure(figsize=(7, 4.5))
    plt.bar(labels, means, yerr=sds, capsize=6)
    plt.ylabel("LOGO MAE (cm)")
    plt.title("30s Water-Level Forecast Error (LeaveOneGroupOut Mean ± SD)")
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "baseline_comparison.png"), dpi=150)
    plt.close()

    # 2. Confusion Matrix (Authoritative LR-Threshold vs. Decision Tree)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, cm, title in [
        (axes[0], res["cm_lr"], "Authoritative LR-Threshold"),
        (axes[1], res["cm_dt"], "Comparative Decision Tree"),
    ]:
        ax.imshow(cm, cmap="Blues")
        ax.set_xticks(range(3), RISK_ORDER)
        ax.set_yticks(range(3), RISK_ORDER)
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual (t+30s)")
        ax.set_title(title)
        for i in range(3):
            for j in range(3):
                ax.text(j, i, str(cm[i, j]), ha="center", va="center")
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "confusion_matrix.png"), dpi=150)
    plt.close()

    # 3. Actual vs Predicted curve
    plt.figure(figsize=(8, 4.5))
    plt.plot(res["y_true_reg"], label="Actual h(t+30s)", linewidth=1.6)
    plt.plot(res["y_pred_lr"], label="Predicted h(t+30s)", linestyle="--", linewidth=1.4)
    plt.axhline(15.0, color="red", linestyle=":", label="15 cm Danger Threshold")
    plt.xlabel("Validation Sample Index (Held-Out LOGO Folds)")
    plt.ylabel("Water Level (cm)")
    plt.title("Actual vs. Predicted Water Level (+30s)")
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "actual_vs_predicted.png"), dpi=150)
    plt.close()
    print(f"[PLOTS] Saved 3 evaluation charts into {out_dir}/")


def run_training(csv_path: str, out_dir: str):
    os.makedirs(out_dir, exist_ok=True)
    df = load_and_prepare(csv_path)
    n_cycles = df["cycle_id"].nunique()
    print(f"\n=== Desa Slinga ML Training (sklearn=={sklearn.__version__}) ===")
    print(f"Dataset: {csv_path} | Valid shifted rows: {len(df)} | Cycles: {n_cycles}")

    base_feats = ["water_level_now", "rise_speed", "rain_value"]
    hum_feats = base_feats + ["humidity"]

    res_base = evaluate_logo(df, base_feats)
    res_hum = evaluate_logo(df, hum_feats)

    # Honest humidity ablation rule (keep humidity ONLY if it clearly improves LOGO MAE)
    use_humidity = (res_hum["lr_mae_mean"] + 0.05) < res_base["lr_mae_mean"]
    chosen_feats = hum_feats if use_humidity else base_feats
    res = res_hum if use_humidity else res_base

    print("\n--- 1. Honest Humidity Ablation (LeaveOneGroupOut) ---")
    print(f"  Without humidity (3 features): MAE = {res_base['lr_mae_mean']:.2f} ± {res_base['lr_mae_sd']:.2f} cm")
    print(f"  With humidity    (4 features): MAE = {res_hum['lr_mae_mean']:.2f} ± {res_hum['lr_mae_sd']:.2f} cm")
    print(f"  Decision -> {'KEEP humidity' if use_humidity else 'DROP humidity (keep DHT22 for UI context only)'}")

    print("\n--- 2. LeaveOneGroupOut Results & Honest Baselines (Mean ± SD) ---")
    print(f"  Baseline 1 (No-Change)         : MAE = {res['b1_mae_mean']:.2f} ± {res['b1_mae_sd']:.2f} cm | RMSE = {res['b1_rmse_mean']:.2f} ± {res['b1_rmse_sd']:.2f} cm")
    print(f"  Baseline 2 (Linear Extrap. 3x) : MAE = {res['b2_mae_mean']:.2f} ± {res['b2_mae_sd']:.2f} cm | RMSE = {res['b2_rmse_mean']:.2f} ± {res['b2_rmse_sd']:.2f} cm")
    print(f"  Authoritative Unscaled ML LR   : MAE = {res['lr_mae_mean']:.2f} ± {res['lr_mae_sd']:.2f} cm | RMSE = {res['lr_rmse_mean']:.2f} ± {res['lr_rmse_sd']:.2f} cm")
    print(f"  Authoritative Risk Accuracy    : {res['lr_acc_mean']:.1f} ± {res['lr_acc_sd']:.1f}%")
    print(f"  Comparative Decision Tree Acc  : {res['dt_acc_mean']:.1f} ± {res['dt_acc_sd']:.1f}% | Agreement with LR = {res['agreement_mean']:.1f}%")

    print("\n--- 3. Baseline 3 (HIGH Alert Precision / Recall / False-Alarm Rate) ---")
    for name, key in [
        ("Static 15cm Alarm", "high_static_15cm"),
        ("Rate-of-Rise Rule", "high_rate_rule"),
        ("Authoritative ML ", "high_lr"),
    ]:
        m = res[key]
        print(f"  {name}: Precision={m['precision']:5.1f}% | Recall={m['recall']:5.1f}% | False-Alarm Rate={m['false_alarm_rate']:5.1f}%")

    # Final refit on all cycles
    final_lr = LinearRegression().fit(df[chosen_feats], df["target_level_t30"])
    final_dt = DecisionTreeClassifier(max_depth=4, random_state=42).fit(df[chosen_feats], df["target_risk"])

    b0 = float(final_lr.intercept_)
    b1 = float(final_lr.coef_[0])
    b2 = float(final_lr.coef_[1])
    b3 = float(final_lr.coef_[2])
    b4 = float(final_lr.coef_[3]) if use_humidity else 0.0

    weights_obj = {
        "model_type": "unscaled_linear_regression",
        "status": "trained_smoke_test" if "SYNTHETIC" in csv_path.upper() else "trained_official",
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "cycles_used": int(n_cycles),
        "rows_used": int(len(df)),
        "b0": round(b0, 6),
        "b1": round(b1, 6),
        "b2": round(b2, 6),
        "b3": round(b3, 6),
        "use_humidity": bool(use_humidity),
        "b4": round(b4, 6),
        "features": chosen_feats,
        "logo_mae_mean": round(res["lr_mae_mean"], 3),
        "logo_mae_sd": round(res["lr_mae_sd"], 3),
        "logo_rmse_mean": round(res["lr_rmse_mean"], 3),
        "logo_risk_acc_mean": round(res["lr_acc_mean"], 2),
        "dt_agreement_pct": round(res["agreement_mean"], 2),
    }

    weights_path = os.path.join(out_dir, "model_weights.json")
    clf_path = os.path.join(out_dir, "clf_model.pkl")
    with open(weights_path, "w", encoding="utf-8") as f:
        json.dump(weights_obj, f, indent=2)
    joblib.dump(final_dt, clf_path)

    save_plots(res, out_dir)

    print(f"\n[EXPORT] Saved {weights_path} and {clf_path}")
    print("\n--- PASTE THESE EXACT LINES INTO firmware/main_mqtt/main_mqtt.ino ---")
    print(f"constexpr float B0_INTERCEPT  = {b0:.6f}f;")
    print(f"constexpr float B1_WATER_LVL  = {b1:.6f}f;")
    print(f"constexpr float B2_RISE_SPEED = {b2:.6f}f;")
    print(f"constexpr float B3_RAIN_VAL   = {b3:.6f}f;")
    print(f"#define USE_HUMIDITY_FEATURE {1 if use_humidity else 0}")
    print(f"constexpr float B4_HUMIDITY   = {b4:.6f}f;")


def export_colab_notebook(nb_path: str = "train_flood_ml.ipynb"):
    """Generates a ready-to-upload Google Colab notebook calling this exact pipeline."""
    with open(__file__, "r", encoding="utf-8") as f:
        script_src = f.read()

    cells = [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "# Desa Slinga Predictive Flood EWS — Leak-Free ML Training (Kelompok 5)\n",
                "Run cells top-to-bottom on Day 1 after uploading `slinga_dataset_official.csv`.\n",
                "Pins `scikit-learn==1.6.1` to match `ml_backend/.venv`.",
            ],
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "!pip -q install scikit-learn==1.6.1 joblib==1.6.0\n",
                "import sklearn, pandas, numpy, joblib\n",
                "print('Pinned versions:', sklearn.__version__, pandas.__version__, numpy.__version__, joblib.__version__)\n",
            ],
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# Upload slinga_dataset_official.csv from Track B laptop\n",
                "from google.colab import files\n",
                "uploaded = files.upload()\n",
                "CSV_FILE = list(uploaded.keys())[0]\n",
                "print('Loaded file:', CSV_FILE)\n",
            ],
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# Write trainer module & execute LeaveOneGroupOut training + baselines + export\n",
                f"with open('train_flood_ml.py', 'w', encoding='utf-8') as f:\n",
                f"    f.write({script_src!r})\n",
                "import train_flood_ml\n",
                "train_flood_ml.run_training(CSV_FILE, 'models')\n",
            ],
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# Download model_weights.json, clf_model.pkl, and evaluation charts\n",
                "import shutil\n",
                "shutil.make_archive('slinga_day1_models', 'zip', 'models')\n",
                "files.download('slinga_day1_models.zip')\n",
            ],
        },
    ]

    nb = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.11"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    with open(nb_path, "w", encoding="utf-8") as f:
        json.dump(nb, f, indent=2)
    print(f"[COLAB] Exported {nb_path} cleanly.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", help="Input dataset CSV path")
    parser.add_argument("--out-dir", default="models", help="Output directory for weights, pkl, plots")
    parser.add_argument("--make-smoke-csv", action="store_true", help="Create DEV_SYNTHETIC_ONLY.csv for Phase 0 test")
    parser.add_argument("--export-notebook", action="store_true", help="Generate train_flood_ml.ipynb for Colab")
    args = parser.parse_args()

    if args.make_smoke_csv:
        make_dev_synthetic_csv()
    elif args.export_notebook:
        export_colab_notebook()
    elif args.csv:
        run_training(args.csv, args.out_dir)
    else:
        parser.print_help()