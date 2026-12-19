# Build a personal source installation using the official CPython embedded runtime.
# Run on Windows x64 after preparing your own local image assets.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Destination,
    [string]$Uv = 'uv',
    [string]$Controller = '',
    [string]$Archive = ''
)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$target = [IO.Path]::GetFullPath($Destination)
if (Test-Path -LiteralPath $target) {throw 'Select a new destination directory to protect your settings.'}
$version = '3.14.11'
$name = "python-$version-embed-amd64.zip"
$expected = '52B9775FE08EB7344068FB2EA161482CD78FDCCBBE921603271CD60AAAEC5964'
if (-not $Archive) {
    $cache = Join-Path $root 'build'
    New-Item -ItemType Directory -Path $cache -Force | Out-Null
    $Archive = Join-Path $cache $name
    if (-not (Test-Path -LiteralPath $Archive)) {
        Invoke-WebRequest -Uri "https://www.python.org/ftp/python/$version/$name" -OutFile $Archive
    }
}
if ((Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash -ne $expected) {throw 'Unexpected CPython archive.'}
$src = Join-Path $target 'src'
$runtime = Join-Path $target 'runtime'
New-Item -ItemType Directory -Path $src | Out-Null
Expand-Archive -LiteralPath $Archive -DestinationPath $runtime
$windowed = Join-Path $runtime 'pythonw.exe'
foreach ($file in @('python.exe','pythonw.exe')) {
    $sig=Get-AuthenticodeSignature -LiteralPath (Join-Path $runtime $file)
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
        throw 'Python publisher verification failed.'
    }
}
@('python314.zip','.','Lib\site-packages','..\src','import site') | Set-Content -LiteralPath (Join-Path $runtime 'python314._pth') -Encoding ascii
$python = Join-Path $runtime 'python.exe'
& $Uv pip install --python $python --target (Join-Path $runtime 'Lib\site-packages') --only-binary :all: --link-mode copy -r (Join-Path $root 'requirements.txt')
if ($LASTEXITCODE -ne 0) {throw 'Installing Python wheels failed.'}
Get-ChildItem -LiteralPath (Join-Path $root 'src') -File -Filter '*.py' | ForEach-Object {Copy-Item -LiteralPath $_.FullName -Destination $src}
Copy-Item -LiteralPath (Join-Path $root 'src\scope.ico'),(Join-Path $root 'src\assets') -Destination $src -Recurse
foreach ($doc in @('README.md','README.zh-CN.md','LICENSE','NOTICE.md','CHANGELOG.md')) {
    Copy-Item -LiteralPath (Join-Path $root $doc) -Destination $target
}
if ($Controller) {
    & $python (Join-Path $root 'tools\import_library.py') --controller $Controller --data (Join-Path $target 'data')
    if ($LASTEXITCODE -ne 0) {throw 'Could not import the private macro names.'}
}
# Keep an icon available to Explorer when the installation is on another drive.
$sourceIcon = Join-Path $src 'scope.ico'
$iconHash = (Get-FileHash -LiteralPath $sourceIcon -Algorithm SHA256).Hash
$iconDir = Join-Path $env:LOCALAPPDATA 'HD2-Loadout\Icons'
New-Item -ItemType Directory -Path $iconDir -Force | Out-Null
$shortcutIcon = Join-Path $iconDir ('HD2-Loadout-' + $iconHash.Substring(0,8) + '.ico')
Copy-Item -LiteralPath $sourceIcon -Destination $shortcutIcon -Force
$shell = New-Object -ComObject WScript.Shell
foreach ($kind in @('HD2-Loadout','HD2-Loadout Auto','HD2-Loadout Keyboard')) {
    $shortcut = $shell.CreateShortcut((Join-Path $target "$kind.lnk"))
    $shortcut.TargetPath = $windowed
    $shortcut.Arguments = '"' + (Join-Path $src 'app.py') + '"'
    if ($kind -eq 'HD2-Loadout Auto') {$shortcut.Arguments += ' --auto'}
    if ($kind -eq 'HD2-Loadout Keyboard') {$shortcut.Arguments += ' --keyboard'}
    $shortcut.WorkingDirectory = $target
    $shortcut.IconLocation = $shortcutIcon + ',0'
    $shortcut.Save()
}
& (Join-Path $PSScriptRoot 'build_launcher.ps1') -Destination $target
Write-Output "Local installation ready in $target"
