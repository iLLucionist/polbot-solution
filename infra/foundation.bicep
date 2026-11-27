// Foundation of one environment (design §12.4, §17): registry, identity, Log
// Analytics, Container Apps environment, Key Vault, Storage, Search, Foundry, and the
// roles of config/rbac/assignments.csv.
// Specific: reads config, computes names and composes the generic modules.

import { resourceName } from 'modules/naming.bicep'
import { principalMap, roleAssignmentsFor } from 'modules/rbac.bicep'

@description('Environment to deploy: a key of environments below, such as sandbox.')
param environment string

// All environment files in one object: the path in loadYamlContent() must be fixed
// at compile time, so the parameter picks the key (design §12.1). A new environment
// is one line here and one in app.bicep.
var environments = {
  sandbox: loadYamlContent('../config/environments/sandbox.yaml')
}
var config = environments[environment]
var application = loadYamlContent('../config/application.yaml')
var location = config.primaryRegion

// The rows of assignments.csv for this environment, checked and written by
// deploy-foundation.ps1 (design §12.3); run it with -GenerateOnly before a build.
var assignments = loadJsonContent('.generated/assignments.json')

// Six characters: the full thirteen do not fit in the 24 of a Storage Account or
// Key Vault. Every name gets it; the naming function uses it only where the type
// asks for it in config/naming.yaml (design §12.2).
var suffix = take(uniqueString(resourceGroup().id), 6)

// Computed once: the module and the output of each both use it. Search and Foundry
// carry the region code of their own region (design §12.2).
var registryName = resourceName('containerRegistry', '', environment, location, suffix)
var keyVaultName = resourceName('keyVault', '', environment, location, suffix)
var storageAccountName = resourceName('storageAccount', '', environment, location, suffix)
var searchServiceName = resourceName('searchService', '', environment, config.searchRegion, suffix)
var foundryName = resourceName('foundry', '', environment, config.aiRegion, suffix)

// The identity the orchestrator runs as and pulls its image with.
module identity 'modules/identity.bicep' = {
  name: 'identity'
  params: {
    name: resourceName('managedIdentity', 'orchestrator', environment, location, suffix)
    location: location
  }
}

// The principalKeys of assignments.csv: the identity from its module, the builder
// from the environment file (design §12.3). deploy-foundation.ps1 lists the same keys.
var principals principalMap = {
  'orchestrator-mi': { principalId: identity.outputs.principalId, principalType: 'ServicePrincipal' }
  builder: { principalId: config.builderObjectId, principalType: 'User' }
}

// The registry; the identity may pull from it.
module registry 'modules/registry.bicep' = {
  name: 'registry'
  params: {
    name: registryName
    location: location
    roleAssignments: roleAssignmentsFor(assignments, 'registry', principals)
  }
}

// The workspace for logs, and the Container Apps environment that writes to it.
module monitoring 'modules/monitoring.bicep' = {
  name: 'monitoring'
  params: {
    name: resourceName('logAnalytics', '', environment, location, suffix)
    location: location
    retentionInDays: config.appLogRetentionDays
  }
}

module containerAppsEnvironment 'modules/container-apps-environment.bicep' = {
  name: 'containerAppsEnvironment'
  params: {
    name: resourceName('containerAppsEnvironment', '', environment, location, suffix)
    location: location
    logAnalyticsWorkspaceName: resourceName('logAnalytics', '', environment, location, suffix)
  }
  // The workspace is found by name, so the order is not implied.
  dependsOn: [monitoring]
}

// The vault for the bot secret: the identity reads it, the builder stores it (design §12.4).
module keyVault 'modules/key-vault.bicep' = {
  name: 'keyVault'
  params: {
    name: keyVaultName
    location: location
    tenantId: config.tenantId
    softDeleteRetentionInDays: 7
    roleAssignments: roleAssignmentsFor(assignments, 'key-vault', principals)
  }
}

// Storage for audit lines and published sources (design §13.7, §15.2).
module storage 'modules/storage.bicep' = {
  name: 'storage'
  params: {
    name: storageAccountName
    location: location
    roleAssignments: roleAssignmentsFor(assignments, 'storage-account', principals)
    containers: [
      { name: 'audit', roleAssignments: roleAssignmentsFor(assignments, 'audit-container', principals) }
      { name: 'sources', roleAssignments: roleAssignmentsFor(assignments, 'sources-container', principals) }
    ]
  }
}

// Search in its own region; the tier comes from the environment file (design §18.1).
module search 'modules/search.bicep' = {
  name: 'search'
  params: {
    name: searchServiceName
    location: config.searchRegion
    sku: config.searchSku
    roleAssignments: roleAssignmentsFor(assignments, 'search', principals)
  }
}

// Foundry in its own region, with the chat and embedding models of application.yaml.
// A deployment is named after its model: a new model is a new deployment (N-01).
module foundry 'modules/foundry.bicep' = {
  name: 'foundry'
  params: {
    name: foundryName
    location: config.aiRegion
    roleAssignments: roleAssignmentsFor(assignments, 'foundry', principals)
    deployments: [
      {
        name: application.chatModel
        model: application.chatModel
        version: application.chatModelVersion
        deploymentType: application.chatDeploymentType
        capacity: application.chatCapacity
      }
      {
        name: application.embeddingModel
        model: application.embeddingModel
        version: application.embeddingModelVersion
        deploymentType: application.embeddingDeploymentType
        capacity: application.embeddingCapacity
      }
    ]
  }
}

// Names and addresses for the scripts, the corpus tool and the local orchestrator,
// under the names of design §12.2: none of them builds a name itself. No key or secret.
@description('Name of the container registry.')
output registryName string = registryName

@description('Name of the Key Vault.')
output keyVaultName string = keyVaultName

@description('Name of the Storage Account.')
output storageAccountName string = storageAccountName

@description('Address of the Blob service of the Storage Account.')
output storageBlobEndpoint string = storage.outputs.blobEndpoint

@description('Name of the Search service.')
output searchServiceName string = searchServiceName

@description('Address of the Search service.')
output searchEndpoint string = search.outputs.endpoint

@description('Name of the Foundry resource.')
output foundryName string = foundryName

@description('Address of the Azure OpenAI endpoints of the Foundry resource.')
output foundryEndpoint string = foundry.outputs.openAiEndpoint

@description('Name of the chat model deployment.')
output chatDeploymentName string = application.chatModel

@description('Name of the embedding model deployment.')
output embeddingDeploymentName string = application.embeddingModel

@description('Client ID of the managed identity of the orchestrator.')
output orchestratorIdentityClientId string = identity.outputs.clientId
