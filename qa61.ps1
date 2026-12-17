# SPDX-License-Identifier: Apache-2.0
# Test only. The installed Author and the normal editor executable remain unchanged.
param(
  [string]$Validator=(Join-Path $PSScriptRoot '../openstage-author/dist/installer-staging/payload/python/python.exe'),
  [switch]$Staged,
  [switch]$Candidate65,
  [switch]$Candidate66,
  [switch]$Candidate67,
  [switch]$Candidate68,
  [switch]$Candidate69,
  [switch]$Candidate70,
  [switch]$Candidate71,
  [switch]$CheckBrowsers
)
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$qa=Join-Path $root 'build/v61'
$run=Join-Path $qa ('check-'+[guid]::NewGuid().ToString('N').Substring(0,8))
$harness=Join-Path $qa 'harness'
$author=Join-Path $root 'build/v39/author'
if($Candidate69 -or $Candidate70 -or $Candidate71){$author=Join-Path $root 'build/v69/author'}
$python=Join-Path $root 'build/WindowsPreview/Runtime/Python/python.exe'
$node='node'
$player=Join-Path $author 'player'
if($Staged) {
  $stage=Join-Path $root 'build/v62/OpenStage Author'
  if($Candidate65){$stage=Join-Path $root 'build/v65/OpenStage Author'}
  if($Candidate66){$stage=Join-Path $root 'build/v66/OpenStage Author'}
  if($Candidate67){$stage=Join-Path $root 'build/v67/OpenStage Author'}
  if($Candidate68){$stage=Join-Path $root 'build/v68/OpenStage Author'}
  if($Candidate69){$stage=Join-Path $root 'build/v69/OpenStage Author'}
  if($Candidate70){$stage=Join-Path $root 'build/v70/OpenStage Author'}
  if($Candidate71){$stage=Join-Path $root 'build/v71/Inspected'}
  $python=Join-Path $stage 'Avatar/Runtime/Python/python.exe'
  $node=Join-Path $stage 'node/node.exe'
  $Validator=Join-Path $stage 'python/python.exe'
  $player=Join-Path $stage 'player'
}
$validatorPath=(Resolve-Path -LiteralPath $Validator).Path
New-Item -ItemType Directory -Force -Path $harness | Out-Null
New-Item -ItemType Directory -Path $run | Out-Null
Copy-Item -LiteralPath (Join-Path $root 'qa61_entry.py') -Destination (Join-Path $harness 'OpenStage_Avatar.pyw')
Write-Output $run
$settings=@{
  OSAVATAR_QA_ROOT=$root
  OSAVATAR_TEST_DIR=(Join-Path $run 'Lesson.osproj')
  OPENSTAGE_AVATAR_DEV=$harness
  OPENSTAGE_AVATAR_PYTHON=$python
  OPENSTAGE_PYTHON=$validatorPath
  OPENSTAGE_KOKORO_PYTHON=$null
}
if($Staged) {
  # A file is never a usable parent directory. The worker must ignore this foreign setting.
  $blocked=Join-Path $run 'foreign-cache'
  Set-Content -LiteralPath $blocked -Value 'unavailable' -NoNewline
  $settings['TORCHINDUCTOR_CACHE_DIR']=Join-Path $blocked 'inductor'
}
$settings['OSAVATAR_QA_PHASE']=if($Candidate69 -or $Candidate70 -or $Candidate71){'69'}else{'39'}
$before=@{}
Push-Location $root
try {
  foreach($name in $settings.Keys) {
    $before[$name]=[Environment]::GetEnvironmentVariable($name,'Process')
    [Environment]::SetEnvironmentVariable($name,$settings[$name],'Process')
  }
  Push-Location (Join-Path $author 'editor/src-tauri')
  try {
    cargo test --offline --lib avatar::tests::native_round_trip -- --ignored --exact --nocapture
    if($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath "$run/Lesson.json")){throw 'Native handoff failed'}
  } finally {Pop-Location}
  if($Staged -and !(Test-Path -LiteralPath "$run/Profile/Cache/SpeechRuntime/Inductor" -PathType Container)){
    throw 'The packaged voice worker did not use the private profile cache'
  }
  node --test "$author/editor/src/avatar.test.ts"
  if($LASTEXITCODE -ne 0){throw 'Editor tests failed'}
  node qa61_slide.mjs $run
  if($LASTEXITCODE -ne 0){throw 'Slide save or revision failed'}
  Push-Location $player
  try {
    & $node publish.ts "$run/Lesson.osproj" "$run/LocalCourse"
    if($LASTEXITCODE -ne 0){throw 'Local export failed'}
  } finally {Pop-Location}
  & $python -B qa61_media.py $run
  if($LASTEXITCODE -ne 0){throw 'Media check failed'}
  & $python -B qa61_ui.py $run
  if($LASTEXITCODE -ne 0){throw 'Linked window check failed'}
  if($CheckBrowsers) {
    node qa61_player.mjs $run
    if($LASTEXITCODE -ne 0){throw 'Browser check failed'}
  }
} finally {
  foreach($name in $before.Keys) {
    [Environment]::SetEnvironmentVariable($name,$before[$name],'Process')
  }
  Pop-Location
}
