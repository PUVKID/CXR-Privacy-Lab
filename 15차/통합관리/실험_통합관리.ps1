param([switch]$LibraryOnly,[switch]$NoAutoResume,[switch]$ValidateUi)
$ErrorActionPreference='Stop'

function Get-RecoveryDecision {
 param([string]$Status,[string]$Intent,[bool]$HasLive,[bool]$HasStop,[bool]$Explicit)
 if($Status -in @('completed','awaiting_baseline_review')){return 'complete'}
 if(-not $Explicit -and ($Intent -in @('paused','stopped') -or $HasStop)){return 'held'}
 if($HasLive){if($Intent -eq 'paused' -and $Explicit){return 'unpause'};return 'running'}
 return 'resume'
}
if($LibraryOnly){return}

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
$utilityMutex=$null
if(-not $ValidateUi){
 $created=$false
 $utilityMutex=New-Object System.Threading.Mutex($true,'Local\CXR15_IntegratedManager',[ref]$created)
 if(-not $created){$utilityMutex.Dispose();[void][System.Windows.Forms.MessageBox]::Show('통합 관리창이 이미 열려 있습니다. 기존 창을 사용하세요.','흉부 실험');return}
}
$base=Split-Path $PSScriptRoot -Parent
if(-not (Test-Path -LiteralPath (Join-Path $base '15차'))){$base=Join-Path ([Environment]::GetFolderPath('Desktop')) '흉부 엑스레이 환자 재식별 실험'}
$root=Join-Path $base '15차'
$python=Join-Path $base '실행 환경\Scripts\python.exe'
$desktop=[Environment]::GetFolderPath('Desktop')
$url='http://127.0.0.1:8790/#overview'
$logs=Join-Path $PSScriptRoot '실행기록'
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$script:busy=$false

function Read-JsonFile([string]$path){if(Test-Path -LiteralPath $path){return Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json};return $null}
function Say([string]$message){$box.AppendText(('['+(Get-Date -Format 'HH:mm:ss')+'] '+$message+"`r`n"));$box.SelectionStart=$box.TextLength;$box.ScrollToCaret();[System.Windows.Forms.Application]::DoEvents()}
function Get-LiveManager {
 return @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object {
  $_.CommandLine -and ($_.CommandLine.Contains((Join-Path $root '실행_안정화_재개.py')) -or $_.CommandLine.Contains((Join-Path $root 'src\run15.py')))
 })
}
function Ensure-Dashboard {
 try{
  $health=Invoke-RestMethod 'http://127.0.0.1:8790/api/health' -TimeoutSec 3
  if($health.service -ne 'CXR15-dashboard'){throw '8790은 이 실험의 대시보드가 아닙니다.'}
  Say '대시보드가 실행 중입니다.';return
 }catch{
  $occupied=Get-NetTCPConnection -LocalPort 8790 -State Listen -ErrorAction SilentlyContinue
  if($occupied){throw '8790 포트에 응답하지 않는 서비스가 있습니다. 다른 프로세스를 종료하지 않았습니다.'}
 }
 $node='C:\Program Files\nodejs\node.exe'
 if(-not (Test-Path -LiteralPath $node)){$node=(Get-Command node.exe -ErrorAction Stop).Source}
 $stamp=Get-Date -Format 'yyyyMMdd_HHmmss_fff'
 $env:CXR_DASHBOARD_PYTHON=$python
 Start-Process -FilePath $node -ArgumentList @(('"'+(Join-Path $root 'server.mjs')+'"'),'--port','8790') -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs ($stamp+'_대시보드.log')) -RedirectStandardError (Join-Path $logs ($stamp+'_대시보드_오류.log')) | Out-Null
 for($i=0;$i -lt 15;$i++){
  Start-Sleep -Milliseconds 500;[System.Windows.Forms.Application]::DoEvents()
  try{$h=Invoke-RestMethod 'http://127.0.0.1:8790/api/health' -TimeoutSec 2;if($h.service -eq 'CXR15-dashboard'){Say '대시보드를 시작했습니다.';return}}catch{}
 }
 throw '대시보드 시작을 확인하지 못했습니다. 통합관리/실행기록을 확인하세요.'
}
function Open-Dashboard {Ensure-Dashboard;Start-Process $url | Out-Null;Say '기본 브라우저에 대시보드를 열었습니다.'}

