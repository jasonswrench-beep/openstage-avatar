# SPDX-License-Identifier: Apache-2.0
# Read-only verification of the unsigned review build. No install, sign, repair or network access.
[CmdletBinding()]
param(
    [string]$ApplicationFolder = (Join-Path $env:ProgramFiles 'OpenStage Avatar Review 68'),
    [string]$Manifest = (Join-Path $PSScriptRoot 'MSI-content.json'),
    [string]$Installer
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$approvedIndex = 'B2A368ACC3F7CC7B5ADAEAE0A1481C14E7E8A9DB9806493A93ED6FCC96187252'
$approvedSetup = '446BAF4F62CF4C70D9019FB52226DE08BAA764C58F33BD79ACFA65BF5EF4C469'
if ($Installer) {
    if ((Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash -ne $approvedSetup) {
        throw 'The installer does not match the private review copy.'
    }
    Write-Output 'PASS private review MSI hash'
}
$sha = [System.Security.Cryptography.SHA256]::Create()
try {
    $bytes = [IO.File]::ReadAllBytes((Resolve-Path -LiteralPath $Manifest).ProviderPath)
    $digest = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','')
    if ($digest -ne $approvedIndex) { throw 'Unexpected MSI manifest. Check the review version.' }
    $index = [Text.Encoding]::UTF8.GetString($bytes) | ConvertFrom-Json
    $entries = @{}
    foreach ($item in $index.PSObject.Properties) {
        $entries.Add($item.Name,$item.Value)
    }
    if ($entries.Count -ne 29075) { throw 'Incomplete MSI manifest.' }
    $root = [IO.DirectoryInfo]::new((Resolve-Path -LiteralPath $ApplicationFolder).ProviderPath)
    if (-not $root.Exists) { throw 'Review application folder missing.' }
    $folders = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    $folders.Push($root)
    $verified = 0
    $unexpected = 0
    $changed = 0
    while ($folders.Count -gt 0) {
        $dir = $folders.Pop()
        if ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked folder refused.' }
        foreach ($item in $dir.EnumerateFileSystemInfos()) {
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked entry refused.' }
            if ($item -is [IO.DirectoryInfo]) { $folders.Push($item); continue }
            $key = $item.FullName.Substring($root.FullName.TrimEnd('\').Length + 1).Replace('\','/')
            if (-not $entries.ContainsKey($key)) { $unexpected++; continue }
            $expected = $entries[$key]
            $entries.Remove($key)
            $stream = $item.OpenRead()
            try {
                $actual = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','')
                if ($actual -ne $expected.sha256 -or $stream.Length -ne $expected.bytes) {
                    $changed++
                    if ($changed -le 5) { Write-Warning "Changed package file $key" }
                } else { $verified++ }
            } finally { $stream.Dispose() }
        }
    }
    if ($entries.Count -or $unexpected -or $changed) {
        throw "Verification failed. Missing $($entries.Count), unexpected $unexpected, changed $changed."
    }
    Write-Output "PASS all $verified application files match the Phase 68 MSI manifest."
} finally { $sha.Dispose() }
