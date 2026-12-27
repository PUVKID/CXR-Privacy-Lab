# Round 15 · Integrated manager and review-bundle tools

<!-- portfolio-doc-nav:start -->

[Project overview](../README.md) · [한국어](../../15%EC%B0%A8/docs/%EC%B0%A8%EC%88%98%EC%84%A4%EB%AA%85.md) · [View portfolio ↗](https://puvkid.github.io/PUVKID/?lang=en#project=CXR-Privacy-Lab&view=doc&file=en%2Fdocs%2Fround15.md)

**Reading levels** · [1 Beginner](#user-content-reading-level-1) · [2 Explorer](#user-content-reading-level-2) · [3 Practitioner](#user-content-reading-level-3) · [4 Advanced](#user-content-reading-level-4) · [5 Expert](#user-content-reading-level-5)

<!-- portfolio-doc-nav:end -->

<div id="reading-level-1"></div>

## LEVEL 1 - Beginner

[Same level in Korean](../../15차/docs/차수설명.md#user-content-reading-level-1) · [Previous · 14](round14.md#user-content-reading-level-1)

| Tool | Purpose | Scope |
| :--- | :--- | :--- |
| **Integrated manager** | Request recovery, open dashboard, create review/full ZIP | Local Windows utility |
| **Review ZIP** | Collect source, configuration, logs, inventories and observed state | Not a public-release package |
| **Research result** | Round 15 remains in progress | No final performance or paper claim |

<div id="reading-level-2"></div>

## LEVEL 2 - Explorer

[Same level in Korean](../../15차/docs/차수설명.md#user-content-reading-level-2) · [Previous · 14](round14.md#user-content-reading-level-2)

| Step | Behavior |
| ---: | :--- |
| **1** | Read owner, user intent and queue state |
| **2** | Keep a live run; respect completion and baseline-review holds |
| **3** | Request permitted checkpoint recovery once |
| **4** | Open port8790 without terminating another port owner |

Automatic recovery respects user pause/stop. Only an explicit recovery-button click preserves the prior intent and requests a new recovery.

<div id="reading-level-3"></div>

## LEVEL 3 - Practitioner

[Same level in Korean](../../15차/docs/차수설명.md#user-content-reading-level-3) · [Previous · 14](round14.md#user-content-reading-level-3)

| Requirement | Contract |
| :---: | :--- |
| **Layout** | Place 15차/ and 통합관리/ as siblings in the experiment project |
| **Environment** | Pinned project Python, Node, Windows PowerShell and WinForms |
| **Dependencies** | Round 15 server.mjs, control_bridge.py,실행_안정화_재개.py and project recovery launcher |
| **Launch** | Use 통합관리/더블클릭_실행.cmd only with the original runtime dependencies available |

This release contains utility source excerpts, not the complete running round 15 environment or dataset.

It is not standalone without the server and training files. Publication preparation does not launch the manager.

<div id="reading-level-4"></div>

## LEVEL 4 - Advanced

[Same level in Korean](../../15차/docs/차수설명.md#user-content-reading-level-4) · [Previous · 14](round14.md#user-content-reading-level-4)

| Boundary | Implementation |
| :--- | :--- |
| **Duplication** | Named GUI mutex and live-manager count |
| **Recovery refusal** | Missing state, incomplete migration or integrity/leakage/nonfinite error candidates |
| **Retries** | Do not repeatedly retry when launch is unconfirmed after 10 seconds |
| **Collection** | Do not follow symlinks or junctions; record partial reads and missing files |
| **Storage** | Check source size plus 1 GiB reserve; write a separate temporary ZIP first |

<div id="reading-level-5"></div>

## LEVEL 5 - Expert

[Same level in Korean](../../15차/docs/차수설명.md#user-content-reading-level-5) · [Previous · 14](round14.md#user-content-reading-level-5)

| Evidence and limits | Meaning |
| :--- | :--- |
| **Original producer checks** | Five synthetic collection tests, ten recovery-decision cases and WinForms construction check |
| **Snapshot** | Sequential reads, not a single simultaneous snapshot |
| **Confidentiality** | Review filters do not guarantee removal of all secrets or personal data; full backup may include environments, images and weights |
| **Excluded** | Actual ZIPs, system observations, Windows logs, patient lists, images, models and unpublished manuscripts |
| **Research status** | Do not infer final performance, successful restoration or uninterrupted completion |
