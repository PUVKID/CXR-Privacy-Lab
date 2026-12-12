<!-- ky-reader:start -->
<p align="center"><a href="../README.md"><img src="../assets/ky/mark.svg" alt="Home" width="24"/></a> &nbsp; <a href="README.md">한국어</a> &nbsp; · &nbsp; <a href="../en/README.md">English overview</a> &nbsp; · &nbsp; <a href="https://puvkid.github.io/PUVKID/?lang=ko#project=CXR-Privacy-Lab&amp;view=doc&amp;file=1%EC%B0%A8%2FREADME.md"><strong>웹에서 보기 ↗</strong></a></p>
<p align="center"><a href="#reading-level-1"><img src="../assets/ky/l1.svg" alt="Level 1 · Beginner" width="16%"/></a> <a href="#reading-level-2"><img src="../assets/ky/l2.svg" alt="Level 2 · Explorer" width="16%"/></a> <a href="#reading-level-3"><img src="../assets/ky/l3.svg" alt="Level 3 · Practitioner" width="16%"/></a> <a href="#reading-level-4"><img src="../assets/ky/l4.svg" alt="Level 4 · Advanced" width="16%"/></a> <a href="#reading-level-5"><img src="../assets/ky/l5.svg" alt="Level 5 · Expert" width="16%"/></a></p>
<p align="center"><img src="../assets/ky/rule.svg" alt="" width="560"/></p>
<!-- ky-reader:end -->

# 1차 — 로컬 실험 제어와 화면

| 읽기 수준 | 설명의 출발점 |
| :--- | :--- |
| **[LEVEL 1 - Beginner](../docs/읽기안내/레벨1.md)** | 배경과 용어부터 |
| **[LEVEL 2 - Explorer](../docs/읽기안내/레벨2.md)** | 구성과 연결 원리 |
| **[LEVEL 3 - Practitioner](../docs/읽기안내/레벨3.md)** | 실제 실행과 결과 확인 |
| **[LEVEL 4 - Advanced](../docs/읽기안내/레벨4.md)** | 구현과 실패 처리 |
| **[LEVEL 5 - Expert](../docs/읽기안내/레벨5.md)** | 논문·코드·프로토콜 검토 |

<details open>
<summary><strong>LEVEL 1 · Beginner — 목적과 동작부터</strong></summary>

<a id="reading-level-1"></a>

<img src="../assets/ky/section.svg" width="46" height="5" alt=""/>

## LEVEL 1 - Beginner · 배경과 용어부터 읽기

