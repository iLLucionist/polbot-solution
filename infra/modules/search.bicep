// Azure AI Search service with Entra authentication only, and role assignments on
// it. Generic.

import { roleAssignment } from 'rbac.bicep'

@description('Name of the service: globally unique.')
param name string

@description('Azure region of the service.')
param location string

@description('Pricing tier of the service.')
param sku 'basic' | 'free'

@description('Roles to assign on the service.')
param roleAssignments roleAssignment[]

// The service: one replica and one partition, keys off so every call needs an Entra
// role, and semantic ranking off (design §7.2, §17). authOptions must stay out:
// Azure refuses it next to disableLocalAuth.
resource service 'Microsoft.Search/searchServices@2026-11-01' = {
  name: name
  location: location
  sku: { name: sku }
  properties: {
    replicaCount: 1
    partitionCount: 1
    disableLocalAuth: true
    semanticSearch: 'disabled'
  }
}

// The roles, named guid(scope, principal, role) so another module can take them over later (design §12.2).
resource roles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for role in roleAssignments: {
    name: guid(service.id, role.principalId, role.roleDefinitionId)
    scope: service
    properties: {
      principalId: role.principalId
      principalType: role.principalType
      roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role.roleDefinitionId)
    }
  }
]

@description('Address of the service, such as https://<name>.search.windows.net.')
output endpoint string = service.properties.endpoint
