# Round 13 · Saved 41-condition independent-training source

<!-- portfolio-doc-nav:start -->

[Project overview](../README.md) · [View portfolio ↗](https://puvkid.github.io/PUVKID/?lang=en#project=CXR-Privacy-Lab&view=doc&file=en%2Fdocs%2Fround13.md)

**Reading levels** · [1 Beginner](#user-content-reading-level-1) · [2 Explorer](#user-content-reading-level-2) · [3 Practitioner](#user-content-reading-level-3) · [4 Advanced](#user-content-reading-level-4) · [5 Expert](#user-content-reading-level-5)

[한국어](../../13%EC%B0%A8/docs/%EC%B0%A8%EC%88%98%EC%84%A4%EB%AA%85.md)

<!-- portfolio-doc-nav:end -->

<div id="reading-level-1"></div>

## LEVEL 1 - Beginner

[Same level in Korean](../../13차/docs/차수설명.md#user-content-reading-level-1) · [Previous documented round (10)](round10.md#user-content-reading-level-1) · [Next · 14](round14.md#user-content-reading-level-1)

Source validation and actual training results are distinct.

| Item | Behavior and condition | Meaning and boundary |
| :--- | :--- | :--- |
| **Problem** | Verify whether two X-rays belong to one patient and retrieve matching patients | Greater attack success indicates greater re-identification under that attack |
| **Conditions** | Original 1 + blur 20 + mosaic 20 = 41 | Independent ImageNet initialization and seed 3 for each condition |
| **Saved revision** | Repaired source and CPU-scoped validation | No actual training was started in this revision |
| **Interpretation** | Retain errors and unmeasured states | Missing performance is neither zero nor success |

<div id="reading-level-2"></div>

## LEVEL 2 - Explorer

[Same level in Korean](../../13차/docs/차수설명.md#user-content-reading-level-2) · [Previous documented round (10)](round10.md#user-content-reading-level-2) · [Next · 14](round14.md#user-content-reading-level-2)

Source validation and actual training results are distinct.

| Item | Behavior and condition | Meaning and boundary |
| :---: | :--- | :--- |
| **Data** | NIH training/internal evaluation; COVID external test | COVID is excluded from training and calibration |
| **Flow** | Calibrate nMSE on NIH training samples → prepare → verification → retrieval head → full retrieval → evaluate | Equal nMSE is not equal privacy |
| **Retrieval** | Exclude the exact query image index | Removing the first neighbor unconditionally is retained only as an author-style auxiliary comparison |
| **Separation** | Image separation, patient separation and duplicate checks differ | NIH and COVID results are not pooled into one accuracy |

<div id="reading-level-3"></div>

## LEVEL 3 - Practitioner

[Same level in Korean](../../13차/docs/차수설명.md#user-content-reading-level-3) · [Previous documented round (10)](round10.md#user-content-reading-level-3) · [Next · 14](round14.md#user-content-reading-level-3)

Source validation and actual training results are distinct.

| Item | Behavior and condition | Meaning and boundary |
| :--- | :--- | :--- |
| **Implementation** | src/cxr13 preparation, training, evaluation, seals and tests | This public copy is a Python-source subset |
| **Original execution boundary** | The Windows revision-13 runner restricts execution to the original E research directory | Restriction retained; installer ZIP, embedded PowerShell package and private environment are not distributed |
| **Resume** | Restore model, optimizer, scheduler, AMP, CBM and RNG for the same condition | Reject other-condition checkpoints and changed source/environment |
| **Checks** | Distinguish changed-scope CPU and synthetic test evidence | Do not claim a final 48/48 aggregate pass or CUDA success |

<div id="reading-level-4"></div>

## LEVEL 4 - Advanced

[Same level in Korean](../../13차/docs/차수설명.md#user-content-reading-level-4) · [Previous documented round (10)](round10.md#user-content-reading-level-4) · [Next · 14](round14.md#user-content-reading-level-4)

Source validation and actual training results are distinct.

| Item | Behavior and condition | Meaning and boundary |
| :--- | :--- | :--- |
| **Completion contract** | READY, condition, initialization, preceding weights, history and evaluation seals | File existence alone is insufficient |
| **Repair** | Separate the Torch parent from a FAISS child process | Retain actual FAISS IndexFlatL2 without permitting duplicate OpenMP runtimes |
| **Evaluation** | AUC, accuracy, specificity, recall, precision, F1; P@1, mAP@R, R-Precision | Separate valid-query, gallery, patient and singleton denominators |
| **Failure** | Reject timeouts, child failures, damaged files and mismatched results | Retain the original failure instead of merging it into success |

<div id="reading-level-5"></div>

## LEVEL 5 - Expert

[Same level in Korean](../../13차/docs/차수설명.md#user-content-reading-level-5) · [Previous documented round (10)](round10.md#user-content-reading-level-5) · [Next · 14](round14.md#user-content-reading-level-5)

Source validation and actual training results are distinct.

| Item | Behavior and condition | Meaning and boundary |
| :--- | :--- | :--- |
| **Verification** | Siamese ResNet50, input256, RNP, Adam 1e−4, BCE logits, batch32, max100/patience5 | Fixed 50,000 validation pairs differs from per-epoch author RNP regeneration |
| **Retrieval** | ResNet50, input1024, concatenated Max/Avg5×5, embedding128, CBM128, block8 | SGD/OneCycle, head30 then full50 epochs |
| **Evaluation precision** | FP32 embedding evaluation with batch32 | Separate from mixed-precision training |
| **Reproduction limit** | Compare with fixed author commit 880168f564afa07936a8d8fb3b868b140ab937d9 and paper | Bitwise equality in modern Torch/CUDA/FAISS and reproduction of paper metrics remain unproven |
