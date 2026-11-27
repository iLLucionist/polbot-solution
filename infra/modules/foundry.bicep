// Foundry resource (kind AIServices) with Entra authentication only, its model
// deployments and role assignments on it. Generic.

import { roleAssignment } from 'rbac.bicep'

@description('A model deployment on the resource.')
type modelDeployment = {
  @description('Name of the deployment; clients call the model by it.')
  name: string

  @description('Name of the model, such as text-embedding-3-large.')
  model: string

  @description('Version of the model; it stays fixed.')
  version: string

  @description('Deployment type, as the SKU name Azure uses, such as DataZoneStandard.')
  deploymentType: string

  @description('Capacity in thousands of tokens per minute.')
  capacity: int
}

@description('Name of the resource; also its subdomain, so globally unique.')
param name string

@description('Azure region of the resource.')
param location string

@description('Model deployments, created in this order.')
param deployments modelDeployment[]

@description('Roles to assign on the resource.')
param roleAssignments roleAssignment[]

// The resource. Without its own subdomain Entra tokens do not work; keys are off, so
// every call needs an Entra role (design §12.4, §17). Agent 365 logging is off: Azure
// turns it on by default, and its data would follow the residency of the tenant
// instead of the region (builder's decision, 2026-11-27).
resource account 'Microsoft.CognitiveServices/accounts@2026-09-01' = {
  name: name
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  properties: {
    customSubDomainName: name
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
    a365LoggingEnabled: false
  }
}

// The deployments one after the other: created at the same time they can conflict on
// the resource. The model version does not change unnoticed (design §12.4).
@batchSize(1)
resource modelDeployments 'Microsoft.CognitiveServices/accounts/deployments@2026-09-01' = [
  for deployment in deployments: {
    parent: account
    name: deployment.name
    sku: {
      name: deployment.deploymentType
      capacity: deployment.capacity
    }
    properties: {
      model: {
        format: 'OpenAI'
        name: deployment.model
        version: deployment.version
      }
      versionUpgradeOption: 'NoAutoUpgrade'
    }
  }
]

// The roles, named guid(scope, principal, role) so another module can take them over later (design §12.2).
resource roles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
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

// The address of the Azure OpenAI endpoints, https://<name>.openai.azure.com/: the
// v1 API of the model adapter sits below it (design §5, Appendix B).
@description('Address of the Azure OpenAI endpoints of the resource.')
output openAiEndpoint string = account.properties.endpoints['OpenAI Language Model Instance API']
