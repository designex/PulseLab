$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$base = Join-Path ${env:ProgramFiles(x86)} 'Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8'
if (!(Test-Path (Join-Path $base 'mscorlib.dll'))) { throw 'Building requires the .NET Framework 4.8 targeting pack.' }
$bundle = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\Runtime\Editor'))
$work = (New-Item -ItemType Directory -Force -Path .\build).FullName
$env:DOTNET_CLI_HOME = $work
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_SKIP_FIRST_TIME_EXPERIENCE = '1'
$env:TEMP = $work
$env:TMP = $work
$sdk = (dotnet --list-sdks | Where-Object { $_ -match '^[8-9]\.' -or $_ -match '^1\d\.' } | Select-Object -Last 1)
if ($sdk -notmatch '^([^ ]+) \[(.*)\]') { throw 'Building requires .NET 8 or newer SDK.' }
$csc = Join-Path $Matches[2] "$($Matches[1])\Roslyn\bincore\csc.dll"
$files = @('mscorlib','System','System.Core','System.Drawing','System.Windows.Forms','System.Web.Extensions','System.IO.Compression','System.Xml','System.Net.Http')
$refs = @($files | ForEach-Object { "-r:$base\$_.dll" })
$refs += @("-r:$bundle\Microsoft.Web.WebView2.Core.dll","-r:$bundle\Microsoft.Web.WebView2.WinForms.dll")
$managed = @(
    "/resource:$bundle\Microsoft.Web.WebView2.Core.dll,Microsoft.Web.WebView2.Core.dll",
    "/resource:$bundle\Microsoft.Web.WebView2.WinForms.dll,Microsoft.Web.WebView2.WinForms.dll"
)
dotnet $csc /noconfig /nostdlib /optimize+ /deterministic+ /target:winexe /platform:x64 /codepage:65001 /out:build\PulseLab.exe @refs @managed /win32icon:icon.ico /win32manifest:manifest.xml PulseLab.cs
if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
Write-Output 'Rebuilt EXE in Source\build. Use the executable alongside the original Runtime folder.'
