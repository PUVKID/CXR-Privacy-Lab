<!-- ky-reader:start -->
<p align="center"><a href="../../../../README.md"><img src="../../../../assets/ky/mark.svg" alt="Home" width="24"/></a> &nbsp; <a href="PROVENANCE.md">한국어</a> &nbsp; · &nbsp; <a href="../../../../en/README.md">English overview</a> &nbsp; · &nbsp; <a href="https://puvkid.github.io/PUVKID/?lang=ko#project=CXR-Privacy-Lab&amp;view=doc&amp;file=10%EC%B0%A8%2Fsrc%2Ftraining%2F_vendor%2FPROVENANCE.md"><strong>웹에서 보기 ↗</strong></a></p>
<p align="center"><a href="../../../../docs/%EC%9D%BD%EA%B8%B0%EC%95%88%EB%82%B4/%EB%A0%88%EB%B2%A81.md"><img src="../../../../assets/ky/l1.svg" alt="Level 1 · Beginner" width="16%"/></a> <a href="../../../../docs/%EC%9D%BD%EA%B8%B0%EC%95%88%EB%82%B4/%EB%A0%88%EB%B2%A82.md"><img src="../../../../assets/ky/l2.svg" alt="Level 2 · Explorer" width="16%"/></a> <a href="../../../../docs/%EC%9D%BD%EA%B8%B0%EC%95%88%EB%82%B4/%EB%A0%88%EB%B2%A83.md"><img src="../../../../assets/ky/l3.svg" alt="Level 3 · Practitioner" width="16%"/></a> <a href="../../../../docs/%EC%9D%BD%EA%B8%B0%EC%95%88%EB%82%B4/%EB%A0%88%EB%B2%A84.md"><img src="../../../../assets/ky/l4.svg" alt="Level 4 · Advanced" width="16%"/></a> <a href="../../../../docs/%EC%9D%BD%EA%B8%B0%EC%95%88%EB%82%B4/%EB%A0%88%EB%B2%A85.md"><img src="../../../../assets/ky/l5.svg" alt="Level 5 · Expert" width="16%"/></a></p>
<p align="center"><img src="../../../../assets/ky/rule.svg" alt="" width="560"/></p>
<!-- ky-reader:end -->

# pytorch-metric-learning 0.9.94

<img src="../../../../assets/ky/section.svg" width="46" height="5" alt=""/>


**Repository**: https://github.com/KevinMusgrave/pytorch-metric-learning

Tag: `v0.9.94`

Commit: `f04e38c496c5c271381bb559795cd32ae4f68744`

The `pytorch_metric_learning` directory is copied byte-for-byte from the
upstream `src/pytorch_metric_learning` directory. Its MIT license is included
as `PML-LICENSE.txt`. The parent research code is licensed separately.

The original CrossBatchMemory does not register its queue as checkpoint
buffers. `training/losses.py` adds a serializable buffer adapter around this
unmodified upstream implementation. Loss, distance, reduction, and memory
enqueue behavior are delegated to upstream, including enqueue during
validation. No installed recent pytorch-metric-learning package is substituted.

Python 3.12 may emit harmless invalid-regex-escape SyntaxWarnings from the
historical code; PyTorch 2.x may emit a meshgrid deprecation warning. These
are upstream compatibility warnings, not an assertion of identical GPU bits.
