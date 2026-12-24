targetScope = 'resourceGroup'

param location string = 'westus2'
param prefix string = 'visitors-myaacoub'
param sqlServerName string = 'visitors-myaacoub-sql-west3'
@description('Allocated SQL private endpoint IP; verify its NIC address if recreating the endpoint.')
param sqlPrivateEndpointIp string = '10.196.1.4'
param runnerSize string = 'Standard_D2as_v7'
param runnerAdminUsername string = 'visitorsops'
param sshPublicKey string

resource sql 'Microsoft.Sql/servers@2023-08-01' existing = {
  name: sqlServerName
}

resource sqlConnection 'Microsoft.Sql/servers/connectionPolicies@2023-08-01' = {
  parent: sql
  name: 'default'
  properties: {
    connectionType: 'Proxy'
  }
  dependsOn: [dnsGroup]
}

resource api 'Microsoft.Web/sites@2023-12-01' existing = {
  name: '${prefix}-api'
}

resource integration 'Microsoft.Web/sites/networkConfig@2023-12-01' = {
  parent: api
  name: 'virtualNetwork'
  properties: {
    subnetResourceId: '${vnet.id}/subnets/app-integration'
    swiftSupported: true
  }
}

resource vnet 'Microsoft.Network/virtualNetworks@2024-05-01' = {
  name: '${prefix}-vnet'
  location: location
  properties: {
    addressSpace: { addressPrefixes: ['10.196.0.0/16'] }
    subnets: [
      {
        name: 'app-integration'
        properties: {
          addressPrefix: '10.196.0.0/26'
          delegations: [
            { name: 'app-service', properties: { serviceName: 'Microsoft.Web/serverFarms' } }
          ]
        }
      }
      {
        name: 'private-endpoints'
        properties: {
          addressPrefix: '10.196.1.0/24'
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
      {
        name: 'db-runner'
        properties: {
          addressPrefix: '10.196.2.0/27'
          networkSecurityGroup: { id: runnerNsg.id }
          defaultOutboundAccess: false
        }
      }
    ]
  }
}

resource endpoint 'Microsoft.Network/privateEndpoints@2024-05-01' = {
  name: '${prefix}-sql-private'
  location: location
  properties: {
    subnet: { id: '${vnet.id}/subnets/private-endpoints' }
    privateLinkServiceConnections: [
      {
        name: 'sql'
        properties: {
          privateLinkServiceId: sql.id
          groupIds: ['sqlServer']
        }
      }
    ]
  }
}

resource dns 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink${environment().suffixes.sqlServerHostname}'
  location: 'global'
}

resource dnsLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: dns
  name: '${prefix}-link'
  location: 'global'
  properties: {
    virtualNetwork: { id: vnet.id }
    registrationEnabled: false
  }
}

resource dnsGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2024-05-01' = {
  parent: endpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      { name: 'sql', properties: { privateDnsZoneId: dns.id } }
    ]
  }
}

resource runnerNsg 'Microsoft.Network/networkSecurityGroups@2024-05-01' = {
  name: '${prefix}-db-runner-nsg'
  location: location
  properties: {
    securityRules: [
      {
        name: 'deny-all-inbound'
        properties: {
          priority: 200
          direction: 'Inbound'
          access: 'Deny'
          protocol: '*'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
        }
      }
    ]
  }
}

resource sqlResponse 'Microsoft.Network/networkSecurityGroups/securityRules@2024-05-01' = {
  parent: runnerNsg
  name: 'allow-private-sql-response'
  properties: {
    priority: 100
    direction: 'Inbound'
    access: 'Allow'
    protocol: 'Tcp'
    sourceAddressPrefix: sqlPrivateEndpointIp
    sourcePortRange: '1433'
    destinationAddressPrefix: '10.196.2.0/27'
    destinationPortRange: '1024-65535'
  }
}

// Explicit egress for package updates and the Azure VM agent; no public inbound.
resource runnerIp 'Microsoft.Network/publicIPAddresses@2024-05-01' = {
  name: '${prefix}-db-runner-egress'
  location: location
  sku: { name: 'Standard' }
  properties: { publicIPAllocationMethod: 'Static' }
}

resource runnerNic 'Microsoft.Network/networkInterfaces@2024-05-01' = {
  name: '${prefix}-db-runner-nic'
  location: location
  properties: {
    networkSecurityGroup: { id: runnerNsg.id }
    ipConfigurations: [
      {
        name: 'primary'
        properties: {
          subnet: { id: '${vnet.id}/subnets/db-runner' }
          privateIPAllocationMethod: 'Dynamic'
          publicIPAddress: { id: runnerIp.id }
        }
      }
    ]
  }
}

resource runner 'Microsoft.Compute/virtualMachines@2024-07-01' = {
  name: '${prefix}-db-runner'
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {
    hardwareProfile: { vmSize: runnerSize }
    storageProfile: {
      imageReference: {
        publisher: 'Canonical'
        offer: 'ubuntu-24_04-lts'
        sku: 'server'
        version: 'latest'
      }
      osDisk: {
        createOption: 'FromImage'
        diskSizeGB: 32
        managedDisk: { storageAccountType: 'Standard_LRS' }
      }
    }
    osProfile: {
      computerName: 'visitors-db'
      adminUsername: runnerAdminUsername
      linuxConfiguration: {
        disablePasswordAuthentication: true
        ssh: {
          publicKeys: [
            { path: '/home/${runnerAdminUsername}/.ssh/authorized_keys', keyData: sshPublicKey }
          ]
        }
        patchSettings: {
          patchMode: 'AutomaticByPlatform'
          assessmentMode: 'AutomaticByPlatform'
        }
      }
    }
    networkProfile: {
      networkInterfaces: [{ id: runnerNic.id }]
    }
  }
}

output integrationSubnetId string = '${vnet.id}/subnets/app-integration'
output runnerName string = runner.name
output runnerPrincipalId string = runner.identity.principalId
