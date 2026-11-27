// Storage Account with blob containers, and role assignments on the account and on
// each container. Generic.

import { roleAssignment } from 'rbac.bicep'

@description('A blob container and the roles to assign on it.')
type container = {
  @description('Name of the container.')
  name: string

  @description('Roles to assign on the container.')
  roleAssignments: roleAssignment[]
}

@description('Name of the account: letters and digits only, at most 24 characters.')
param name string

@description('Azure region of the account.')
param location string

@description('Blob containers to create.')
param containers container[]

@description('Roles to assign on the account.')
param roleAssignments roleAssignment[]

// The account: Entra only, so no shared key access and no public blob access (design §17).
resource account 'Microsoft.Storage/storageAccounts@2026-09-01' = {
  name: name
  location: location
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    allowSharedKeyAccess: false
    allowBlobPublicAccess: false
  }
}

// The containers, one per name, private.
resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2026-09-01' = {
  parent: account
  name: 'default'
}

resource blobContainers 'Microsoft.Storage/storageAccounts/blobServices/containers@2026-09-01' = [
  for c in containers: {
    parent: blobService
    name: c.name
    properties: { publicAccess: 'None' }
  }
]

// The roles on the account, named guid(scope, principal, role) so another module can take them over later (design §12.2).
resource accountRoles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for role in roleAssignments: {
    name: guid(account.id, role.principalId, role.roleDefinitionId)
    scope: account
    properties: {
      principalId: role.principalId
      principalType: role.principalType
      roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role.roleDefinitionId)
    }
  }
]

// The roles on the containers. Bicep has no loop inside a loop, so the roles of all
// containers become one list first, each with the name of its container.
var containerRoles = flatten(map(containers, c => map(c.roleAssignments, role => union(role, { container: c.name }))))

resource containerScopes 'Microsoft.Storage/storageAccounts/blobServices/containers@2026-09-01' existing = [
  for role in containerRoles: {
    parent: blobService
    name: role.container
  }
]

resource containerRoleAssignments 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for (role, i) in containerRoles: {
    name: guid(containerScopes[i].id, role.principalId, role.roleDefinitionId)
    scope: containerScopes[i]
    properties: {
      principalId: role.principalId
      principalType: role.principalType
      roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role.roleDefinitionId)
    }
    // The existing references above do not wait for the containers they name.
    dependsOn: [blobContainers]
  }
]

@description('Address of the Blob service, such as https://<account>.blob.core.windows.net/.')
output blobEndpoint string = account.properties.primaryEndpoints.blob
