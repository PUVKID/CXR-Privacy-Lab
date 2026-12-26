<!-- portfolio-doc-nav:start -->

[Project overview](../../README.md) · [한국어](../../../docs/%EC%9D%BD%EA%B8%B0%EC%95%88%EB%82%B4/%EB%A0%88%EB%B2%A82.md) · [View portfolio ↗](https://puvkid.github.io/PUVKID/?lang=en#project=CXR-Privacy-Lab&view=level&level=2)

**Reading levels** · [1 Beginner](level1.md) · **2 Explorer** · [3 Practitioner](level3.md) · [4 Advanced](level4.md) · [5 Expert](level5.md)

<!-- portfolio-doc-nav:end -->

# LEVEL 2 - Explorer

## Follow data from condition to evaluation

Revision 13 describes 41 conditions: one original condition, 20 blur levels and 20 mosaic levels. Each condition has its own initialization and training record. NIH supplies training and internal evaluation observations. The COVID collection is reserved for external testing and stays out of calibration and training.

| Stage | What to look for |
| --- | --- |
| Calibration | The normalized mean squared error (nMSE) of a transformation uses NIH training samples. |
| Verification | Pair scores record how a model distinguishes matching and nonmatching patients. |
| Retrieval | Query results are interpreted using the documented gallery, query exclusions and denominators. |
| Viewer | Revision 14 reads saved records; its display does not establish whether a process is currently running. |

Matching nMSE does not establish matching privacy effects.

## Steps and supporting material

| Revision | Scope | Same-level guide |
| --- | --- | --- |
| **Round 1** | Local evaluation controls | [English](../round1.md#user-content-reading-level-2) · [한국어](../../../1차/README.md#user-content-reading-level-2) |
| **Round 2** | Read-only reproduction audit | [English](../round2.md#user-content-reading-level-2) · [한국어](../../../2차/README.md#user-content-reading-level-2) |
| **Round 3** | Separate fresh-training path | [English](../round3.md#user-content-reading-level-2) · [한국어](../../../3차/README.md#user-content-reading-level-2) |
| **Round 4** | Korean paths and exact duplicate checks | [English](../round4.md#user-content-reading-level-2) · [한국어](../../../4차/README.md#user-content-reading-level-2) |
| **Round 5** | External COVID set refinement | [English](../round5.md#user-content-reading-level-2) · [한국어](../../../5차/README.md#user-content-reading-level-2) |
| **Round 6** | Evaluation stages and strength navigation | [English](../round6.md#user-content-reading-level-2) · [한국어](../../../6차/README.md#user-content-reading-level-2) |
| **Round 7** | Fresh training with the authors’ lists | [English](../round7.md#user-content-reading-level-2) · [한국어](../../../7차/README.md#user-content-reading-level-2) |
| **Round 8** | Independent viewer for Revision 7 | [English](../round8.md#user-content-reading-level-2) · [한국어](../../../8차/README.md#user-content-reading-level-2) |
| **Round 9** | Training progress and loss history | [English](../round9.md#user-content-reading-level-2) · [한국어](../../../9차/README.md#user-content-reading-level-2) |
| **Round 10** | Independent training for each strength | [English](../round10.md#user-content-reading-level-2) · [한국어](../../../10차/README.md#user-content-reading-level-2) |
| **Round 13** | Source repair and CPU-scoped checks | [English](../round13.md#user-content-reading-level-2) · [한국어](../../../13차/docs/차수설명.md#user-content-reading-level-2) |
| **Round 14** | Read-only display of saved experiment records | [English](../round14.md#user-content-reading-level-2) · [한국어](../../../14차/docs/차수설명.md#user-content-reading-level-2) |
| **Round 15** | Integrated manager source and synthetic checks | [English](../round15.md#user-content-reading-level-2) · [한국어](../../../15차/docs/차수설명.md#user-content-reading-level-2) |

[Complete Korean reading guide](../../../docs/읽기안내/레벨2.md) · [Original paper (DOI)](https://doi.org/10.1038/s41598-022-19045-3) · [PubMed record](https://pubmed.ncbi.nlm.nih.gov/36050406/) · [PMC full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC9434540/)