function Invoke-Recovery([bool]$Explicit=$false) {
 if(-not (Test-Path -LiteralPath $python)){throw '고정 학습 Python이 없습니다. 실행 환경을 먼저 복구해야 합니다.'}
 $q=Read-JsonFile (Join-Path $root 'work\queue\state.json')
 if(-not $q){throw '실험 상태 기록이 없어 새 학습을 시작하지 않습니다.'}
 $controlPath=Join-Path $root 'work\dashboard-control.json'
 $control=Read-JsonFile $controlPath
 $intent='running';if($control -and $control.intent){$intent=$control.intent}
 $live=@(Get-LiveManager)
 if($live.Count -gt 1){throw '실험 관리자 2개 이상이 보입니다. 중복 실행을 추가하지 않습니다.'}
 $stopPath=Join-Path $root 'work\STOP_REQUESTED'
 $decision=Get-RecoveryDecision $q.status $intent ($live.Count -gt 0) (Test-Path -LiteralPath $stopPath) $Explicit
 switch($decision){
  'complete' {Say ('현재 상태: '+$q.status+' · 완료한 실험을 다시 시작하거나 원본 결과 검토를 우회하지 않습니다.');return}
  'held' {Say '사용자 일시정지·중지 상태를 유지합니다. 원하면 [학습 이어서 / 복구]를 누르세요.';return}
  'running' {Say ('학습 관리자 실행 중 · PID '+$live[0].ProcessId+' · 재시작하지 않습니다.');return}
  'unpause' {
   $raw=& $python -B -X utf8 (Join-Path $root 'control_bridge.py') status
   if($LASTEXITCODE -ne 0){throw '일시정지 상태 조회 실패'}
   $status=$raw | ConvertFrom-Json
   if(-not $status.owner){throw '정지했던 실행이 바뀌었습니다. 상태를 다시 확인하세요.'}
   $result=& $python -B -X utf8 (Join-Path $root 'control_bridge.py') resume $status.owner.run_id
   if($LASTEXITCODE -ne 0){throw ($result | Out-String)}
   Say '사용자가 일시정지한 동일 실행의 메모리 상태를 재개했습니다.';return
  }
 }
 $migration=Read-JsonFile (Join-Path $base '이전_진행상태.json')
 if(-not $migration -or -not $migration.complete){throw 'C드라이브 데이터 복사 완료 기록이 없습니다. 자료 수집 후 확인해야 합니다.'}
 $lastLaunch=Read-JsonFile (Join-Path $root 'work\학습_시작_기록.json')
 if($lastLaunch -and $lastLaunch.stderr -and (Test-Path -LiteralPath $lastLaunch.stderr)){
  $tail=(Get-Content -LiteralPath $lastLaunch.stderr -Tail 35 -Encoding UTF8) -join "`n"
  if($tail -match 'SHA.?256.*불일치|fingerprint.*불일치|무결성 불일치|결합 불일치|Nonfinite|NaN/inf|Patient overlap'){
   throw '마지막 오류가 데이터 무결성·누수 또는 비유한 수치 검사에 해당합니다. 강제로 재개하지 않습니다. GPT 검토용 ZIP을 만들어 원인을 먼저 확인하세요.'
  }
 }
 # [학습 이어서]를 직접 누른 경우에만 사용자 중지 의사를 보존한 뒤 새 재개 요청으로 바꿉니다.
 if($Explicit -and ($intent -in @('paused','stopped') -or (Test-Path -LiteralPath $stopPath))){
  $preserve=Join-Path $root ('work\통합관리_중지의사_보존\'+(Get-Date -Format 'yyyyMMdd_HHmmss_fff'))
  New-Item -ItemType Directory -Path $preserve -Force | Out-Null
  foreach($p in @($controlPath,$stopPath)){if(Test-Path -LiteralPath $p){Move-Item -LiteralPath $p -Destination $preserve}}
  Say '이전 중지 의사 기록을 보존하고 이번 재개 요청을 적용합니다.'
 }
 $stamp=Get-Date -Format 'yyyyMMdd_HHmmss_fff'
 $launcher=Join-Path $base 'C드라이브_검증후_재개.ps1'
 $p=Start-Process powershell.exe -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"'+$launcher+'"')) -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs ($stamp+'_재개.log')) -RedirectStandardError (Join-Path $logs ($stamp+'_재개_오류.log')) -PassThru
 Say '체크포인트 재개를 1회 요청했습니다. 증명서가 만료됐으면 데이터 검사가 먼저 진행됩니다.'
 for($i=0;$i -lt 20;$i++){
  Start-Sleep -Milliseconds 500;[System.Windows.Forms.Application]::DoEvents()
  $now=@(Get-LiveManager)
  if($now.Count -eq 1){Say ('학습 관리자 시작 확인 · PID '+$now[0].ProcessId+' · 실제 학습 진행은 대시보드에서 확인하세요.');return}
  $p.Refresh();if($p.HasExited -and $p.ExitCode -ne 0){throw '재개 실행기가 오류로 종료됐습니다. 통합관리/실행기록을 확인하세요.'}
 }
 Say '10초 안에 관리자 시작을 확인하지 못했습니다. 반복 재시도하지 않습니다. 실행기록과 대시보드를 확인하세요.'
}

function Invoke-Collect([string]$Mode){
 $stamp=Get-Date -Format 'yyyyMMdd_HHmmss_fff'
 $out=Join-Path $logs ($stamp+'_자료수집.log');$err=Join-Path $logs ($stamp+'_자료수집_오류.log')
 $worker=Join-Path $PSScriptRoot '자료수집.py'
 $args=@('-B','-X','utf8','-u',('"'+$worker+'"'),'--mode',$Mode,'--output',('"'+$desktop+'"'))
 $p=Start-Process $python -ArgumentList $args -WorkingDirectory $base -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
 Say '바탕화면에 ZIP을 만듭니다. 학습을 중지하지 않습니다. 전체 백업은 오래 걸릴 수 있습니다.'
 $p.Refresh()
 while(-not $p.HasExited){
  Start-Sleep -Milliseconds 1000;[System.Windows.Forms.Application]::DoEvents();$p.Refresh()
  if(Test-Path -LiteralPath $out){$last=Get-Content -LiteralPath $out -Tail 1 -Encoding UTF8;if($last -and $last -ne $script:lastZipLine){Say $last;$script:lastZipLine=$last}}
 }
 if($p.ExitCode -ne 0){$detail=Get-Content -LiteralPath $err -Tail 8 -Encoding UTF8;throw ('자료 수집 실패: '+($detail -join ' '))}
 $record=Read-JsonFile (Join-Path $PSScriptRoot '최근_생성자료.json')
 if($record -and (Test-Path -LiteralPath $record.zip)){Say ('완료: '+$record.zip);Start-Process explorer.exe -ArgumentList ('/select,"'+$record.zip+'"') | Out-Null}
}

$form=New-Object System.Windows.Forms.Form
$form.Text='흉부 실험 15차 · 통합 관리'
$form.Size=New-Object System.Drawing.Size(840,580)
$form.MinimumSize=$form.Size;$form.StartPosition='CenterScreen';$form.BackColor=[Drawing.Color]::White
$form.Font=New-Object Drawing.Font('맑은 고딕',10)
$title=New-Object Windows.Forms.Label;$title.Text='학습 이어서 · 대시보드 · 자료 ZIP';$title.Location=New-Object Drawing.Point(20,16);$title.AutoSize=$true;$title.Font=New-Object Drawing.Font('맑은 고딕',15,[Drawing.FontStyle]::Bold);$form.Controls.Add($title)
$buttons=New-Object 'System.Collections.Generic.List[System.Windows.Forms.Button]'
$buttonNames=@('학습 이어서 / 복구','대시보드 열기','GPT 검토용 ZIP','전체 백업 ZIP')
for($i=0;$i -lt 4;$i++){
 $b=New-Object Windows.Forms.Button;$b.Text=$buttonNames[$i];$b.Location=New-Object Drawing.Point((20+$i*198),64);$b.Size=New-Object Drawing.Size(188,46);$b.BackColor=[Drawing.Color]::FromArgb(235,240,250);$b.FlatStyle='Flat';$form.Controls.Add($b);$buttons.Add($b)
}
$box=New-Object Windows.Forms.TextBox;$box.Multiline=$true;$box.ReadOnly=$true;$box.ScrollBars='Vertical';$box.Location=New-Object Drawing.Point(20,128);$box.Size=New-Object Drawing.Size(780,350);$box.Anchor='Top,Bottom,Left,Right';$box.BackColor=[Drawing.Color]::FromArgb(248,249,252);$form.Controls.Add($box)
$note=New-Object Windows.Forms.Label;$note.Text='완료·검토 대기·사용자 중지는 유지합니다. 예약·상시 자동 재시도는 만들지 않습니다.';$note.Location=New-Object Drawing.Point(20,492);$note.AutoSize=$true;$note.Anchor='Bottom,Left';$form.Controls.Add($note)
function Run-Action([scriptblock]$Action){
 if($script:busy){return};$script:busy=$true;foreach($b in $buttons){$b.Enabled=$false}
 try{& $Action}catch{Say ('확인 필요: '+$_.Exception.Message)}finally{$script:busy=$false;foreach($b in $buttons){$b.Enabled=$true}}
}
$buttons[0].Add_Click({Run-Action {Invoke-Recovery $true;Open-Dashboard}})
$buttons[1].Add_Click({Run-Action {Open-Dashboard}})
$buttons[2].Add_Click({Run-Action {Invoke-Collect 'review'}})
$buttons[3].Add_Click({Run-Action {Invoke-Collect 'full'}})
$form.Add_FormClosing({param($sender,$eventArgs) if($script:busy){$eventArgs.Cancel=$true;Say '현재 클릭한 작업을 처리 중입니다. 완료 후 이 창을 닫을 수 있습니다.'}})
$form.Add_Shown({Run-Action {Say '현재 실행을 확인합니다.';if(-not $NoAutoResume){Invoke-Recovery $false};Open-Dashboard}})
if($ValidateUi){'화면 생성 검사 통과: 버튼 '+$buttons.Count+'개. 학습·대시보드 시작 없음.';$form.Dispose();return}
try{[void]$form.ShowDialog()}finally{if($utilityMutex){$utilityMutex.ReleaseMutex();$utilityMutex.Dispose()}}
