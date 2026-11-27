// Container registry with role assignments on it. Generic.

import { roleAssignment } from 'rbac.bicep'

@description('Name of the registry: letters and digits only.')
param name string

@description('Azure region of the registry.')
param location string

@description('Roles to assign on the registry.')
param roleAssignments roleAssignment[]

// The registry: Basic, no admin user; pulls go through a managed identity.
resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' = {
  name: name
  location: location
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
}

// The roles, named guid(scope, principal, role) so another module can take them over later (design §12.2).
resource roles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for role in roleAssignments: {
    name: guid(registry.id, role.principalId, role.roleDefinitionId)
    scope: registry
    properties: {
      principalId: role.principalId
      principalType: role.principalType
      roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role.roleDefinitionId)
    }
  }
]
