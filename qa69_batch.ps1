# Keep the batch test separate from the single-slide harness.
$ErrorActionPreference='Stop'
$base=Join-Path $PSScriptRoot 'build/v69'
$stage=Join-Path $base 'OpenStage Author'
$run=Join-Path $PSScriptRoot ('build/v61/check-'+[guid]::NewGuid().ToString('N').Substring(0,8))
$harness=Join-Path $base 'batch-harness'
New-Item -ItemType Directory -Force -Path $harness | Out-Null
New-Item -ItemType Directory -Path $run | Out-Null
Copy-Item -LiteralPath (Join-Path $stage 'Avatar/scripts48.py') -Destination (Join-Path $harness 'scripts48.py')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'qa69_batch.py') -Destination (Join-Path $harness 'OpenStage_Avatar.pyw')
Write-Output $run
$settings=@{
    OPENSTAGE_AVATAR_DEV=$harness
    OPENSTAGE_AVATAR_PYTHON=(Join-Path $stage 'Avatar/Runtime/Python/python.exe')
    OSAVATAR_TEST_DIR=(Join-Path $run 'Batch.osproj')
    OPENSTAGE_PYTHON=(Join-Path $stage 'python/python.exe')
    OSAVATAR_QA_ROOT=$PSScriptRoot
    CARGO_BUILD_JOBS='2'
    PYTHONDONTWRITEBYTECODE='1'
}
$old=@{}
Push-Location (Join-Path $base 'author/editor/src-tauri')
try {
    foreach($name in $settings.Keys){
        $old[$name]=[Environment]::GetEnvironmentVariable($name,'Process')
        [Environment]::SetEnvironmentVariable($name,$settings[$name],'Process')
    }
    cargo test --offline --locked --lib avatar::tests::native_revisions -- --ignored --exact --nocapture
    if($LASTEXITCODE -ne 0){throw 'Batch test failed'}
    $reply=Get-Content -LiteralPath "$run/Batch.revised.json" -Raw | ConvertFrom-Json
    if(($reply.changed -join ',') -ne '0,2' -or ($reply.updates.transcript -join '|') -ne 'Meet on Friday.|Meet on Saturday.'){
        throw 'Wrong revision targets or transcripts'
    }
    Write-Output 'Confirmed only requested videos changed, with separate transcripts.'
} finally {
    Pop-Location
    foreach($name in $old.Keys){[Environment]::SetEnvironmentVariable($name,$old[$name],'Process')}
}
