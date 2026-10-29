<# Move local credentials into a restricted directory. No Firebase/provider calls.
   Default is a redacted dry run; -Apply performs the local migration.
   Existing external files are never overwritten. A protected recovery copy of
   the old environment is retained outside the checkout. #>
[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Destination, [switch]$Apply, [switch]$Resume)
$ErrorActionPreference = 'Stop'
$taskRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$taskDestination = [IO.Path]::GetFullPath($Destination)
$taskPrefix = $taskRoot.TrimEnd('\') + '\'
if (-not [IO.Path]::IsPathRooted($Destination) -or $taskDestination.Equals($taskRoot, [StringComparison]::OrdinalIgnoreCase) -or $taskDestination.StartsWith($taskPrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The secret directory must be an absolute path outside the checkout.'
}
# Packaged desktop tools can redirect AppData writes into their own package
# cache. A later Explorer-launched Python process cannot see that logical path.
foreach ($taskAppData in @((Join-Path $env:USERPROFILE 'AppData'), $env:LOCALAPPDATA, $env:APPDATA) | Where-Object { $_ }) {
    $taskAppDataRoot = [IO.Path]::GetFullPath($taskAppData).TrimEnd('\')
    if ($taskDestination.Equals($taskAppDataRoot, [StringComparison]::OrdinalIgnoreCase) -or $taskDestination.StartsWith($taskAppDataRoot+'\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Choose a protected directory outside AppData, for example D:\EHR-Nexus-Private\secrets. Packaged-app redirection can hide AppData files from the normal launcher. No credentials were moved.'
    }
}
# Refuse junctions/symlinks anywhere in the destination ancestry.
$taskAncestor = $taskDestination
while ($taskAncestor) {
    if (Test-Path -LiteralPath $taskAncestor) {
        if ((Get-Item -LiteralPath $taskAncestor -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Secret paths must not use reparse points.' }
    }
    $taskParent = Split-Path -Parent $taskAncestor
    if ($taskParent -eq $taskAncestor) { break }
    $taskAncestor = $taskParent
}
$taskEnv = Join-Path $taskRoot 'backend-api\.env'
$taskExternalEnv = Join-Path $taskDestination 'backend.env'
$taskOriginalEnv = Join-Path $taskDestination 'backend.original.env'
if (-not (Test-Path -LiteralPath $taskEnv -PathType Leaf)) { throw 'Backend environment is unavailable.' }
$taskContent = [IO.File]::ReadAllText($taskEnv)
if ($taskContent -match '(?m)^\s*NEXUS_ENV_FILE\s*=') { throw 'External environment is already configured; use the preflight to verify it.' }
$taskFiles = @()
foreach ($taskFolder in @($taskRoot, (Join-Path $taskRoot 'backend-api'))) {
    $taskFiles += @(Get-ChildItem -LiteralPath $taskFolder -File -Force | Where-Object { $_.Name -like '*firebase-adminsdk*.json' -or $_.Name -eq 'serviceAccountKey.json' })
}
if (-not $taskFiles.Count) { throw 'No local Firebase credential was found; ADC installations do not need this migration.' }
$taskAssignments = [regex]::Matches($taskContent, '(?m)^\s*FIREBASE_SERVICE_ACCOUNT_KEY_PATH\s*=\s*(.+?)\s*$')
if ($taskAssignments.Count -ne 1) { throw 'Require exactly one configured Firebase credential path before migration.' }
$taskConfigured = $taskAssignments[0].Groups[1].Value.Trim().Trim('"').Trim("'")
$taskSourceCredential = if ([IO.Path]::IsPathRooted($taskConfigured)) { [IO.Path]::GetFullPath($taskConfigured) } else { [IO.Path]::GetFullPath((Join-Path (Join-Path $taskRoot 'backend-api') $taskConfigured)) }
if (-not ($taskFiles.FullName -contains $taskSourceCredential)) { throw 'Configured credential must be one of the explicitly inventoried local files.' }
$taskMapping = @()
$taskIndex = 0
foreach ($taskFile in $taskFiles) {
    if ($taskFile.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Credential source must not be a reparse point.' }
    $taskIndex++
    $taskTarget = Join-Path $taskDestination ("firebase-$taskIndex.json")
    if ((Test-Path -LiteralPath $taskTarget) -and -not $Resume) { throw 'Destination credential already exists; no overwrite is allowed.' }
    $taskMapping += [pscustomobject]@{ Source=$taskFile.FullName; Target=$taskTarget }
}
foreach ($taskOutput in @($taskExternalEnv, $taskOriginalEnv)) { if ((Test-Path -LiteralPath $taskOutput) -and -not $Resume) { throw 'Destination environment already exists; no overwrite is allowed.' } }
if (-not $Apply) {
    [pscustomobject]@{mode='dry-run';credentials=$taskFiles.Count;externalDirectory=$taskDestination;secretsPrinted=$false;cloudActions=$false} | ConvertTo-Json
    exit 0
}
$taskSid = [Security.Principal.WindowsIdentity]::GetCurrent().User
function Protect-TaskPath([string]$LiteralPath, [bool]$Directory) {
    $taskAcl = if ($Directory) { New-Object Security.AccessControl.DirectorySecurity } else { New-Object Security.AccessControl.FileSecurity }
    $taskAcl.SetAccessRuleProtection($true, $false)
    foreach ($taskAllowed in @($taskSid, (New-Object Security.Principal.SecurityIdentifier 'S-1-5-18'), (New-Object Security.Principal.SecurityIdentifier 'S-1-5-32-544'))) {
        $taskRule = if ($Directory) {
            New-Object Security.AccessControl.FileSystemAccessRule($taskAllowed, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
        } else { New-Object Security.AccessControl.FileSystemAccessRule($taskAllowed, 'FullControl', 'Allow') }
        $taskAcl.AddAccessRule($taskRule)
    }
    # Apply only the DACL. Set-Acl can request unrelated SACL/owner privileges
    # when resuming a directory whose inherited security has already changed.
    if ($Directory) { [IO.Directory]::SetAccessControl($LiteralPath, $taskAcl) }
    else { [IO.File]::SetAccessControl($LiteralPath, $taskAcl) }
}
New-Item -ItemType Directory -Path $taskDestination -Force | Out-Null
Protect-TaskPath $taskDestination $true
foreach ($taskPair in $taskMapping) {
    if (-not (Test-Path -LiteralPath $taskPair.Target)) { Copy-Item -LiteralPath $taskPair.Source -Destination $taskPair.Target }
    Protect-TaskPath $taskPair.Target $false
    if ((Get-FileHash -LiteralPath $taskPair.Source -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $taskPair.Target -Algorithm SHA256).Hash) { throw 'Credential copy integrity check failed. Original remains intact.' }
}
if (-not (Test-Path -LiteralPath $taskOriginalEnv)) { Copy-Item -LiteralPath $taskEnv -Destination $taskOriginalEnv }
if ((Get-FileHash -LiteralPath $taskEnv -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $taskOriginalEnv -Algorithm SHA256).Hash) { throw 'Environment changed after the previous attempt. No overwrite is allowed.' }
Protect-TaskPath $taskOriginalEnv $false
$taskSelected = ($taskMapping | Where-Object Source -EQ $taskSourceCredential).Target.Replace('\','/')
$taskRewritten = [regex]::Replace($taskContent, '(?m)^\s*FIREBASE_SERVICE_ACCOUNT_KEY_PATH\s*=.*$', { param($m) 'FIREBASE_SERVICE_ACCOUNT_KEY_PATH="' + $taskSelected + '"' })
if (Test-Path -LiteralPath $taskExternalEnv) {
    if ([IO.File]::ReadAllText($taskExternalEnv) -cne $taskRewritten) { throw 'External environment differs from the expected migration. No overwrite is allowed.' }
} else { [IO.File]::WriteAllText($taskExternalEnv, $taskRewritten, (New-Object Text.UTF8Encoding($false))) }
Protect-TaskPath $taskExternalEnv $false
# Cutover is last. Do not take ownership of legacy administrator-owned files.
# The old environment becomes a public path-only pointer; verified key copies
# are removed using the existing directory deletion permission.
$taskPointer = 'NEXUS_ENV_FILE="' + $taskExternalEnv.Replace('\','/') + '"' + [Environment]::NewLine
[IO.File]::WriteAllText($taskEnv, $taskPointer, (New-Object Text.UTF8Encoding($false)))
foreach ($taskPair in $taskMapping) { Remove-Item -LiteralPath $taskPair.Source }
[pscustomobject]@{mode='migrated';credentials=$taskFiles.Count;sourceCredentialsRemoved=$true;protectedRecoveryCopy=$true;servicesRestarted=$false;cloudKeysRevoked=$false;secretsPrinted=$false} | ConvertTo-Json
