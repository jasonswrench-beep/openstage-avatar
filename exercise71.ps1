# Local Windows test against the extracted companion and player. No installation or signing.
$ErrorActionPreference='Stop'
$qa=Join-Path $PSScriptRoot 'build/v71'
$bundle=Join-Path $qa 'Inspected'
$proof=Join-Path $qa 'native-passed.json'
if(!(Test-Path -LiteralPath $proof)){throw 'Complete msi71.py inspect native first'}
$before=@{}
$settings=@{
    TEMP=$qa
    TMP=$qa
    CARGO_BUILD_JOBS='2'
    PYTHONDONTWRITEBYTECODE='1'
    PYTHONPYCACHEPREFIX=(Join-Path $qa 'pycache')
}
Push-Location $PSScriptRoot
try{
    foreach($name in $settings.Keys){
        $before[$name]=[Environment]::GetEnvironmentVariable($name,'Process')
        [Environment]::SetEnvironmentVariable($name,$settings[$name],'Process')
    }
    $log=Join-Path $qa 'roundtrip.log'
    & .\qa61.ps1 -Candidate71 -Staged *> $log
    $lines=Get-Content -LiteralPath $log
    if(@($lines | Select-String 'No editable source\.').Count -ne 5){throw 'Five learner exports expected'}
    $work=$lines[0].Trim()
    if((Split-Path $work) -ne (Join-Path $PSScriptRoot 'build\v61')){throw 'Unexpected test location'}
    Write-Output "PASS packaged companion and player at $work"
    if($env:PLAYWRIGHT_DIR){
        node qa72_scorm.mjs $work *> "$qa/scorm.log"
        if($LASTEXITCODE){throw 'Check scorm.log'}
        Get-Content -LiteralPath "$qa/scorm.log"|Select-String '^PASS'|ForEach-Object {$_.Line}
        node qa61_player.mjs $work chrome *> "$qa/chrome.log"
        if($LASTEXITCODE){throw 'Check chrome.log'}
        Get-Content -LiteralPath "$qa/chrome.log"|Select-String '^PASS'|ForEach-Object {$_.Line}
    }
    & "$qa/Verify-Avatar71.ps1" -ApplicationFolder $bundle -Installer "$qa/OpenStage-Author-Avatar-71-UNSIGNED-REVIEW.msi"
}finally{
    foreach($name in $before.Keys){[Environment]::SetEnvironmentVariable($name,$before[$name],'Process')}
    Pop-Location
}
