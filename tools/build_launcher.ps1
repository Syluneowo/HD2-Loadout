# Build both GUI entry points in the portable package root using Windows .NET Framework.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Destination,
    [string]$Version = ''
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path -LiteralPath $compiler -PathType Leaf)) {
    throw 'The Windows x64 .NET Framework C# compiler is required to build the launcher.'
}
if (-not $Version) {
    $project = [IO.File]::ReadAllText((Join-Path $root 'src\project.py'))
    $Version = [regex]::Match($project, '(?m)^VERSION = "([0-9.]+)"').Groups[1].Value
}
if ($Version -notmatch '\A[0-9]+\.[0-9]+\.[0-9]+\z') {
    throw 'Expected a numeric major.minor.patch version in src/project.py or -Version.'
}
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
[IO.Directory]::CreateDirectory($target) | Out-Null
$icon = Join-Path $root 'src\scope.ico'
$metadata = Join-Path ([IO.Path]::GetTempPath()) ('HD2-' + [guid]::NewGuid().ToString('N') + '.cs')
try {
    $attributes = @"
using System.Reflection;
[assembly: AssemblyVersion("$Version.0")]
[assembly: AssemblyFileVersion("$Version.0")]
[assembly: AssemblyInformationalVersion("$Version")]
"@
    [IO.File]::WriteAllText($metadata, $attributes, [Text.Encoding]::ASCII)
    foreach ($kind in @('Launcher', 'Updater')) {
        $name = if ($kind -eq 'Launcher') { 'HD2-Loadout.exe' } else { 'HD2-Updater.exe' }
        $exe = Join-Path $target $name
        $source = Join-Path $PSScriptRoot "$kind.cs"
        & $compiler /noconfig /nologo /target:winexe /platform:x64 /optimize+ /debug- /codepage:65001 /warnaserror+ /reference:System.dll /reference:System.Windows.Forms.dll "/win32icon:$icon" "/out:$exe" $source $metadata
        if ($LASTEXITCODE -ne 0) { throw "$kind compilation failed." }
        if ([Diagnostics.FileVersionInfo]::GetVersionInfo($exe).ProductVersion -ne $Version) {
            throw "$kind version does not match the requested package version."
        }
        Write-Output $exe
    }
}
finally {
    if (Test-Path -LiteralPath $metadata) { Remove-Item -LiteralPath $metadata }
}
