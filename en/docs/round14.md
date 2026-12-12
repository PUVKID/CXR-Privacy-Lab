<!-- ky-reader:start -->
<p align="center"><a href="../README.md"><img src="../../assets/ky/mark.svg" alt="Home" width="24"/></a> &nbsp; <a href="../../14%EC%B0%A8/docs/%EC%B0%A8%EC%88%98%EC%84%A4%EB%AA%85.md">한국어</a> &nbsp; · &nbsp; <a href="round14.md">English</a> &nbsp; · &nbsp; <a href="https://puvkid.github.io/PUVKID/?lang=en#project=CXR-Privacy-Lab&amp;view=doc&amp;file=en%2Fdocs%2Fround14.md"><strong>Open explorer ↗</strong></a></p>
<p align="center"><a href="#reading-level-1"><img src="../../assets/ky/l1.svg" alt="Level 1 · Beginner" width="16%"/></a> <a href="#reading-level-2"><img src="../../assets/ky/l2.svg" alt="Level 2 · Explorer" width="16%"/></a> <a href="#reading-level-3"><img src="../../assets/ky/l3.svg" alt="Level 3 · Practitioner" width="16%"/></a> <a href="#reading-level-4"><img src="../../assets/ky/l4.svg" alt="Level 4 · Advanced" width="16%"/></a> <a href="#reading-level-5"><img src="../../assets/ky/l5.svg" alt="Level 5 · Expert" width="16%"/></a></p>
<p align="center"><img src="../../assets/ky/rule.svg" alt="" width="560"/></p>
<!-- ky-reader:end -->

# Round 14 · Read-only experiment dashboard

[한국어](../../14차/docs/차수설명.md)

<a id="reading-level-1"></a>

<img src="../../assets/ky/section.svg" width="46" height="5" alt=""/>

## LEVEL 1 - Beginner

**The viewer is not an experiment controller.**

| Item | Behavior and condition | Meaning and boundary |
| :---: | :--- | :--- |
| **Purpose** | Read-only display of saved revision-13 records | No training start, stop or resume control |
| **Views** | Eight views: overview, conditions, curves, media, evaluation, data, methods and verification | Do not fabricate scores or images |
| **State** | Separate not-run, completed and awaiting verification | Saved state does not prove process liveness |

<a id="reading-level-2"></a>

<img src="../../assets/ky/section.svg" width="46" height="5" alt=""/>

## LEVEL 2 - Explorer

**The viewer is not an experiment controller.**

| Item | Behavior and condition | Meaning and boundary |
| :--- | :--- | :--- |
| **Input** | Revision-13 records, calibration, seals and media from this project | Do not mix revision-7 or revision-10 results |
| **Flow** | Check local files → state adapter → GET API → browser | Refresh saved records every three seconds |
| **Representation** | 41 conditions × verification, retrieval head and full retrieval | Before calibration, show level identifiers and uncalibrated status |

<a id="reading-level-3"></a>

<img src="../../assets/ky/section.svg" width="46" height="5" alt=""/>

## LEVEL 3 - Practitioner

**The viewer is not an experiment controller.**

| Item | Behavior and condition | Meaning and boundary |
| :---: | :--- | :--- |
| **Run** | Node server.mjs --port 8787 or the read-only PowerShell launcher | Do not launch the training PowerShell file to open this dashboard |
| **Dependencies** | Node standard library and Python bridge for completed-result seals | Use CXR_DASHBOARD_PYTHON or python on PATH; research dependencies remain separate |
| **Public tests** | npm test runs synthetic Node adapter tests | Browser tests require installed Playwright and a separate read-only server |

<a id="reading-level-4"></a>

<img src="../../assets/ky/section.svg" width="46" height="5" alt=""/>

## LEVEL 4 - Advanced

**The viewer is not an experiment controller.**

| Item | Behavior and condition | Meaning and boundary |
| :--- | :--- | :--- |
| **Read boundary** | Accept loopback Host and GET/HEAD; POST405 and unknown API404 | Reject path traversal, symbolic links and oversized files |
| **Completion verification** | Validate canonical condition, calibration fingerprint, source, weights, history and result seals | Unverified completion records are not confirmed results |
| **Cache** | Invalidate verification cache after source or result changes | Exclude mismatched conditions and phase histories |

<a id="reading-level-5"></a>

<img src="../../assets/ky/section.svg" width="46" height="5" alt=""/>

## LEVEL 5 - Expert

**The viewer is not an experiment controller.**

| Item | Behavior and condition | Meaning and boundary |
| :--- | :--- | :--- |
| **Inherited evidence** | Six Node tests, three separate synthetic seal checks; 1440/768/390px and eight views | Bound to original source on 2026-11-25; not medical-data or GPU training evidence |
| **Interaction** | Zero values, mAP@R, hover/focus/Enter/Escape, touch, zoom, themes and selection persistence | Synthetic curves and shapes replace browser responses; they are not research results |
| **This public copy** | Make the Python fallback and browser imports portable | Recheck the changed adapter with current Node tests; do not claim all browser tests were rerun |
| **Excluded** | Medical images, source lists, weights, private instructions and operational records | No newly completed experimental performance is presented |
