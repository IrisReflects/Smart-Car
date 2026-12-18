param([string]$OutDir="output", [string]$Install="D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS",
      [string]$Template="C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\gb_part.prtdot",
      [string]$Mode="build")
$ErrorActionPreference="Stop"
Push-Location $PSScriptRoot
try {
 $tmp=Join-Path $env:TEMP IrisCarSW26
 New-Item -Type Directory -Force $tmp,logs,$OutDir | Out-Null
 $log="logs/$(Get-Date -Format yyyyMMdd-HHmmss)-$Mode.txt"
 $dll='SolidWorks.Interop.sldworks.dll'
 Copy-Item "$Install\api\redist\$dll" $tmp -Force
 & "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /platform:x64 /codepage:65001 /r:"$tmp\$dll" /out:"$tmp\Plate.exe" Plate.cs 2>&1 | Tee-Object $log
 if($LASTEXITCODE){throw "compiler failed"}
 & "$tmp\Plate.exe" (Resolve-Path $OutDir).Path $Template $Mode 2>&1 | Tee-Object -Append $log
 if($LASTEXITCODE){throw "see $log"}
} finally { Pop-Location }
