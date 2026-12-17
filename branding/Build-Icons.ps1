param([string]$Cli = (Join-Path $PSScriptRoot '..\..\openstage-author\editor\node_modules\@tauri-apps\cli\tauri.js'))
$ErrorActionPreference='Stop'
$master=Join-Path $PSScriptRoot 'OpenStage_Avatar.svg'
$stage=Join-Path $PSScriptRoot '..\build\brand57\generated'
node $Cli icon $master -o $stage
if ($LASTEXITCODE -ne 0) {throw 'Could not compile application icons.'}
node $Cli icon $master -o $PSScriptRoot -p 16 -p 24 -p 32 -p 40 -p 48 -p 64 -p 128 -p 256 -p 512 -p 1024
if ($LASTEXITCODE -ne 0) {throw 'Could not compile PNGs.'}
Copy-Item -LiteralPath (Join-Path $stage 'icon.icns') -Destination (Join-Path $PSScriptRoot 'OpenStage_Avatar.icns')
# Fit tiny rasters to the grid with a simplified mouth and two separated waves.
$svg=Get-Content -LiteralPath $master -Raw
foreach ($size in 16,24,32,40,48,64) {
    $width=@{16=51;24=40;32=34;40=31;48=28;64=25}[$size]
    $optical=$svg.Replace('stroke-width="21"', "stroke-width=""$width""")
    if ($size -le 24) {
        $optical=$optical -replace '<path id="speech".*?/>','<path id="speech" d="M744 520 C792 569 792 647 744 696 M825 446 C914 536 914 680 825 770"/>'
        $optical=$optical -replace 'L671 497.*?C617 715','L666 490 Q685 517 656 529 L611 547 L625 580 L579 608 L613 635 Q617 652 617 677 C617 715'
    }
    $path=Join-Path $stage "optical-$size.svg"
    Set-Content -LiteralPath $path -Value $optical -Encoding utf8
    node $Cli icon $path -o $PSScriptRoot -p $size
    if ($LASTEXITCODE -ne 0) {throw 'Could not compile small icon.'}
}
# Windows PNG-in-ICO container. Reuse the exact same pixels as the window.
$sizes=16,24,32,40,48,64,128,256
$buffer=[IO.MemoryStream]::new()
$writer=[IO.BinaryWriter]::new($buffer)
try {
    $writer.Write([uint16]0)
    $writer.Write([uint16]1)
    $writer.Write([uint16]$sizes.Count)
    $offset=6+16*$sizes.Count
    foreach ($n in $sizes) {
        $bytes=[IO.File]::ReadAllBytes((Join-Path $PSScriptRoot "${n}x${n}.png"))
        $writer.Write([byte]($n%256))
        $writer.Write([byte]($n%256))
        $writer.Write([uint16]0)
        $writer.Write([uint16]1)
        $writer.Write([uint16]32)
        $writer.Write([uint32]$bytes.Length)
        $writer.Write([uint32]$offset)
        $offset+=$bytes.Length
    }
    foreach ($n in $sizes) {
        $writer.Write([IO.File]::ReadAllBytes((Join-Path $PSScriptRoot "${n}x${n}.png")))
    }
    [IO.File]::WriteAllBytes((Join-Path $PSScriptRoot 'OpenStage_Avatar.ico'),$buffer.ToArray())
} finally {
    $writer.Dispose()
    $buffer.Dispose()
}
