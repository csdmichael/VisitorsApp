targetScope = 'resourceGroup'

param location string = resourceGroup().location
param sqlLocation string = 'westus3'
param prefix string = 'visitors-${uniqueString(resourceGroup().id)}'
param sqlServerName string = '${prefix}-sql-west3'
param sqlAdminId string
param sqlAdminName string
param acsName string = 'secmon-acs'
param emailFrom string

resource plan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: '${prefix}-plan'
  location: location
  kind: 'linux'
  sku: {
    name: 'B1'
    tier: 'Basic'
    capacity: 1
  }
  properties: {
    reserved: true
  }
}

resource sql 'Microsoft.Sql/servers@2023-08-01' = {
  name: sqlServerName
  location: sqlLocation
  properties: {
    minimalTlsVersion: '1.2'
    publicNetworkAccess: 'Disabled'
    administrators: {
      administratorType: 'ActiveDirectory'
      principalType: 'User'
      login: sqlAdminName
      sid: sqlAdminId
      tenantId: subscription().tenantId
      azureADOnlyAuthentication: true
    }
  }
}

resource database 'Microsoft.Sql/servers/databases@2023-08-01' = {
  parent: sql
  name: 'visitors'
  location: sqlLocation
  sku: {
    name: 'Basic'
    tier: 'Basic'
  }
  properties: {
    maxSizeBytes: 2147483648
    requestedBackupStorageRedundancy: 'Local'
  }
}

resource api 'Microsoft.Web/sites@2023-12-01' = {
  name: '${prefix}-api'
  location: location
  kind: 'app,linux'
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.13'
      appCommandLine: 'bash startup.sh'
      alwaysOn: true
      vnetRouteAllEnabled: false
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      appSettings: [
        { name: 'SCM_DO_BUILD_DURING_DEPLOYMENT', value: 'true' }
        { name: 'SQL_SERVER', value: sql.properties.fullyQualifiedDomainName }
        { name: 'SQL_DATABASE', value: database.name }
        { name: 'COOKIE_SECURE', value: 'true' }
        { name: 'PUBLIC_ORIGIN', value: 'https://${prefix}-ui.azurewebsites.net' }
        { name: 'ACS_ENDPOINT', value: 'https://${acsName}.unitedstates.communication.azure.com' }
        { name: 'EMAIL_FROM', value: emailFrom }
      ]
    }
  }
}

resource ui 'Microsoft.Web/sites@2023-12-01' = {
  name: '${prefix}-ui'
  location: location
  kind: 'app,linux'
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'NODE|24-lts'
      appCommandLine: 'node server.cjs'
      alwaysOn: true
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      appSettings: [
        { name: 'SCM_DO_BUILD_DURING_DEPLOYMENT', value: 'false' }
        { name: 'API_URL', value: 'https://${api.properties.defaultHostName}' }
        { name: 'NODE_ENV', value: 'production' }
      ]
    }
  }
}

resource acs 'Microsoft.Communication/communicationServices@2023-03-31' existing = {
  name: acsName
}

resource emailRole 'Microsoft.Authorization/roleDefinitions@2022-04-01' = {
  name: guid(resourceGroup().id, 'visitors-email-sender')
  properties: {
    roleName: '${prefix} Email Sender'
    description: 'Send OTP email using managed identity; no key access or resource deletion.'
    type: 'CustomRole'
    permissions: [
      {
        actions: [
          'Microsoft.Communication/CommunicationServices/Read'
          'Microsoft.Communication/CommunicationServices/Write'
        ]
        notActions: []
        dataActions: []
        notDataActions: []
      }
    ]
    assignableScopes: [resourceGroup().id]
  }
}

resource emailGrant 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acs.id, api.id, 'email-sender')
  scope: acs
  properties: {
    principalId: api.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: emailRole.id
  }
}

output apiName string = api.name
output uiName string = ui.name
output sqlServer string = sql.properties.fullyQualifiedDomainName
output sqlServerName string = sql.name
output apiPrincipalId string = api.identity.principalId
output uiUrl string = 'https://${ui.properties.defaultHostName}'
