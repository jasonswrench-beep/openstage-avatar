# SPDX-License-Identifier: Apache-2.0
# Reproduce the review in a fresh build directory. Leaves prior builds in place.
$ErrorActionPreference = 'Stop'
$build = Join-Path (Split-Path -Parent $PSScriptRoot) 'build'
$target = Join-Path $build ('redistribution76-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $target | Out-Null
Write-Output "Trial directory $target"
foreach ($file in 'stage.py','prepare.py','verify.py','evidence.py','export_test.py','voices_test.py','owner-inputs.json') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $file) -Destination $target
}
function Invoke-AvatarTrialCheck {
    param([string]$Log, [string]$PythonPath, [string[]]$Options)
    Write-Output "Running $Log"
    & $PythonPath @Options *> $Log
    if ($LASTEXITCODE -ne 0) { throw "Trial check failed. See $target\$Log" }
    Get-Content -LiteralPath $Log -Tail 5
}
Push-Location -LiteralPath $target
try {
    foreach ($step in 'stage','prepare','verify','evidence') {
        Invoke-AvatarTrialCheck "$step.log" 'python' @('-B','-u',"$step.py")
    }
    $reference = Join-Path $build 'v71\LocalInstaller\Inspected\Avatar\Runtime\Speech\python.exe'
    Invoke-AvatarTrialCheck 'baseline-recheck.log' $reference @('-I','-B','-u','voices_test.py','--baseline')
    Invoke-AvatarTrialCheck 'trial-voices.log' '.\Trial\Avatar\Runtime\Speech\python.exe' @('-I','-B','-u','voices_test.py')
    Invoke-AvatarTrialCheck 'export.log' '.\Trial\Avatar\Runtime\Python\python.exe' @('-I','-B','-u','export_test.py')
    Invoke-AvatarTrialCheck 'post-test.log' 'python' @('-B','-u','verify.py')
} finally {
    Pop-Location
}
