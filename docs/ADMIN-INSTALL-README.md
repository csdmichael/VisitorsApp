# Administrator installation guide

This guide deploys the current Phase 1 application to Azure using PowerShell,
Azure CLI, Bicep and GitHub Actions. It creates billable resources. Phase 2 AI
is not implemented or installed by these steps. Review the
[cost estimate](AZURE-ACR-README.md) and your security requirements first.

## Contents

1. [Prerequisites and planning](#1-prerequisites-and-planning)
2. [Prepare source and first administrator](#2-prepare-source-and-first-administrator)
3. [Sign in and create a resource group](#3-sign-in-and-create-a-resource-group)
4. [Provision application and SQL](#4-provision-application-and-sql)
5. [Provision private connectivity](#5-provision-private-connectivity)
6. [Bootstrap database and identities](#6-bootstrap-database-and-identities)
7. [Configure deployment workflows](#7-configure-deployment-workflows)
8. [Deploy and verify](#8-deploy-and-verify)
9. [Operations and troubleshooting](#9-operations-and-troubleshooting)

Screenshots below are from an isolated local instance with synthetic data; Azure
portal and GitHub screens vary by account and change over time.

## 1. Prerequisites and planning

- An Azure subscription and permission to create resources, custom roles and
  role assignments, plus Microsoft Entra application registrations and service
  principals. GitHub repository administration is required for Actions
  environments and OIDC. The SQL administrator must be an Entra **user**.
- Azure CLI with Bicep, GitHub CLI, Git, Python 3.13 and Node 24 LTS (or Node
  22.12+ as supported by the project). Sign in with `az login` and `gh auth login`.
- A GitHub clone with Actions enabled. The supplied workflows target `main` and
  the three `*-production` environments. Separate dev/QA deployment targets
  require their own environment names, OIDC subjects and workflow changes;
  do not point production workflows at multiple environments.
- An existing Azure Communication Services (ACS) resource **in the target
  resource group**, with an email service, verified connected domain and sender.
  The template references this existing resource; it does not create it or verify
  a domain. Confirm its endpoint region: the template constructs a
  `unitedstates.communication.azure.com` endpoint, so adjust its setting if your
  ACS endpoint differs.
- Select unique names, regions, an isolated VNet address range and a verified
  sender. The network template contains fixed `10.196.0.0/16` subnets and
  `10.196.1.4` SQL endpoint response rule; review/edit them for conflicts before
  deployment. SQL public access remains disabled. Cross-region SQL connectivity
  and data movement can incur additional costs.

## 2. Prepare source and first administrator

Clone your approved fork and work from its root:

```powershell
git clone <your-repository-url>
Set-Location VisitorsApp
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r db\requirements.txt
```

Disable the three deployment workflows in the fork before pushing setup changes:
their `main` triggers are independent and otherwise can race. Enable them after
the initial source and migration are pushed, then run them in the order below.

**Important:** the first SQL migration includes a project-specific seeded admin.
Before running a new installation, add a reviewed, numbered SQL migration after
the existing files to create your organization's first active admin and
deactivate the seeded account. Use the `dbo.staff` schema in
[001_initial.sql](../db/migrations/001_initial.sql), including a unique,
deliverable email and `role = 'admin'`. Test it and ensure at least one approved
admin remains active. Never change an already-applied migration: checksums are
enforced. Do not rely on the seed account or assume the Entra SQL administrator
automatically has application access.

For a **new, empty installation**, for example, create
`db\migrations\003_first_admin.sql` with the following after replacing all three
placeholders. Use a lowercase email for the new admin and the exact seeded email
from the initial migration; they must differ. Review the file under your
organization's change-control process. Do not run this example unchanged.

```sql
IF '<first-admin-email>' = '<seeded-email>'
    THROW 51000, 'The replacement and seeded emails must differ', 1;

INSERT dbo.staff(name, email, role, is_active)
VALUES (N'<first-admin-name>', '<first-admin-email>', 'admin', 1);

UPDATE dbo.staff SET is_active = 0 WHERE email = '<seeded-email>';
IF @@ROWCOUNT <> 1
    THROW 51000, 'Expected exactly one seeded administrator', 1;
```

Commit and push the reviewed migration and source to the fork's `main` with
deployment workflows disabled, then bootstrap from the **same commit** locally.
This keeps migration checksums identical when Actions runs later.

## 3. Sign in and create a resource group

Set values for **your** deployment; do not reuse the original deployment's
subscription, names or script defaults. Resource names must be globally unique
where Azure requires it.

```powershell
az login
gh auth login
$subscription = '<subscription-id>'
$resourceGroup = '<resource-group>'
$location = 'westus2'
$sqlLocation = 'westus3'
$prefix = '<unique-prefix>'
$sqlServerName = "$prefix-sql-west3"
$sqlAdminId = '<entra-user-object-id>'
$sqlAdminName = '<entra-user-upn>'
$acsName = '<existing-acs-name-in-resource-group>'
$emailFrom = '<verified-sender-address>'
$repository = '<github-owner>/<repository>'
az account set --subscription $subscription
az group create --name $resourceGroup --location $location
```

Confirm the SQL region is available for your subscription and the SQL admin is
the same user who runs bootstrap. Generate a dedicated public key outside the
repository, for example `ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\visitors-db-runner"`.
Protect the private key; the runner NSG does not permit inbound SSH.

## 4. Provision application and SQL

The Bicep template creates one shared Linux B1 plan, UI and API web apps, an
Entra-only SQL logical server and Basic database, an API managed identity and
an ACS role assignment. Check the template's ACS role permissions against your
organization's least-privilege policy.

```powershell
$mainParams = @(
  "location=$location", "sqlLocation=$sqlLocation", "prefix=$prefix",
  "sqlServerName=$sqlServerName", "sqlAdminId=$sqlAdminId",
  "sqlAdminName=$sqlAdminName", "acsName=$acsName", "emailFrom=$emailFrom"
)
az deployment group what-if -g $resourceGroup --template-file infra\main.bicep --parameters $mainParams
# Proceed only after reviewing the preview and costs.
az deployment group create -g $resourceGroup --template-file infra\main.bicep --parameters $mainParams
```

If existing resources are involved, review every proposed change rather than
blindly redeploying. App settings include `PUBLIC_ORIGIN`, `SQL_SERVER`,
`SQL_DATABASE`, `ACS_ENDPOINT`, `EMAIL_FROM` and secure cookies. Validate those
values after deployment; never set `TESTING=true` in Azure.

## 5. Provision private connectivity

Inspect [private-network.bicep](../infra/private-network.bicep), including its
address ranges, NSG and `sqlPrivateEndpointIp`, before applying. Its explicit
default location is West US 2; set it to the app-plan region.

```powershell
$publicKey = (Get-Content "$env:USERPROFILE\.ssh\visitors-db-runner.pub" -Raw).Trim()
$networkParams = @(
  "location=$location", "prefix=$prefix", "sqlServerName=$sqlServerName",
  "sshPublicKey=$publicKey"
)
az deployment group what-if -g $resourceGroup --template-file infra\private-network.bicep --parameters $networkParams
# Proceed only after reviewing the preview.
az deployment group create -g $resourceGroup --template-file infra\private-network.bicep --parameters $networkParams
az webapp config set -g $resourceGroup -n "$prefix-api" --vnet-route-all-enabled false
```

Confirm the endpoint is approved and its NIC address matches the NSG's SQL
response rule; update `sqlPrivateEndpointIp` and reapply if necessary. Check the
private DNS link and that SQL public network access is disabled. The runner has
no permitted inbound SSH; its public IP is for outbound connectivity.

## 6. Bootstrap database and identities

Run as the configured Entra SQL administrator. Bootstrap starts the private
runner, applies migrations and grants SQL roles using a protected short-lived
token; it deletes the command payload and deallocates the VM afterward.

```powershell
$apiObjectId = az webapp identity show -g $resourceGroup -n "$prefix-api" --query principalId -o tsv
$runnerObjectId = az vm show -g $resourceGroup -n "$prefix-db-runner" --query identity.principalId -o tsv
$apiClientId = az ad sp show --id $apiObjectId --query appId -o tsv
$runnerClientId = az ad sp show --id $runnerObjectId --query appId -o tsv
.\.venv\Scripts\python.exe db\deploy.py --subscription $subscription `
  --resource-group $resourceGroup --vm "$prefix-db-runner" `
  --sql-server "$sqlServerName.database.windows.net" --api-name "$prefix-api" `
  --bootstrap --api-client-id $apiClientId --runner-client-id $runnerClientId
```

If interrupted, check and deallocate the runner explicitly to stop compute
charges. Persistent disk and IP charges remain. Do not enable public SQL or run
two migrations on the runner simultaneously.

## 7. Configure deployment workflows

```powershell
.\infra\configure-ci.ps1 -Subscription $subscription -ResourceGroup $resourceGroup `
  -Prefix $prefix -SqlServerName $sqlServerName `
  -DbRunnerName "$prefix-db-runner" -Repository $repository
```

This creates separate Entra applications, federated credentials, scoped roles,
GitHub environments and variables. Add GitHub environment protection/approval
rules. Review the script's resource scopes and permissions before execution.
Use `db-production`, `api-production` and `ui-production` as configured in the
supplied workflows; changing names requires matching workflow and OIDC changes.

## 8. Deploy and verify

1. Confirm the bootstrapped commit is on the fork's `main`. Re-enable the
   workflows in GitHub **Actions**, then run **Deploy DB**, **Deploy API** and
   **Deploy UI**, in that order, using **Run workflow**. For later releases,
   deploy additive DB changes before an API that needs them; independent
   automatic triggers do not enforce this order.
2. Confirm all three runs succeed. Verify the runner is **deallocated**, the SQL
   endpoint is private, and both web apps are healthy.
3. Open `https://<prefix>-api.azurewebsites.net/api/health` and expect
   `{"status":"ok"}`. Open `https://<prefix>-api.azurewebsites.net/docs` for the
   API documentation; the screenshot is a local example.

   ![Local API Swagger documentation](admin-install-api-docs.png)

4. Open `https://<prefix>-ui.azurewebsites.net`, enter the approved admin email,
   receive the real email OTP and complete sign-in. A successful send request
   alone does not prove mailbox delivery.

   ![Local application sign-in screen](admin-install-sign-in.png)

5. Create a test site, manager and visitor, exercise kiosk check-in and report
   filtering as described in the [user guide](USER-GUIDE-README.md). Use only
   authorized synthetic data during verification, and follow your retention
   policy when removing test data.

## 9. Operations and troubleshooting

- OTP failure: verify the approved staff email, ACS endpoint, connected domain,
  sender, API identity role and actual mailbox delivery. Requests are throttled.
- SQL health failure: inspect API logs, private DNS, endpoint approval, VNet
  integration, SQL Proxy policy, TCP 1433 and contained managed-identity grants.
- Failed migration: inspect the DB workflow and runner status; preserve immutable
  migration files and resolve the error before re-running. Confirm deallocation.
- Review monitoring, backup/recovery, access reviews, privacy, retention,
  incident response, budgets and resilience before production. Optional Phase 2
  services are not configured by this guide.
