# Stage B evidence amendment - package v1.0.1

This directory closes the only qualified empirical interval in package v1.0 while leaving the scientific simulation protocol at v1.0.

## Accepted evidence

- `source_stageB_intervals_attached.json` is preserved byte-for-byte from the attached package. SHA-256: `fe8dbcadc9fec8df57dfaad32c726ec88305965d8b95874f8d20320c41d29ab5`.
- `source_performance_ladder_attached.json` extracts only the non-identifying S, B, and F performance fields needed to validate the interval source. Its parent calibration object had SHA-256 `9a6d79218ab1cddf672e8e56af019c549d392a8c086af18a6d61a779cbc9ef0e`.
- `stageB_intervals_authoritative_v1.0.1.json` normalises the accepted evidence, records both exact source representations, and preserves the paired intervals.
- Reported bootstrap: 2,000 patient-cluster draws, seed 20260819.
- Governing terminal package: `Aim1_Terminal_Gate_Package_v1.0.zip`, SHA-256 `e270be4edbdbf742abf454b46491ba0cec4b384c3d9b547deeffed4e8b9ec943`.

## Controlled-data boundary

The patient-level NPZ arrays and patient identifiers are not copied into this public simulation package. The present environment received the hash-backed aggregate interval summary, not the original NPZ arrays. Controlled users can independently audit the summary with `../compute_authoritative_stageB_intervals.py`, which validates cohort dimensions, cross-file outcome/patient arrays, and exact sealed-OOF AUROCs before bootstrapping.

## Reporting convention

At manuscript precision, B-S is -0.0075 (95% CI -0.0259 to +0.0096) and F-B is +0.0167 (95% CI -0.0069 to +0.0393). B-S log loss is +0.00711 (95% CI +0.00022 to +0.01445), with positive values favouring the spline.

Fields called `prob_gt_0` in the source JSON are descriptive fractions of bootstrap draws above zero. They are not posterior probabilities and are not presented as such.

## Material deliberately not merged

The attachment's same-calendar-day Stage C panel calibration was not adopted because it permits post-index same-day laboratory values and does not reconstruct the terminal timestamp-safe feature matrix. Its median absolute panel-baseline correlation of 0.130 is not a valid estimate of the synthetic proxy parameter `rho_P`. The abbreviated attached Stage D specification and relaxed MCSE threshold were also not adopted because the existing v1.0 human and machine protocol is more complete and remains governing.
