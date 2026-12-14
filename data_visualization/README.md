# Estimating Blood Glucose from a Smartphone Camera — Figure Code

Code that generates the quantitative figures for the manuscript
**"Biphasic Spectral Signatures Enable Non-Linear Glucose Estimation from Smartphone Photoplethysmography"**
(preprint: [Research Square](https://assets-eu.researchsquare.com/files/rs-8924159/v1_covered_03e27628-0061-485c-a8ae-17a14d02fc7d.pdf?c=1787230466)).

## The problem
Fasting blood glucose is normally measured with a finger-prick or a lab test. This study asks whether it can be estimated from a short face video recorded on an ordinary smartphone: no extra hardware, no needles. A camera-only approach could make basic glucose screening cheaper and easier to reach, including in low-resource settings.

## What I did
I led the modelling and analysis for this study at HAII, a Seoul-based digital health company, and wrote the code in this folder. The pulse signal is extracted from facial video (remote photoplethysmography, rPPG), converted into time-frequency maps, and used by a deep-learning model (a convolutional neural network) to estimate fasting glucose. The model was validated with subject-independent cross-validation on 603 recordings from 100 subjects.

**Scope note:** this repository covers figure reproduction only. It takes already-processed, derived data (PCA scores, time-frequency map averages, bootstrap summary statistics) and turns it into the published plots. It does not include the upstream rPPG signal-processing or model-training pipeline that produced that derived data, since the underlying data cannot be shared in raw form (see Data below).


## Key results
- **8.4% mean absolute relative difference (MARD)** between estimated and reference glucose
- **92.7% of estimates in Clarke Error Grid Zone A** (clinically accurate), with the remainder in Zone B

| Agreement with reference glucose | Clarke Error Grid |
|---|---|
| ![Figure 1A](figures/figure1A_agreement_plot.png) | ![Figure 1B](figures/figure1B_clarke_error_grid.png) |

*Left: estimated vs. reference fasting glucose; points near the diagonal are accurate. Right: Clarke Error Grid, the standard clinical-accuracy chart; Zone A is clinically accurate.*

![Figure 1C](figures/figure1C_calibration_stability.png)

*Accuracy over time since the last calibration: error stays broadly stable for up to two months.*

## What the signal shows
![Figure 3A](figures/figure3A_avg_tfm.png)

*Average time-frequency maps for three glucose groups (normal <100, prediabetic 100–125, diabetic ≥126 mg/dL). The patterns differ visibly between groups, which is what the model learns from.*

## Further analysis
The remaining figures support these results in more detail:
- **Figure 2A–B:** principal component analysis; the first component correlates with glucose.
- **Figure 2C–D:** which frequencies drive that relationship.
- **Figure 2E–G:** frequency-time regions that differ between glucose groups, and how their strength changes with glucose.
- **Figure 3B–D:** effect-size maps (Cohen's d) comparing glucose groups across three signal-extraction methods (POS, CrCb, PBV).

All figure images are in [`figures/`](figures/).

## Contents

| File | Purpose |
|---|---|
| `figures_code_review.py` | Produces python-based figures: Figures 1A, 1C, 2A–G, 3A–D |
| `figure1B_clarke_error_grid.R` | Figure 1B (R, run separately) |
| `figure1_source_data.csv` | Data for Figures 1A, 1B |
| `figure1c_source_data.csv` | Data for Figure 1C |
| `figure2_source_data.csv` | Data for Figures 2A, 2B |
| `figure2cd_source_data.npz` | Data for Figures 2C, 2D |
| `figure2efg_source_data.npz` | Data for Figures 2E, 2F, 2G |
| `figure3_source_data.npz` | Data for Figures 3A, 3B–D |
| `requirements.txt` | Python dependencies |
| `README.md` | This file |

## Data
No raw video, rPPG waveform or personally identifying field is present in any file in this repository, to protect individual privacy.

## System requirements

**Python** (Figures 1A, 1C, 2A–G, 3A, 3B–D)
- Python 3.9 or later (tested on 3.12)
- numpy, pandas, matplotlib, seaborn, scipy. No version pins are required; tested with numpy 2.4, pandas 3.0, matplotlib 3.10, seaborn 0.13 and scipy 1.17.

**R** (Figure 1B only)
- R 4.6.1 or later (tested on 4.6.1)
- Packages: ega, ggplot2, dplyr, tidyr

**Operating system:** developed and tested on Linux. There are no OS-specific code paths, so macOS and Windows (with R and Python installed) are expected to work identically. No GPU or other non-standard hardware is needed; every script runs on small, derived data.

## Installation guide

```bash
git clone <this repository>
cd <repository>
```

**Python**

```bash
pip install numpy pandas matplotlib seaborn scipy
```

or

```bash
pip install -r requirements.txt
```

**R** (only needed for Figure 1B)

```bash
Rscript -e 'install.packages(c("ega", "ggplot2", "dplyr", "tidyr"))'
```

Typical install time on a standard desktop with an internet connection: under 5 minutes for the Python packages. The R packages (particularly ega, which compiles from source on some platforms) can take 10–15 minutes on a first install.

## Demo

The data files in this repository are the demo dataset. There is no separate synthetic version, since none of the files contain information sensitive enough to require one (see Data above).

**To reproduce every Python figure:**

```bash
python3 figures_code_review.py
```

This produces 13 PNG files in the working directory: `figure1A_agreement_plot.png`, `figure1C_calibration_stability.png`, `figure2A_pca_scatter.png` through `figure2G_quadratic_fit.png`, `figure3A_avg_tfm.png`, and `figure3B_cohens_d.png`, `figure3C_cohens_d.png` and `figure3D_cohens_d.png`.

**To reproduce Figure 1B:**

```bash
Rscript figure1B_clarke_error_grid.R
```

This produces `figure1B_clarke_error_grid.png` and prints a Clarke-zone summary table (points, %, A+B cumulative %) to the console.

**Expected run time:** under 15 seconds for all Python figures combined on a standard desktop, with no GPU. The R script runs in a few seconds.

**Expected output:** figures matching those published in the manuscript. Because the shared data is a 100-recording stratified subsample rather than the full cohort, exact values (point positions, regression coefficients, colour-map ranges) will differ slightly from the published version, but the overall patterns (direction of correlations, cluster locations, effect-size signs) should match.

## Instructions for use

### Reproducing the manuscript figures

Each block in `figures_code_review.py` is self-contained and independent of the others. Run the whole file for all figures, or copy out a single block to regenerate one figure. Every block states at the top which data file it reads and which image it writes.

| Figure | Data file | Script |
|---|---|---|
| 1A | `figure1_source_data.csv` | `figures_code_review.py` |
| 1B | `figure1_source_data.csv` | `figure1B_clarke_error_grid.R` |
| 1C | `figure1c_source_data.csv` | `figures_code_review.py` |
| 2A, 2B | `figure2_source_data.csv` | `figures_code_review.py` |
| 2C, 2D | `figure2cd_source_data.npz` | `figures_code_review.py` |
| 2E, 2F, 2G | `figure2efg_source_data.npz` | `figures_code_review.py` |
| 3A, 3B–D | `figure3_source_data.npz` | `figures_code_review.py` |

### Running on your own data

Each block reads a plainly structured CSV or NPZ file. To reuse a block on a new dataset, format your data to match the columns or keys documented in that block's header comment (e.g. Figures 2A–B need `pc1`, `pc2` and `fpg` columns; Figures 3A–D need `images` (N, 64, 64, C), `fpg_bin3` (N,) and `channels` (C,) in an .npz file). No part of the plotting code is tied to this study's cohort except the FPG bin edges (<100 / 100–125 / ≥126 mg/dL, the standard ADA fasting-glucose categories), which can be edited directly in the script if a different binning is needed.