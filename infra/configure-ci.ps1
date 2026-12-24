param(
    [string]$Subscription = 'cf824570-a8ba-497a-a184-0a52f1830aa9',
    [string]$ResourceGroup = 'm365-myaacoub',
    [string]$Prefix = 'visitors-myaacoub',
    [string]$SqlServerName = 'visitors-myaacoub-sql-west3',
    [string]$DbRunnerName = 'visitors-myaacoub-db-runner',
    [string]$Repository = 'csdmichael/VisitorsApp'
)
$ErrorActionPreference = 'Stop'

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    $output = & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Executable failed: $($Arguments[0])" }
    return $output
}

$tenant = Invoke-Checked az @('account', 'show', '--subscription', $Subscription, '--query', 'tenantId', '-o', 'tsv')
$oidc = (Invoke-Checked gh @('api', "repos/$Repository/actions/oidc/customization/sub")) | ConvertFrom-Json
$subjectPrefix = $oidc.sub_claim_prefix
if (-not $subjectPrefix) {
    if ($oidc.use_default) { $subjectPrefix = "repo:$Repository" }
    else { throw 'Repository uses a custom OIDC subject; configure its exact prefix before continuing.' }
}
$groupId = "/subscriptions/$Subscription/resourceGroups/$ResourceGroup"
$runnerRoleName = "$Prefix Private Migration Operator"
$roleId = Invoke-Checked az @('role', 'definition', 'list', '--name', $runnerRoleName, '--query', '[0].name', '-o', 'tsv')
if (-not $roleId) {
    $definition = @{
        Name = $runnerRoleName
        IsCustom = $true
        Description = 'Start, run migrations on, and deallocate the private DB runner; no SQL firewall access.'
        Actions = @(
            'Microsoft.Compute/virtualMachines/read',
            'Microsoft.Compute/virtualMachines/instanceView/read',
            'Microsoft.Compute/virtualMachines/start/action',
            'Microsoft.Compute/virtualMachines/deallocate/action',
            'Microsoft.Compute/virtualMachines/runCommands/read',
            'Microsoft.Compute/virtualMachines/runCommands/write',
            'Microsoft.Compute/virtualMachines/runCommands/delete'
        )
        NotActions = @()
        AssignableScopes = @($groupId)
    } | ConvertTo-Json -Depth 5 -Compress
    $roleFile = Join-Path ([IO.Path]::GetTempPath()) ("visitors-role-" + [guid]::NewGuid() + ".json")
    try {
        [IO.File]::WriteAllText($roleFile, $definition)
        $roleId = Invoke-Checked az @('role', 'definition', 'create', '--role-definition', $roleFile, '--query', 'name', '-o', 'tsv')
    } finally { Remove-Item -LiteralPath $roleFile -ErrorAction SilentlyContinue }
}

foreach ($component in @('ui', 'api', 'db')) {
    $environment = "$component-production"
    $displayName = "$Prefix-$component-github"
    $clientId = Invoke-Checked az @('ad', 'app', 'list', '--display-name', $displayName, '--query', '[0].appId', '-o', 'tsv')
    if (-not $clientId) {
        $clientId = Invoke-Checked az @('ad', 'app', 'create', '--display-name', $displayName, '--query', 'appId', '-o', 'tsv')
    }
    $principalId = Invoke-Checked az @('ad', 'sp', 'list', '--filter', "appId eq '$clientId'", '--query', '[0].id', '-o', 'tsv')
    if (-not $principalId) {
        $principalId = Invoke-Checked az @('ad', 'sp', 'create', '--id', $clientId, '--query', 'id', '-o', 'tsv')
    }
    $records = (Invoke-Checked az @('ad', 'app', 'federated-credential', 'list', '--id', $clientId, '-o', 'json')) | ConvertFrom-Json
    $federated = $records | Where-Object name -eq "github-$environment" | Select-Object -First 1
    $subject = "${subjectPrefix}:environment:$environment"
    if (-not $federated -or $federated.subject -ne $subject) {
        $credential = @{
            name = "github-$environment"
            issuer = 'https://token.actions.githubusercontent.com'
            subject = $subject
            audiences = @('api://AzureADTokenExchange')
        } | ConvertTo-Json -Compress
        $credentialFile = Join-Path ([IO.Path]::GetTempPath()) ("visitors-oidc-" + [guid]::NewGuid() + ".json")
        try {
            [IO.File]::WriteAllText($credentialFile, $credential)
            if ($federated) {
                Invoke-Checked az @('ad', 'app', 'federated-credential', 'update', '--id', $clientId, '--federated-credential-id', $federated.id, '--parameters', $credentialFile, '-o', 'none') | Out-Null
            } else {
                Invoke-Checked az @('ad', 'app', 'federated-credential', 'create', '--id', $clientId, '--parameters', $credentialFile, '-o', 'none') | Out-Null
            }
        } finally { Remove-Item -LiteralPath $credentialFile -ErrorAction SilentlyContinue }
    }
    if ($component -eq 'db') {
        $scope = "$groupId/providers/Microsoft.Compute/virtualMachines/$DbRunnerName"
        Invoke-Checked az @('role', 'assignment', 'create', '--assignee-object-id', $principalId, '--assignee-principal-type', 'ServicePrincipal', '--role', $roleId, '--scope', $scope, '-o', 'none') | Out-Null
    } else {
        $scope = "$groupId/providers/Microsoft.Web/sites/$Prefix-$component"
        Invoke-Checked az @('role', 'assignment', 'create', '--assignee-object-id', $principalId, '--assignee-principal-type', 'ServicePrincipal', '--role', 'Website Contributor', '--scope', $scope, '-o', 'none') | Out-Null
    }
    Invoke-Checked gh @('api', '--method', 'PUT', "repos/$Repository/environments/$environment") | Out-Null
    $variables = @{
        AZURE_CLIENT_ID = $clientId
        AZURE_TENANT_ID = $tenant
        AZURE_SUBSCRIPTION_ID = $Subscription
        AZURE_RESOURCE_GROUP = $ResourceGroup
        AZURE_UI_APP = "$Prefix-ui"
        AZURE_API_APP = "$Prefix-api"
        AZURE_SQL_SERVER_NAME = $SqlServerName
        AZURE_SQL_SERVER = "$SqlServerName.database.windows.net"
        AZURE_DB_RUNNER = $DbRunnerName
    }
    foreach ($entry in $variables.GetEnumerator()) {
        Invoke-Checked gh @('variable', 'set', $entry.Key, '--repo', $Repository, '--env', $environment, '--body', $entry.Value) | Out-Null
    }
    Write-Output "$component configured; principal ID: $principalId"
    if ($component -eq 'db') {
        Write-Output "SQL migration permissions belong to $DbRunnerName's managed identity, not the GitHub principal."
    }
}
