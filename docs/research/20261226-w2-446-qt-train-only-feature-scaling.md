# W2 #446 — train-only Q_t scaling and missingness

## Scope

This is a deterministic, synthetic-testable preprocessing utility. It supports the existing Q_t v1 row and the separate Q_t v2 candidate bundle without changing either producer, their ordered schemas, eligibility rules or source values. It is not connected to production inference, training, calibration, dashboard, decision or execution code.

## Schema identity

| Input | Schema identity | Continuous columns | Missingness columns |
|---|---|---:|---:|
| Q_t v1 | \`q_t_feature_v1\`, version 1 | 7 | 7 |
| Q_t v2 candidates | \`q_t_feature_v2_candidates_v1\`, version 2 | 3 | 3 |

Each schema keeps its existing order: all continuous columns first, then the matching \`.is_missing\` flags. A fitted scaler binds to one exact schema ID, version, ordered feature names and width. One fit cannot mix v1 and v2 rows, reorder columns, or silently drop any column.

## Frozen train-only calculation

For a continuous column \(j\), let \(T_j\) contain only finite, non-missing values from the explicitly supplied training rows. With \(n_j = |T_j|\):

\[
\mu_j = \frac{1}{n_j}\sum_{x\in T_j}x
\]

\[
\sigma_j = \sqrt{\frac{1}{n_j}\sum_{x\in T_j}(x-\mu_j)^2}
\]

This is the **population** standard deviation (denominator \(n_j\)), not sample standard deviation. All arithmetic uses \`Decimal\` with a local 28-significant-digit context and \`ROUND_HALF_EVEN\`. A column with no non-missing training values is rejected rather than assigned an invented statistic. If \(\sigma_j=0\), its stored scale is exactly 1; otherwise the stored scale is \(\sigma_j\).

For a transform row, a missing continuous value is imputed as \(\mu_j\) before standardisation:

\[
z_j = \frac{x^{*}_j-\mu_j}{s_j}
\]

where \(x^{*}_j=x_j\) when present and \(x^{*}_j=\mu_j\) when missing. Therefore a missing value transforms to exactly zero in that continuous slot. Its original missingness bit is appended unchanged as Decimal 0 or 1; flags are never centred, scaled, clipped or inferred from the imputed value.

No clipping or winsorising is performed. Transform is read-only with respect to fitted state: validation, test and unseen-instrument rows can be transformed but cannot update means, scales or non-missing counts. There is no partial-fit or transform-time refit API. Median/IQR is not implemented; it remains a separately preregistered validation ablation only.

## API and fail-closed behaviour

- \`to_qt_scaling_row()\` adapts only the exact Q_t v1 or v2 row DTO into a frozen, versioned input row.
- \`make_qt_training_rows()\` explicitly wraps the caller-selected training partition. The fit API accepts only \`QTTrainingRows\`, whose partition marker must be \`train\`.
- \`fit_qt_feature_scaler()\` returns immutable schema identity, feature order, training row count, per-column non-missing count, mean and scale.
- \`QTFeatureScaler.transform()\` / \`transform_qt_feature_row()\` accept one row only. They reject schema ID/version/order/width mismatches, malformed missingness, non-finite or non-Decimal values, and inconsistent missing-value/flag pairs.
- An all-missing training column, mixed v1/v2 fit, or malformed row fails closed. Instrument identity and row ID remain metadata and do not enter the feature vector.

The caller is responsible for constructing \`QTTrainingRows\` from the training split only. Validation, test and unseen-instrument partitions must be kept outside that wrapper and passed to \`transform\` after fitting.

## Synthetic verification plan

The new tests cover v1's 14-column and v2's six-column identities; hand-computed mean/population-standard-deviation; exclusion of missing values from fitted statistics; mean imputation and unchanged missingness bits; zero-dispersion scale 1; no clipping; held-out/unseen transform invariance; immutable fitted state; all-missing and mixed-schema rejection; and wrong version/order/width plus malformed/non-finite input rejection.

No model is trained, no calibration is fitted, no real-data row is loaded, and no predictive-performance, event-recall or economic result is produced. #347 still admits zero exact historical ordinary-crypto Q_t rows; this utility does not change that status.