[11/13시점 원격 설명(보존) · 같은 LEVEL 1](https://github.com/PUVKID/CXR-Privacy-Lab/blob/2434a1e29533a74b7acc60a6799c8da550c91ac7/1%EC%B0%A8/README.md#reading-level-1) — 당시 6차까지의 설명이며 현재 7·8차 관측과 구분합니다.

| 구분 | 이 차수에서 하는 일 | 처음 읽을 때 확인할 뜻 |
| :---: | :--- | :--- |
| **목적** | 이미 학습된 공개 CXR 최종 가중치로 평가하는 첫 구현입니다.<br>이 차수에서 새 CXR 모델을 학습했다는 뜻이 아닙니다. | 배우는 작업인지 평가인지 먼저 구분합니다. |
| **입력** | 로컬 평가 패키지, 준비된 NIH·COVID 영상, 공개 최종 가중치와 실행 설정을 입력합니다. | 사진·목록·모델·설정의 역할은 다릅니다. |
| **처리** | Python 관리자가 데이터 준비·평가 실행을 연결하고 Node 화면이 GPU·다운로드 크기·환경 및 실행 로그·CSV를 읽습니다. | 화면과 계산 프로그램을 혼동하지 않습니다. |
| **설정·조건** | 원본·블러·모자이크는 평가 단계입니다.<br>흰색·회청색, 나눔고딕 Bold700, 양쪽 테마와 입체 영상의 모션 제어를 제공합니다. | 설정 숫자는 성능 숫자가 아닙니다. |
| **출력** | 실제 결과 CSV, 상태·로그와 변환 예시를 보여 줍니다.<br>파일이 없는 결과는 미측정이며 미리보기 사진은 성능 수치가 아닙니다. | 파일이 있어야 측정값을 읽을 수 있습니다. |
| **과거·현재 관측** | 화면과 실행 관리 기능을 구성했으나, 이어진 2차 감사에서 공식 분할·검색 정규화·결과 덮어쓰기 등의 문제가 드러났습니다. | 이 차수에서 확인한 범위까지만 말합니다. |
| **한계** | 화면이 열리거나 추론이 성공한 것만으로 원 논문 성능을 재현했다고 할 수 없습니다.<br>공개 사본에는 의료 데이터·평가 엔진 전체·가중치가 없습니다. | 후속 차수의 해결을 과거에 소급하지 않습니다. |
| **실행·검사** | 로컬 START_DASHBOARD.cmd 또는 node server.mjs로 화면을 엽니다.<br>Node tests/server.test.mjs, Python tests/test _runner.py와 원본 엔진 검사를 구분합니다. | 공개 설명만으로 의료 실험을 실행할 수 있는지 확인합니다. |

**읽는 예:** 이미 환자를 구별하도록 배운 모델에 사진을 넣어 시험 점수를 계산합니다. “가중치”는 모델이 배워 저장한 숫자입니다. 모델을 받아 시험하는 것과 사진을 보며 새로 배우는 것은 다른 작업입니다. 이 차수의 시작 버튼은 전자의 실행을 관리합니다.

화면에서 영상이 천천히 기울어지는 것은 처리 흐름을 이해하기 위한 표현입니다. 모션 정지는 그 움직임만 멈춥니다. 데이터를 내려받는 중, 환경을 설치하는 중, 평가를 계산하는 중, CSV가 생긴 뒤를 각각 읽어야합니다.

결과 칸이 비어 있는 것은 0점이 아니라 아직 점수를 얻지 못했다는 뜻입니다.

**신뢰할 수 있는 범위:** localhost는 이 컴퓨터 안에서 화면을 여는 주소이고 GPU는 계산 장치입니다. Host·Origin 검사는 다른 주소에서 임의 실행 요청을 보내는 것을 제한합니다. 이 보안 기능이 평가 알고리즘의 정확성까지 증명하지는 않습니다. 뒤의 2차 감사가 바로 그 계산 조건을 따로 확인합니다.

**결과 보고:** 저장된 측정값과 논문 기준을 구분합니다. 손실은 시험 정확도가 아니며 PrivacyScore @1은 고정 공격의 1 순위 실패율입니다. 이 값만으로 익명성·임상 효용을 보장하지 않습니다. 의료 영상·개인별 목록·모델 가중치·운영 원문은 공개하지 않습니다.

[1수준 프로젝트 안내](../docs/읽기안내/레벨1.md) · 최초 차수 · 이전 비교 대상 없음 · [다음 차수](../2차/README.md#user-content-reading-level-1) · [전체 파일 비교](COMPARISON.md)

### LEVEL 1 · 이 차수의 용어 풀이

| 용어 | 쉬운 뜻 |
| :--- | :--- |
| **CXR·가중치** | CXR은 흉부 엑스레이이며 가중치는 모델이 이미 배운 숫자입니다.<br>공개 최종 가중치를 넣고 시험하는 것이 새 학습은 아닙니다. |
| **Node·Python 관리자** | Node는 화면 서버를, Python 관리자는 준비·평가 실행 순서를 담당합니다.<br>화면과 계산의 역할이 다릅니다. |
| **GPU·CSV·원값** | GPU는 계산 장치이고 CSV는 표 형태의 결과 파일입니다.<br>원값은 그 파일에 저장된 수치이며 예시 사진이나 목표 수치가 아닙니다. |


</details>

<details>
<summary><strong>LEVEL 2 · Explorer — 구성과 연결 원리</strong></summary>

<a id="reading-level-2"></a>

<img src="../assets/ky/section.svg" width="46" height="5" alt=""/>

## LEVEL 2 - Explorer · 구성과 조건의 관계

[11/13시점 원격 설명(보존) · 같은 LEVEL 2](https://github.com/PUVKID/CXR-Privacy-Lab/blob/2434a1e29533a74b7acc60a6799c8da550c91ac7/1%EC%B0%A8/README.md#reading-level-2) — 당시 6차까지의 설명이며 현재 7·8차 관측과 구분합니다.

| 구성 요소 | 연결되는 자료·조건 | 해석 경계 |
| :---: | :--- | :--- |
| **목적** | 이미 학습된 공개 CXR 최종 가중치로 평가하는 첫 구현입니다.<br>이 차수에서 새 CXR 모델을 학습했다는 뜻이 아닙니다. | 경로의 목적을 정하는 계약입니다. |
| **입력** | 로컬 평가 패키지, 준비된 NIH·COVID 영상, 공개 최종 가중치와 실행 설정을 입력합니다. | 입력 출처가 바뀌면 결과 해석도 바뀝니다. |
| **처리** | Python 관리자가 데이터 준비·평가 실행을 연결하고 Node 화면이 GPU·다운로드 크기·환경 및 실행 로그·CSV를 읽습니다. | 앞 단계 통과가 뒤 단계의 전제입니다. |
| **설정·조건** | 원본·블러·모자이크는 평가 단계입니다.<br>흰색·회청색, 나눔고딕 Bold700, 양쪽 테마와 입체 영상의 모션 제어를 제공합니다. | 분모·모델·표시 조건을 분리합니다. |
| **출력** | 실제 결과 CSV, 상태·로그와 변환 예시를 보여 줍니다.<br>파일이 없는 결과는 미측정이며 미리보기 사진은 성능 수치가 아닙니다. | 상태·미리보기·지표는 다른 출력입니다. |
| **과거·현재 관측** | 화면과 실행 관리 기능을 구성했으나, 이어진 2차 감사에서 공식 분할·검색 정규화·결과 덮어쓰기 등의 문제가 드러났습니다. | 관측과 기능 구현은 다른 증거입니다. |
| **한계** | 화면이 열리거나 추론이 성공한 것만으로 원 논문 성능을 재현했다고 할 수 없습니다.<br>공개 사본에는 의료 데이터·평가 엔진 전체·가중치가 없습니다. | 같지 않은 조건은 비교에 명시합니다. |
| **실행·검사** | 로컬 START_DASHBOARD.cmd 또는 node server.mjs로 화면을 엽니다.<br>Node tests/server.test.mjs, Python tests/test _runner.py와 원본 엔진 검사를 구분합니다. | 검사 도구의 역할을 구분합니다. |

이 차수의 연결은 **화면→관리자→평가 패키지→CSV→화면**입니다.

Node 서버가 연구 결과를 계산하는 것이 아니라 평가 프로그램이 저장한 값을 읽습니다.

Python 관리자에 데이터 준비가 있어도 그 다음이 반드시 새 학습이라는 규칙은 없습니다. 1차는 제공된 최종 모델로 평가합니다.

설치 로그와 평가 로그를 분리해 원인을 좁히고, 로컬 요청 검사와 실행 중복 차단은 제어 경계를 지킵니다. 2차 감사의 계산 결함은 이 제어 경계가 정상이어도 별도로 남을 수 있습니다.

**결과 보고:** 저장된 측정값과 논문 기준을 구분합니다. 손실은 시험 정확도가 아니며 PrivacyScore @1은 고정 공격의 1 순위 실패율입니다. 이 값만으로 익명성·임상 효용을 보장하지 않습니다. 의료 영상·개인별 목록·모델 가중치·운영 원문은 공개하지 않습니다.

[2수준 프로젝트 안내](../docs/읽기안내/레벨2.md) · 최초 차수 · 이전 비교 대상 없음 · [다음 차수](../2차/README.md#user-content-reading-level-2) · [전체 파일 비교](COMPARISON.md)


</details>

<details>
<summary><strong>LEVEL 3 · Practitioner — 준비·실행·결과 확인</strong></summary>

<a id="reading-level-3"></a>

<img src="../assets/ky/section.svg" width="46" height="5" alt=""/>

## LEVEL 3 - Practitioner · 실행·점검 절차

[11/13시점 원격 설명(보존) · 같은 LEVEL 3](https://github.com/PUVKID/CXR-Privacy-Lab/blob/2434a1e29533a74b7acc60a6799c8da550c91ac7/1%EC%B0%A8/README.md#reading-level-3) — 당시 6차까지의 설명이며 현재 7·8차 관측과 구분합니다.

| 점검 영역 | 해당 차수의 실제 절차·기록 | 진행·보고 조건 |
| :---: | :--- | :--- |
| **목적** | 이미 학습된 공개 CXR 최종 가중치로 평가하는 첫 구현입니다.<br>이 차수에서 새 CXR 모델을 학습했다는 뜻이 아닙니다. | 현재 차수에 맞는 진입점을 고릅니다. |
| **입력** | 로컬 평가 패키지, 준비된 NIH·COVID 영상, 공개 최종 가중치와 실행 설정을 입력합니다. | 누락·다른 모델·다른 목록을 대신 넣지 않습니다. |
| **처리** | Python 관리자가 데이터 준비·평가 실행을 연결하고 Node 화면이 GPU·다운로드 크기·환경 및 실행 로그·CSV를 읽습니다. | 실패한 앞 단계를 건너뛰지 않습니다. |
| **설정·조건** | 원본·블러·모자이크는 평가 단계입니다.<br>흰색·회청색, 나눔고딕 Bold700, 양쪽 테마와 입체 영상의 모션 제어를 제공합니다. | 원 설정과 실제 실행 인자를 대조합니다. |
| **출력** | 실제 결과 CSV, 상태·로그와 변환 예시를 보여 줍니다.<br>파일이 없는 결과는 미측정이며 미리보기 사진은 성능 수치가 아닙니다. | 동일 실행의 출처·원값을 확인합니다. |
| **과거·현재 관측** | 화면과 실행 관리 기능을 구성했으나, 이어진 2차 감사에서 공식 분할·검색 정규화·결과 덮어쓰기 등의 문제가 드러났습니다. | 과거 실패와 미측정을 보고서에 남깁니다. |
| **한계** | 화면이 열리거나 추론이 성공한 것만으로 원 논문 성능을 재현했다고 할 수 없습니다.<br>공개 사본에는 의료 데이터·평가 엔진 전체·가중치가 없습니다. | 불명확한 항목을 성공으로 보고하지 않습니다. |
| **실행·검사** | 로컬 START_DASHBOARD.cmd 또는 node server.mjs로 화면을 엽니다.<br>Node tests/server.test.mjs, Python tests/test _runner.py와 원본 엔진 검사를 구분합니다. | 실행 전 준비와 실행 후 검증을 나눕니다. |

**사용 순서:**공개 화면 소스와 별도로 로컬 평가 패키지·데이터·모델·Python 환경을 준비했는지 확인합니다.

START_DASHBOARD.cmd 또는 Node 서버를 열고 GPU 정보·다운로드 크기·환경 로그를 봅니다.

평가 시작은 관리자에 맡기고 결과가 저장된 뒤 CSV 원값을 확인합니다.

새 학습 버튼이나 에폭 완료를 이 차수의 필수 절차로 추가하지 않습니다.

서버 검사 통과와 실제 평가 패키지 검사를 따로 기록하고,2차 감사에서 지적한 조건이 그대로면 이 실행을 신뢰할 수 있는 논문 재현으로 보고하지 않습니다.

**결과 보고:** 저장된 측정값과 논문 기준을 구분합니다. 손실은 시험 정확도가 아니며 PrivacyScore @1은 고정 공격의 1 순위 실패율입니다. 이 값만으로 익명성·임상 효용을 보장하지 않습니다. 의료 영상·개인별 목록·모델 가중치·운영 원문은 공개하지 않습니다.

[3수준 프로젝트 안내](../docs/읽기안내/레벨3.md) · 최초 차수 · 이전 비교 대상 없음 · [다음 차수](../2차/README.md#user-content-reading-level-3) · [전체 파일 비교](COMPARISON.md)


</details>

<details>
<summary><strong>LEVEL 4 · Advanced — 구현·설계·실패 처리</strong></summary>

<a id="reading-level-4"></a>

<img src="../assets/ky/section.svg" width="46" height="5" alt=""/>

## LEVEL 4 - Advanced · 설계 경계와 변경 영향

[11/13시점 원격 설명(보존) · 같은 LEVEL 4](https://github.com/PUVKID/CXR-Privacy-Lab/blob/2434a1e29533a74b7acc60a6799c8da550c91ac7/1%EC%B0%A8/README.md#reading-level-4) — 당시 6차까지의 설명이며 현재 7·8차 관측과 구분합니다.

| 구현 경계 | 보존하는 계약과 사실 | 변경 영향 |
| :---: | :--- | :--- |
| **목적** | 이미 학습된 공개 CXR 최종 가중치로 평가하는 첫 구현입니다.<br>이 차수에서 새 CXR 모델을 학습했다는 뜻이 아닙니다. | 상태·제어·수치 계산의 책임을 분리합니다. |
| **입력** | 로컬 평가 패키지, 준비된 NIH·COVID 영상, 공개 최종 가중치와 실행 설정을 입력합니다. | 출처 결합과 입력 검증의 경계입니다. |
| **처리** | Python 관리자가 데이터 준비·평가 실행을 연결하고 Node 화면이 GPU·다운로드 크기·환경 및 실행 로그·CSV를 읽습니다. | 실패 전파와 결과 격리를 검토합니다. |
| **설정·조건** | 원본·블러·모자이크는 평가 단계입니다.<br>흰색·회청색, 나눔고딕 Bold700, 양쪽 테마와 입체 영상의 모션 제어를 제공합니다. | 재현 조건·설계 차이의 일부입니다. |
| **출력** | 실제 결과 CSV, 상태·로그와 변환 예시를 보여 줍니다.<br>파일이 없는 결과는 미측정이며 미리보기 사진은 성능 수치가 아닙니다. | 출력 계약을 바꾸면 소비자 검사도 필요합니다. |
| **과거·현재 관측** | 화면과 실행 관리 기능을 구성했으나, 이어진 2차 감사에서 공식 분할·검색 정규화·결과 덮어쓰기 등의 문제가 드러났습니다. | 증거의 범위를 유지합니다. |
| **한계** | 화면이 열리거나 추론이 성공한 것만으로 원 논문 성능을 재현했다고 할 수 없습니다.<br>공개 사본에는 의료 데이터·평가 엔진 전체·가중치가 없습니다. | 남은 위험과 의도된 변경을 구별합니다. |
| **실행·검사** | 로컬 START_DASHBOARD.cmd 또는 node server.mjs로 화면을 엽니다.<br>Node tests/server.test.mjs, Python tests/test _runner.py와 원본 엔진 검사를 구분합니다. | 구조·실제 동작·모델 성능 검증을 구별합니다. |

**구현 경계:**server.mjs의 HTTP 제어와 Python 관리자의 평가 실행을 분리합니다.

루프백 바인 딩·Host/Origin·고정 경로·동시 실행 방어를 검사하되 그 통과를 엔진의 수치적 정확성으로 확대하지 않습니다.

CSV·상태·부분 다운로드 크기는 관측 입력이며 대표 미리 보기는 UI 자료입니다.

원본 엔진이 별도 비공개인 공개 사본에서는 서버 fixture와 관리자 제어 검증만으로 전체 추론·분할·논문 성능을 검증할 수 없습니다.

후속 2차의 결함 목록을 1차 구현에 소급해 해결됐다고 쓰지 않습니다.

**결과 보고:** 저장된 측정값과 논문 기준을 구분합니다. 손실은 시험 정확도가 아니며 PrivacyScore @1은 고정 공격의 1 순위 실패율입니다. 이 값만으로 익명성·임상 효용을 보장하지 않습니다. 의료 영상·개인별 목록·모델 가중치·운영 원문은 공개하지 않습니다.

[4수준 프로젝트 안내](../docs/읽기안내/레벨4.md) · 최초 차수 · 이전 비교 대상 없음 · [다음 차수](../2차/README.md#user-content-reading-level-4) · [전체 파일 비교](COMPARISON.md)


</details>

<details>
<summary><strong>LEVEL 5 · Expert — 근거·프로토콜·한계 검토</strong></summary>

<a id="reading-level-5"></a>

<img src="../assets/ky/section.svg" width="46" height="5" alt=""/>

## LEVEL 5 - Expert · 전체 상세와 근거

[11/13시점 원격 설명(보존) · 같은 LEVEL 5](https://github.com/PUVKID/CXR-Privacy-Lab/blob/2434a1e29533a74b7acc60a6799c8da550c91ac7/1%EC%B0%A8/README.md#reading-level-5) — 당시 6차까지의 설명이며 현재 7·8차 관측과 구분합니다.

<a id="-1차--로컬-실험-제어와-대시보드"></a>

<img src="../assets/ky/section.svg" width="46" height="5" alt=""/>

## 1차 — 로컬 실험 제어와 대시보드

첫 구현 차수입니다.

앞선 차수나 최종본은 없습니다. 원본·블러·모자이크는 실험의 세 단계이며 파일 저장 차수와 다릅니다.

<img src="../assets/ky/section.svg" width="46" height="5" alt=""/>

## 화면과 동작

- 흰색·저채도 회청색, 나눔고딕 Bold 700, 좌측 탐색과 넓은 현재 작업 영역을 사용합니다.
- 실제 영상의 원본·블러·모자이크 변환을 입체 패널로 보여 줍니다. 로컬 미리보기는 평가 결과와 구분합니다. 모션을 멈춰도 실험은 계속됩니다.
- 다크·라이트 전환은 표·로그·입체 재질까지 함께 바꿉니다.
- GPU 정보와 데이터 다운로드 파일 크기, 환경 설치·실험 로그, 실제 CSV 결과를 표시합니다.
- 결과가 없으면 빈 상태를 표시합니다. 표시된 데이터셋 수량은 목표와 관측값을 구분합니다.
- 서버는 로컬 주소에만 바인딩하고 Host·Origin을 검사합니다. 경로 탐색과 임의 명령 입력을 허용하지 않습니다.

<img src="../assets/ky/section.svg" width="46" height="5" alt=""/>

## 실행과 검증

`START_DASHBOARD.cmd` 또는 `node server.mjs`로 화면 서버를 실행합니다.

실험 시작은 `run_experiment.py`를 사용합니다.

원본 평가 코드는 로컬 `experiment/`, Python은 상위 `runtime/`, 데이터와 결과는 상위 `research/`에 필요합니다. [전체 안내](../README.md)를 확인하세요.

검사는 `node --test tests/server.test.mjs`, `python tests/test_runner.py -v`와 원본 엔진의 unittest를 사용합니다. 현재 공개 소스는 대시보드와 관리자에 한하며, 원본 패키지·실 데이터는 별도입니다.

[직전 비교와 전체 변경 범위](COMPARISON.md) · [차수 목차](../docs/REVISION_INDEX.md)

[5수준 프로젝트 안내](../docs/읽기안내/레벨5.md) · 최초 차수 · 이전 비교 대상 없음 · [다음 차수](../2차/README.md#user-content-reading-level-5)

</details>

