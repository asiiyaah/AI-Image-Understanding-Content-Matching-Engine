
param([switch]$Apply)

$ErrorActionPreference = 'Stop'
$root = 'C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine'
$imageDir = Join-Path $root 'seed_data\images'
$manifestPath = Join-Path $root 'seed_data\manifest.json'

function Get-SignatureMime {
    param([Parameter(Mandatory = $true)][string]$Path)

    $stream = [System.IO.File]::OpenRead($Path)
    try {
        $bytes = New-Object byte[] 12
        $read = $stream.Read($bytes, 0, $bytes.Length)
    }
    finally {
        $stream.Dispose()
    }

    if ($read -ge 3 -and $bytes[0] -eq 0xFF -and $bytes[1] -eq 0xD8 -and $bytes[2] -eq 0xFF) {
        return 'image/jpeg'
    }
    if ($read -ge 8 -and $bytes[0] -eq 0x89 -and $bytes[1] -eq 0x50 -and $bytes[2] -eq 0x4E -and
        $bytes[3] -eq 0x47 -and $bytes[4] -eq 0x0D -and $bytes[5] -eq 0x0A -and
        $bytes[6] -eq 0x1A -and $bytes[7] -eq 0x0A) {
        return 'image/png'
    }
    if ($read -ge 12 -and [System.Text.Encoding]::ASCII.GetString($bytes, 0, 4) -eq 'RIFF' -and
        [System.Text.Encoding]::ASCII.GetString($bytes, 8, 4) -eq 'WEBP') {
        return 'image/webp'
    }

    throw "Unrecognized image signature: $Path"
}

$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
$entries = @($manifest.images)
if ($entries.Count -ne 40) {
    throw "Manifest must contain exactly 40 images; found $($entries.Count)."
}

$mimeByName = @{}
foreach ($entry in $entries) {
    if ($mimeByName.ContainsKey([string]$entry.filename)) {
        throw "Duplicate manifest filename: $($entry.filename)"
    }
    $mimeByName[[string]$entry.filename] = [string]$entry.mime_type
}

$changes = @()
for ($n = 1; $n -le 10; $n++) {
    $number = $n.ToString('00')
    $sourceMime = 'image/jpeg'
    $convert = $false
    if ($n -eq 8) {
        $sourceMime = 'image/png'
        $convert = $true
    }

    $changes += [pscustomobject]@{
        Source = "red_fox-$number.png"
        Target = "red_fox-$number.jpg"
        SourceMime = $sourceMime
        TargetMime = 'image/jpeg'
        Convert = $convert
    }
}
$changes += @(
    [pscustomobject]@{ Source = 'wolf-07.jpg'; Target = 'wolf-07.png'; SourceMime = 'image/jpeg'; TargetMime = 'image/png'; Convert = $true },
    [pscustomobject]@{ Source = 'wolf-09.jpg'; Target = 'wolf-09.png'; SourceMime = 'image/jpeg'; TargetMime = 'image/png'; Convert = $true },
    [pscustomobject]@{ Source = 'bear-03.jpg'; Target = 'bear-03.png'; SourceMime = 'image/jpeg'; TargetMime = 'image/png'; Convert = $true }
)

$manifestNames = @($entries | ForEach-Object { [string]$_.filename })
$diskNames = @(Get-ChildItem -LiteralPath $imageDir -File | ForEach-Object { $_.Name })
$targetNames = @($changes | ForEach-Object { $_.Target })
$sourceNames = @($changes | ForEach-Object { $_.Source })

# Safe to rerun after a successful reconciliation: validate and exit without changes.
$alreadyReconciled = Compare-Object `
    -ReferenceObject @($manifestNames | Sort-Object) `
    -DifferenceObject @($diskNames | Sort-Object)
if (-not $alreadyReconciled) {
    $badSignatures = @()
    foreach ($entry in $entries) {
        $path = Join-Path $imageDir ([string]$entry.filename)
        if ((Get-SignatureMime -Path $path) -ne [string]$entry.mime_type) {
            $badSignatures += [string]$entry.filename
        }
    }
    if ($badSignatures.Count -eq 0) {
        Write-Host 'Already reconciled: all 40 manifest filenames and signatures match.'
        return
    }
}

# Require the exact known pre-reconciliation state; do not guess or overwrite.
$expectedBefore = @($manifestNames | Where-Object { $targetNames -notcontains $_ }) + $sourceNames
$preDiff = Compare-Object `
    -ReferenceObject @($expectedBefore | Sort-Object) `
    -DifferenceObject @($diskNames | Sort-Object)
if ($preDiff) {
    $preDiff | Format-Table
    throw 'Directory contents differ from the expected pre-reconciliation set; no changes made.'
}

foreach ($change in $changes) {
    $sourcePath = Join-Path $imageDir $change.Source
    $targetPath = Join-Path $imageDir $change.Target

    if (-not (Test-Path -LiteralPath $sourcePath -PathType Leaf)) {
        throw "Missing source file: $sourcePath"
    }
    if (Test-Path -LiteralPath $targetPath) {
        throw "Target already exists; refusing to overwrite: $targetPath"
    }
    if (-not $mimeByName.ContainsKey($change.Target) -or
        $mimeByName[$change.Target] -ne $change.TargetMime) {
        throw "Manifest MIME mismatch for target $($change.Target)"
    }
    if ((Get-SignatureMime -Path $sourcePath) -ne $change.SourceMime) {
        throw "Source signature mismatch: $sourcePath"
    }
}

