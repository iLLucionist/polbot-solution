// Foundation of one environment, first version (design §12.4, §17 step 0):
// registry, identity, Log Analytics, Container Apps environment and Key Vault.
// Specific: reads config, computes names and composes the generic modules.
// C02 adds the data plane and the roles from the CSV.

import { resourceName } from 'modules/naming.bicep'
import { roleDefinitionIds } from 'modules/rbac.bicep'

@description('Environment to deploy: a key of environments below, such as sandbox.')
param environment string

// All environment files in one object: the path in loadYamlContent() must be fixed
// at compile time, so the parameter picks the key (design §12.1). A new environment
// is one line here and one in app.bicep.
var environments = {
  sandbox: loadYamlContent('../config/environments/sandbox.yaml')
}
var config = environments[environment]
var location = config.primaryRegion

// Six characters: the full thirteen do not fit in the 24 of a Storage Account or
// Key Vault. Every name gets it; the naming function uses it only where the type
// asks for it in config/naming.yaml (design §12.2).
var suffix = take(uniqueString(resourceGroup().id), 6)

// Computed once: the module and the output of each both use it.
var registryName = resourceName('containerRegistry', '', environment, location, suffix)
var keyVaultName = resourceName('keyVault', '', environment, location, suffix)

// The identity the orchestrator runs as and pulls its image with.
module identity 'modules/identity.bicep' = {
  name: 'identity'
  params: {
    name: resourceName('managedIdentity', 'orchestrator', environment, location, suffix)
    location: location
  }
}

// The registry; the identity may pull from it.
module registry 'modules/registry.bicep' = {
  name: 'registry'
  params: {
    name: registryName
    location: location
    roleAssignments: [
      {
        principalId: identity.outputs.principalId
        principalType: 'ServicePrincipal'
        roleDefinitionId: roleDefinitionIds.AcrPull
      }
    ]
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
    roleAssignments: [
      {
        principalId: identity.outputs.principalId
        principalType: 'ServicePrincipal'
        roleDefinitionId: roleDefinitionIds['Key Vault Secrets User']
      }
      {
        principalId: config.builderObjectId
        principalType: 'User'
        roleDefinitionId: roleDefinitionIds['Key Vault Secrets Officer']
      }
    ]
  }
}

// The registry name for deploy-app.ps1, which builds the image there, and the vault
// name for set-bot-secret.ps1: scripts take names from deployment outputs and build
// none themselves (design §12.2).
@description('Name of the container registry.')
output registryName string = registryName

@description('Name of the Key Vault.')
output keyVaultName string = keyVaultName
