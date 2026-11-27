// Key Vault with RBAC authorization and role assignments on it. Generic.

import { roleAssignment } from 'rbac.bicep'

@description('Name of the vault: at most 24 characters.')
param name string

@description('Azure region of the vault.')
param location string

@description('Entra tenant that authenticates requests to the vault.')
param tenantId string

@description('Days a deleted vault or secret can be recovered: 7 to 90.')
param softDeleteRetentionInDays int

@description('Roles to assign on the vault.')
param roleAssignments roleAssignment[]

// The vault. Purge protection is left out on purpose: the API refuses false, and
// without it teardown can purge the vault (design §12.4, §12.6).
resource vault 'Microsoft.KeyVault/vaults@2026-05-15' = {
  name: name
  location: location
  properties: {
    tenantId: tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
    softDeleteRetentionInDays: softDeleteRetentionInDays
  }
}

// The roles, named guid(scope, principal, role) so another module can take them over later (design §12.2).
resource roles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for role in roleAssignments: {
    name: guid(vault.id, role.principalId, role.roleDefinitionId)
    scope: vault
    properties: {
      principalId: role.principalId
      principalType: role.principalType
      roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role.roleDefinitionId)
    }
  }
]