# Check every unaffected file against its manifest MIME before proceeding.
foreach ($entry in $entries) {
    if ($targetNames -notcontains [string]$entry.filename) {
        $path = Join-Path $imageDir ([string]$entry.filename)
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "Missing unaffected manifest file: $path"
        }
        if ((Get-SignatureMime -Path $path) -ne [string]$entry.mime_type) {
            throw "Unaffected file has the wrong signature: $path"
        }
    }
}

$changes |
    Select-Object Source, Target, SourceMime, TargetMime,
        @{Name = 'Action'; Expression = { if ($_.Convert) { 'convert + rename' } else { 'rename only' } }} |
    Format-Table -AutoSize

if (-not $Apply) {
    Write-Host 'Dry run only. No files changed. Re-run with -Apply only after review.'
    return
}

Add-Type -AssemblyName System.Drawing

$token = [guid]::NewGuid().ToString('N')
$parentDir = Split-Path -Parent $imageDir
$stageDir = Join-Path $parentDir ".image-reconcile-stage-$token"
$backupDir = Join-Path $parentDir "image-reconcile-backup-$token"
New-Item -ItemType Directory -Path $stageDir | Out-Null
New-Item -ItemType Directory -Path $backupDir | Out-Null

try {
    # Build and validate every output before moving any source.
    foreach ($change in $changes) {
        $sourcePath = Join-Path $imageDir $change.Source
        $stagedPath = Join-Path $stageDir $change.Target

        if (-not $change.Convert) {
            Copy-Item -LiteralPath $sourcePath -Destination $stagedPath
        }
        else {
            $image = [System.Drawing.Image]::FromFile($sourcePath)
            try {
                if ($change.TargetMime -eq 'image/png') {
                    $image.Save($stagedPath, [System.Drawing.Imaging.ImageFormat]::Png)
                }
                else {
                    $bitmap = [System.Drawing.Bitmap]::new($image.Width, $image.Height)
                    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
                    $parameters = [System.Drawing.Imaging.EncoderParameters]::new(1)
                    $quality = [System.Drawing.Imaging.EncoderParameter]::new(
                        [System.Drawing.Imaging.Encoder]::Quality,
                        [long]95
                    )
                    try {
                        $graphics.Clear([System.Drawing.Color]::White)
                        $graphics.DrawImage($image, 0, 0, $image.Width, $image.Height)
                        $parameters.Param[0] = $quality
                        $codec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() |
                            Where-Object { $_.MimeType -eq 'image/jpeg' } |
                            Select-Object -First 1
                        if (-not $codec) { throw 'JPEG encoder is unavailable.' }
                        $bitmap.Save($stagedPath, $codec, $parameters)
                    }
                    finally {
                        $quality.Dispose()
                        $parameters.Dispose()
                        $graphics.Dispose()
                        $bitmap.Dispose()
                    }
                }
            }
            finally {
                $image.Dispose()
            }
        }

        if ((Get-SignatureMime -Path $stagedPath) -ne $change.TargetMime) {
            throw "Staged output has the wrong signature: $stagedPath"
        }
    }

    # Keep every original in a backup outside the seed image directory.
    foreach ($change in $changes) {
        Move-Item -LiteralPath (Join-Path $imageDir $change.Source) `
            -Destination (Join-Path $backupDir $change.Source)
        Move-Item -LiteralPath (Join-Path $stageDir $change.Target) `
            -Destination (Join-Path $imageDir $change.Target)
    }

    $finalNames = @(Get-ChildItem -LiteralPath $imageDir -File | ForEach-Object { $_.Name })
    $finalDiff = Compare-Object `
        -ReferenceObject @($manifestNames | Sort-Object) `
        -DifferenceObject @($finalNames | Sort-Object)
    if ($finalDiff) { throw 'Final directory filenames do not match the manifest.' }

    foreach ($entry in $entries) {
        $path = Join-Path $imageDir ([string]$entry.filename)
        if ((Get-SignatureMime -Path $path) -ne [string]$entry.mime_type) {
            throw "Final signature does not match manifest MIME: $path"
        }
    }

    [System.IO.Directory]::Delete($stageDir)
    Write-Host "Success: 40 manifest files validated. Originals preserved in $backupDir"
}
catch {
    # Restore original names from the backup if a commit or final check failed.
    foreach ($change in $changes) {
        $sourcePath = Join-Path $imageDir $change.Source
        $targetPath = Join-Path $imageDir $change.Target
        $backupPath = Join-Path $backupDir $change.Source
        $recoveryPath = Join-Path $stageDir ("rollback-" + $change.Target)

        if (Test-Path -LiteralPath $targetPath) {
            Move-Item -LiteralPath $targetPath -Destination $recoveryPath
        }
        if (-not (Test-Path -LiteralPath $sourcePath) -and
            (Test-Path -LiteralPath $backupPath)) {
            Move-Item -LiteralPath $backupPath -Destination $sourcePath
        }
    }
    throw
}
