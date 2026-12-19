# Predict with logistic regression

*New in 0.5.0-2 (Stage 2 preview).*

Logistic regression now has two goals. Choose one in the first setting, **Goal**:

| Goal | Question it answers | What you get |
|---|---|---|
| **Explain** (default) | Which factors change the chance of the outcome? | One model on all rows, odds ratios with confidence intervals, p-values, pseudo-R². Unchanged from earlier versions. |
| **Predict** | How well does the model classify cases it has never seen? | Performance on unseen cases: AUC with a 95% confidence interval, balanced accuracy, sensitivity, specificity, precision, F1, Brier score, a confusion matrix, an ROC curve and a calibration plot. |

![Predict mode: settings, plain-language answer and performance on unseen cases](../assets/screenshots/logistic-predict.png)

## How the model is tested

*How to test the model* offers:

- **Train/test split**: the model learns from 80% of the rows (*Test share* 0.2) and is scored on the rest.
- **k-fold cross-validation**: every row is used for testing once; the metrics are the mean over the folds.
- **Repeated k-fold cross-validation**: the same, repeated with different splits, for steadier numbers.

*Keep the outcome balance in every split* (on by default) keeps the share of each outcome value the same in
every part. *Random seed* (42 by default) fixes the split: the same seed gives the same numbers.

## No information leaks from the test rows

Everything that learns from data is fitted on the training rows only, inside one scikit-learn pipeline:

- the median or most common value used to fill missing values (*Missing predictor values* → *Fill in*);
- the mean and standard deviation used to standardise numeric predictors;
- the categories turned into indicator columns;
- the model itself;
- an optimised threshold (*Choose the threshold* → *Youden* or *Best F1*).

A test changes the test rows (extreme values, missing values, new categories) and checks that nothing
learned from the training rows moves (`tests/unit/test_logistic_predict.py`).

## Reading the result

- **AUC** (area under the ROC curve): 0.5 is chance, 1 is perfect. Its 95% confidence interval uses
  DeLong's method; the values match a base-R implementation on the same data (`tests/unit/test_roc.py`).
- **Balanced accuracy** is the mean of sensitivity and specificity. Accuracy is shown too, but never
  alone: when one outcome is rare, predicting the common one for everyone already gives a high accuracy.
- **Brier score**: the mean squared distance between the predicted probability and what happened (0 is
  perfect).
- **Checks** warn when the rarer outcome is under 10% of the cases, when there are fewer than 10 events per
  coefficient, when *Class weight: balanced* makes the probabilities uncalibrated, and when the predictors
  separate the outcome perfectly without a penalty.
- **Coefficients** are on the standardised scale when standardisation is on. Predict mode gives no
  p-values: use Explain to test effects.

## Expert settings

*Penalty* (L2, L1, elastic net, none), *C* (smaller means a stronger penalty), *L1 share*, *Solver*, *Max
iterations* and *Class weight*. L1 and elastic net need the solver *Automatic*, *saga*, *newton-cd* or
*newton-cd-gram*; another choice is flagged on the field before anything runs.

## Code export

The Python export rebuilds the same pipeline with the same seed and prints the same numbers (checked by
`tests/unit/test_codegen.py`). Base R has no scikit-learn: the R export says so and gives a clearly labelled
approximation (a stratified hold-out with `glm`), whose split and numbers differ.
