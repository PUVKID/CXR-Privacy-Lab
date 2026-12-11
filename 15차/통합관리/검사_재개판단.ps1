$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '실험_통합관리.ps1') -LibraryOnly
$cases=@(
 @('running','running',$true,$false,$false,'running'),
 @('failed','running',$false,$false,$false,'resume'),
 @('stopped','running',$false,$false,$false,'resume'),
 @('failed','paused',$true,$false,$false,'held'),
 @('failed','stopped',$false,$false,$false,'held'),
 @('running','running',$false,$true,$false,'held'),
 @('running','paused',$true,$false,$true,'unpause'),
 @('stopped','stopped',$false,$true,$true,'resume'),
 @('completed','running',$false,$false,$true,'complete'),
 @('awaiting_baseline_review','running',$false,$false,$true,'complete')
)
foreach($c in $cases){
 $actual=Get-RecoveryDecision -Status $c[0] -Intent $c[1] -HasLive $c[2] -HasStop $c[3] -Explicit $c[4]
 if($actual -ne $c[5]){throw "재개 판단 실패: $($c -join ',') 실제=$actual"}
}
'재개 판단 10개 검사 통과. 학습·대시보드 시작 없음.'
