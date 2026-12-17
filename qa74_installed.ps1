# SPDX-License-Identifier: Apache-2.0
# Exercise the installed Review 71 with disposable profiles. Never run an installer.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$qa = Join-Path $PSScriptRoot 'build\v74'
$python = Join-Path $env:ProgramFiles 'OpenStage Avatar Review 71\Avatar\Runtime\Python\python.exe'
$verify = Join-Path $PSScriptRoot 'build\v71\LocalInstaller\Verify-Avatar71.ps1'
$msi = Join-Path $PSScriptRoot 'Installer\OpenStage-Author-Avatar-71-UNSIGNED-REVIEW.msi'
$settings = @{ OMP_NUM_THREADS='2'; MKL_NUM_THREADS='2'; OPENBLAS_NUM_THREADS='1' }
$old = @{}
try {
    foreach ($name in $settings.Keys) {
        $old[$name] = [Environment]::GetEnvironmentVariable($name,'Process')
        [Environment]::SetEnvironmentVariable($name,$settings[$name],'Process')
    }
    & $verify -Installer $msi | Tee-Object -FilePath (Join-Path $qa 'installed.log')
    foreach ($test in 'qa67_codec','qa65_media') {
        $log = Join-Path $qa "$test.log"
        & $python -I -B -u (Join-Path $PSScriptRoot "$test.py") --installed71 *> $log
        if ($LASTEXITCODE) { throw "See $log" }
        Get-Content -LiteralPath $log | Select-String '^PASS' | ForEach-Object { $_.Line }
    }
    & $verify -Installer $msi | Tee-Object -FilePath (Join-Path $qa 'post-render.log')
} finally {
    foreach ($name in $old.Keys) {
        [Environment]::SetEnvironmentVariable($name,$old[$name],'Process')
    }
}
