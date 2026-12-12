<!-- ky-reader:start -->
<p align="center"><a href="../../README.md"><img src="../../assets/ky/mark.svg" alt="Home" width="24"/></a> &nbsp; <a href="code-map.md">한국어</a> &nbsp; · &nbsp; <a href="../../en/README.md">English overview</a> &nbsp; · &nbsp; <a href="https://puvkid.github.io/PUVKID/?lang=ko#project=CXR-Privacy-Lab&amp;view=doc&amp;file=13%EC%B0%A8%2Fdocs%2Fcode-map.md"><strong>웹에서 보기 ↗</strong></a></p>
<p align="center"><a href="../../docs/%EC%9D%BD%EA%B8%B0%EC%95%88%EB%82%B4/%EB%A0%88%EB%B2%A81.md"><img src="../../assets/ky/l1.svg" alt="Level 1 · Beginner" width="16%"/></a> <a href="../../docs/%EC%9D%BD%EA%B8%B0%EC%95%88%EB%82%B4/%EB%A0%88%EB%B2%A82.md"><img src="../../assets/ky/l2.svg" alt="Level 2 · Explorer" width="16%"/></a> <a href="../../docs/%EC%9D%BD%EA%B8%B0%EC%95%88%EB%82%B4/%EB%A0%88%EB%B2%A83.md"><img src="../../assets/ky/l3.svg" alt="Level 3 · Practitioner" width="16%"/></a> <a href="../../docs/%EC%9D%BD%EA%B8%B0%EC%95%88%EB%82%B4/%EB%A0%88%EB%B2%A84.md"><img src="../../assets/ky/l4.svg" alt="Level 4 · Advanced" width="16%"/></a> <a href="../../docs/%EC%9D%BD%EA%B8%B0%EC%95%88%EB%82%B4/%EB%A0%88%EB%B2%A85.md"><img src="../../assets/ky/l5.svg" alt="Level 5 · Expert" width="16%"/></a></p>
<p align="center"><img src="../../assets/ky/rule.svg" alt="" width="560"/></p>
<!-- ky-reader:end -->

# 13차 코드 구조 / Source map

<img src="../../assets/ky/section.svg" width="46" height="5" alt=""/>


