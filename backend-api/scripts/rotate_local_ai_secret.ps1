<# Explicit local rotation only. Running services keep their old in-memory value
   until the API, AI and workers are restarted together by the operator. #>
[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$EnvFile)
$ErrorActionPreference='Stop'
$taskEnv=[IO.Path]::GetFullPath($EnvFile)
if (-not [IO.Path]::IsPathRooted($EnvFile) -or -not (Test-Path -LiteralPath $taskEnv -PathType Leaf)) { throw 'An existing absolute external environment path is required.' }
$taskRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..')).TrimEnd('\')+'\'
if ($taskEnv.StartsWith($taskRoot,[StringComparison]::OrdinalIgnoreCase)) { throw 'Secrets must be outside the checkout.' }
$taskDirectory=Split-Path -Parent $taskEnv
if (((Get-Item -LiteralPath $taskDirectory).Attributes -band [IO.FileAttributes]::ReparsePoint) -or ((Get-Item -LiteralPath $taskEnv).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Reparse points are not allowed.' }
# Rotation is allowed only in the already protected migration directory.
$taskAcl=[IO.Directory]::GetAccessControl($taskDirectory,[Security.AccessControl.AccessControlSections]::Access)
$taskMe=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$taskAllowed=@($taskMe,'S-1-5-18','S-1-5-32-544')
if (@($taskAcl.Access | Where-Object {$_.AccessControlType -eq 'Allow' -and $_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value -notin $taskAllowed}).Count) { throw 'Protect the external directory before rotating secrets.' }
$taskContent=[IO.File]::ReadAllText($taskEnv)
if ($taskContent -match '(?m)^\s*INTERNAL_AI_SECRET_FILE\s*=') { throw 'A file secret is already configured. Coordinate a new explicit rotation.' }
if ([regex]::Matches($taskContent,'(?m)^\s*INTERNAL_AI_SECRET\s*=').Count -ne 1) { throw 'Require exactly one existing internal-secret setting.' }
$taskKey=Join-Path $taskDirectory 'internal-ai.key'
$taskTemporary=Join-Path $taskDirectory 'backend.rotation.tmp'
$taskBackup=Join-Path $taskDirectory 'backend.before-ai-rotation.env'
foreach ($taskPath in @($taskKey,$taskTemporary,$taskBackup)) { if (Test-Path -LiteralPath $taskPath) { throw 'Rotation output exists; no overwrite is allowed.' } }
$taskRandom=New-Object byte[] 48
$taskGenerator=[Security.Cryptography.RandomNumberGenerator]::Create()
try { $taskGenerator.GetBytes($taskRandom) } finally { $taskGenerator.Dispose() }
$taskValue=[Convert]::ToBase64String($taskRandom)
$taskStream=[IO.File]::Open($taskKey,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
try { $taskBytes=[Text.Encoding]::UTF8.GetBytes($taskValue); $taskStream.Write($taskBytes,0,$taskBytes.Length) } finally { $taskStream.Dispose() }
$taskKeyPath=$taskKey.Replace('\','/')
$taskUpdated=[regex]::Replace($taskContent,'(?m)^\s*INTERNAL_AI_SECRET\s*=.*$',{param($m) 'INTERNAL_AI_SECRET_FILE="'+$taskKeyPath+'"'})
[IO.File]::WriteAllText($taskTemporary,$taskUpdated,(New-Object Text.UTF8Encoding($false)))
[IO.File]::Replace($taskTemporary,$taskEnv,$taskBackup)
[Array]::Clear($taskRandom,0,$taskRandom.Length)
$taskValue=$null;$taskContent=$null
[pscustomobject]@{localAiSecretRotated=$true;randomBytes=48;recoveryCopyProtected=$true;servicesRestarted=$false;secretsPrinted=$false} | ConvertTo-Json
