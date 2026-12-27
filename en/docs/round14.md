# Round 14 · Read-only experiment dashboard

<!-- portfolio-doc-nav:start -->

[Project overview](../README.md) · [View portfolio ↗](https://puvkid.github.io/PUVKID/?lang=en#project=CXR-Privacy-Lab&view=doc&file=en%2Fdocs%2Fround14.md)

**Reading levels** · [1 Beginner](#user-content-reading-level-1) · [2 Explorer](#user-content-reading-level-2) · [3 Practitioner](#user-content-reading-level-3) · [4 Advanced](#user-content-reading-level-4) · [5 Expert](#user-content-reading-level-5)

[한국어](../../14%EC%B0%A8/docs/%EC%B0%A8%EC%88%98%EC%84%A4%EB%AA%85.md)

<!-- portfolio-doc-nav:end -->

<div id="reading-level-1"></div>

## LEVEL 1 - Beginner

[Same level in Korean](../../14차/docs/차수설명.md#user-content-reading-level-1) · [Previous · 13](round13.md#user-content-reading-level-1) · [Next · 15](round15.md#user-content-reading-level-1)

**The viewer is not an experiment controller.**

| Item | Behavior and condition | Meaning and boundary |
| :---: | :--- | :--- |
| **Purpose** | Read-only display of saved revision-13 records | No training start, stop or resume control |
| **Views** | Eight views: overview, conditions, curves, media, evaluation, data, methods and verification | Do not fabricate scores or images |
| **State** | Separate not-run, completed and awaiting verification | Saved state does not prove process liveness |

<div id="reading-level-2"></div>

## LEVEL 2 - Explorer

[Same level in Korean](../../14차/docs/차수설명.md#user-content-reading-level-2) · [Previous · 13](round13.md#user-content-reading-level-2) · [Next · 15](round15.md#user-content-reading-level-2)

**The viewer is not an experiment controller.**

| Item | Behavior and condition | Meaning and boundary |
| :--- | :--- | :--- |
| **Input** | Revision-13 records, calibration, seals and media from this project | Do not mix revision-7 or revision-10 results |
| **Flow** | Check local files → state adapter → GET API → browser | Refresh saved records every three seconds |
| **Representation** | 41 conditions × verification, retrieval head and full retrieval | Before calibration, show level identifiers and uncalibrated status |

<div id="reading-level-3"></div>

## LEVEL 3 - Practitioner

[Same level in Korean](../../14차/docs/차수설명.md#user-content-reading-level-3) · [Previous · 13](round13.md#user-content-reading-level-3) · [Next · 15](round15.md#user-content-reading-level-3)

**The viewer is not an experiment controller.**

| Item | Behavior and condition | Meaning and boundary |
| :---: | :--- | :--- |
| **Run** | Node server.mjs --port 8787 or the read-only PowerShell launcher | Do not launch the training PowerShell file to open this dashboard |
| **Dependencies** | Node standard library and Python bridge for completed-result seals | Use CXR_DASHBOARD_PYTHON or python on PATH; research dependencies remain separate |
| **Public tests** | npm test runs synthetic Node adapter tests | Browser tests require installed Playwright and a separate read-only server |

<div id="reading-level-4"></div>

## LEVEL 4 - Advanced

[Same level in Korean](../../14차/docs/차수설명.md#user-content-reading-level-4) · [Previous · 13](round13.md#user-content-reading-level-4) · [Next · 15](round15.md#user-content-reading-level-4)

**The viewer is not an experiment controller.**

| Item | Behavior and condition | Meaning and boundary |
| :--- | :--- | :--- |
| **Read boundary** | Accept loopback Host and GET/HEAD; POST405 and unknown API404 | Reject path traversal, symbolic links and oversized files |
| **Completion verification** | Validate canonical condition, calibration fingerprint, source, weights, history and result seals | Unverified completion records are not confirmed results |
| **Cache** | Invalidate verification cache after source or result changes | Exclude mismatched conditions and phase histories |

<div id="reading-level-5"></div>

## LEVEL 5 - Expert

[Same level in Korean](../../14차/docs/차수설명.md#user-content-reading-level-5) · [Previous · 13](round13.md#user-content-reading-level-5) · [Next · 15](round15.md#user-content-reading-level-5)

**The viewer is not an experiment controller.**

| Item | Behavior and condition | Meaning and boundary |
| :--- | :--- | :--- |
| **Inherited evidence** | Six Node tests, three separate synthetic seal checks; 1440/768/390px and eight views | Bound to original source on 2026-11-25; not medical-data or GPU training evidence |
| **Interaction** | Zero values, mAP@R, hover/focus/Enter/Escape, touch, zoom, themes and selection persistence | Synthetic curves and shapes replace browser responses; they are not research results |
| **This public copy** | Make the Python fallback and browser imports portable | Recheck the changed adapter with current Node tests; do not claim all browser tests were rerun |
| **Excluded** | Medical images, source lists, weights, private instructions and operational records | No newly completed experimental performance is presented |