| 파일 / File | 진입점 / Entry points | 사본 / Copy |
| :--- | :--- | :--- |
| **[src/cxr13/__init__.py](../src/cxr13/__init__.py)** | UI, adapter, tests or licensed font asset | 원본 동일 / unchanged |
| **[src/cxr13/core.py](../src/cxr13/core.py)** | `utc`, `sha`, `digest_object`, `atomic_bytes`, `atomic_json`, `read_json`, `rel`, `stage_file`, `stage_id`, `conditions`, `code_fingerprint`, `experiment_fingerprint`, `validate_root`, `should_stop`, `require_running`, `Log`, `init_run_state`, `update_state` | 원본 동일 / unchanged |
| **[src/cxr13/dashboard.py](../src/cxr13/dashboard.py)** | `fmt`, `bar`, `gpu_info`, `render`, `_manager_live`, `do_resume`, `main` | 원본 동일 / unchanged |
| **[src/cxr13/datasets.py](../src/cxr13/datasets.py)** | `assert_ready`, `PairDataset`, `RetrievalDataset`, `rnp`, `retrieval_mining_order` | 원본 동일 / unchanged |
| **[src/cxr13/evaluate.py](../src/cxr13/evaluate.py)** | `bootstrap`, `verification_metrics`, `retrieval_metrics`, `EvalVerificationDataset`, `_verification`, `_retrieval`, `preserve_partial_evaluation`, `evaluate` | 원본 동일 / unchanged |
| **[src/cxr13/faiss_local.py](../src/cxr13/faiss_local.py)** | `validate_result`, `_preserve_error`, `flat_l2_search` | 원본 동일 / unchanged |
| **[src/cxr13/faiss_worker.py](../src/cxr13/faiss_worker.py)** | `main` | 원본 동일 / unchanged |
| **[src/cxr13/imagenet.py](../src/cxr13/imagenet.py)** | `validate_legacy_bytes`, `_expected_spec`, `validate_state`, `convert_legacy_bytes`, `safe_imagenet_weights` | 원본 동일 / unchanged |
| **[src/cxr13/integrity.py](../src/cxr13/integrity.py)** | `checked_file`, `load_record`, `condition_folder`, `phase_bindings`, `evaluation_binding`, `check_binding`, `_number`, `validate_metrics`, `validate_evaluation`, `validate_condition_complete` | 원본 동일 / unchanged |
| **[src/cxr13/levels.py](../src/cxr13/levels.py)** | `apply`, `samples`, `distortion`, `choose`, `calibrate` | 원본 동일 / unchanged |
| **[src/cxr13/materialize.py](../src/cxr13/materialize.py)** | `inventory_db`, `check_ready`, `save_image`, `representatives`, `prepare_condition`, `check_manifest_files` | 원본 동일 / unchanged |
| **[src/cxr13/model.py](../src/cxr13/model.py)** | `_preserve_running_bn`, `ResNetFeatures`, `VerificationNet`, `PoolConcat`, `RetrievalNet` | 원본 동일 / unchanged |
| **[src/cxr13/pipeline.py](../src/cxr13/pipeline.py)** | `exclusive_manager`, `_import_deps`, `init_imagenet`, `preflight`, `condition_completed`, `run` | 원본 동일 / unchanged |
| **[src/cxr13/protocol.py](../src/cxr13/protocol.py)** | `download_official`, `pairs`, `csv_rows`, `who`, `load` | 원본 동일 / unchanged |
| **[src/cxr13/report.py](../src/cxr13/report.py)** | `_read_jsonl`, `collect_confirmed`, `write_reports` | 원본 동일 / unchanged |
| **[src/cxr13/train.py](../src/cxr13/train.py)** | `seed_everything`, `capture_rng_state`, `restore_rng_state`, `memory_state`, `restore_memory`, `validate_phase_record`, `phase_binding`, `validate_checkpoint`, `sync_history`, `seal_phase`, `atomic_torch`, `checkpoint_state`, `save_last`, `gpu_gate`, `_loader`, `author_parameter_name`, `_optimizer`, `_cbm`, `_retrieval_validation`, `transactional_validation`, `_verification_validation`, `train_phase` | 원본 동일 / unchanged |
| **[src/run13.py](../src/run13.py)** | `main` | 원본 동일 / unchanged |
| **[src/tests/__init__.py](../src/tests/__init__.py)** | UI, adapter, tests or licensed font asset | 원본 동일 / unchanged |
| **[src/tests/test_calibration_resume.py](../src/tests/test_calibration_resume.py)** | `TestCalibrationResume` | 원본 동일 / unchanged |
| **[src/tests/test_dashboard_state.py](../src/tests/test_dashboard_state.py)** | `TestDashboardState` | 원본 동일 / unchanged |
| **[src/tests/test_evaluation_repairs.py](../src/tests/test_evaluation_repairs.py)** | `EvaluationRepairs`, `RetrievalRepairs` | 원본 동일 / unchanged |
| **[src/tests/test_preflight_repairs.py](../src/tests/test_preflight_repairs.py)** | `TestPreflightRepairs` | 원본 동일 / unchanged |
| **[src/tests/test_preparation_repairs.py](../src/tests/test_preparation_repairs.py)** | `TestPreparationRepairs` | 원본 동일 / unchanged |
| **[src/tests/test_suite.py](../src/tests/test_suite.py)** | `TestResearchCore` | 원본 동일 / unchanged |
| **[src/tests/test_training_repairs.py](../src/tests/test_training_repairs.py)** | `memory`, `binding`, `TrainingRepairTests` | 원본 동일 / unchanged |
