# Full configuration comparison

Baseline: `0aa2c4a3ba686ab4f1de4396b14bde6eb0311adc`. This file itself is excluded.

비공개 저장소를 가리키던 비교 줄은 공개 열람본에서 가렸습니다. / Lines referring to a private repository are redacted in this public copy.

~~~~~diff
diff --git a/.github/publication-queue.json b/.github/publication-queue.json
index a6d6f7e..7123082 100644
--- a/.github/publication-queue.json
+++ b/.github/publication-queue.json
@@ -8,6 +8,13 @@
       "not_before": "2026-12-04T09:00:00+09:00",
       "payload_commit": "c0326bc652cd28a975c79b843152d07e4e99b2a2",
       "payload_sha256": "1817c0736b2397d763107c14ee78196cb415f4827da94228f31a1eaad23d4496"
+    },
+    {
+      "id": "cxr15-manager-tools",
+      "date": "2026-12-11",
+      "not_before": "2026-12-11T09:00:00+09:00",
+      "payload_commit": "bfe8499007f750583aeb8b69afeb9cc47724f616",
+      "payload_sha256": "e2ac8ca524f27465a0d91386422fd7e488f5f1e4ec234abf24d6bfcd35cb74a3"
     }
   ]
 }
\ No newline at end of file
diff --git a/docs/queued-central-backlog.md b/docs/queued-central-backlog.md
new file mode 100644
index 0000000..dc9c92c
--- /dev/null
+++ b/docs/queued-central-backlog.md
@@ -0,0 +1,12 @@
+# 누락 개발 이력 예약 / Verified research and development queue
+
+| Project | Date (09:00 KST) | Scope | Review branch |
+|---|---|---|---|
+[비공개 항목 가림 / Private entry redacted]
+| Consumer 16·17차 · 자료 적격성과 연구 마감 / Consumer rounds 16–17 eligibility and closeout | 2026-12-09 | Two verification tools and source-scope aggregates; no new fit; unpublished manuscripts remain private. | [Source](https://github.com/PUVKID/Consumer-Response-Transfer-Project/tree/b6e662c604e5d721384351266d55356070e56e7c) |
+| Shuckle WallPaper 6차 · 완성 배경화면 / Shuckle WallPaper round 6 completed assets | 2026-12-10 | Six completed media files and original usage guide; existing logo, contact layout and prior artwork preserved. | [Source](https://github.com/PUVKID/PUVKID/tree/0eaa5df5d5c481e6950bd23a02886448c9b5ba31) |
+| CXR 15차 · 완성 관리 도구 / CXR round 15 completed manager utilities | 2026-12-11 | Five utility source files only; requires the separate running experiment environment. No final training result, real review ZIP, patient data or weights. | [Source](https://github.com/PUVKID/CXR-Privacy-Lab/tree/2be76dda072520aaa51b6583e229e79d25f1bc43) |
+
+**Daily 09:00 KST; retry 10:00 KST.** Existing allocations remain unchanged. Source preimages and payload hashes must match. Queue registration is not completed scheduled main publication. Original research and running apps remain untouched. No contribution-color guarantee.
+
+[설정 전체 비교 / Full configuration diff](queued-central-backlog-full.md)
~~~~~
