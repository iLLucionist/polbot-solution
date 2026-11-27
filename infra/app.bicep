// Application of one environment, first version (design §12.4, §17 step 0):
// the Container App, and once botClientId is in the config the bot credentials and
// the bot registration with its endpoint.
// Specific: reads config, finds the foundation by name and composes the generic
// modules.

import { resourceName } from 'modules/naming.bicep'

@description('Environment to deploy: a key of environments below, such as sandbox.')
param environment string

@description('Tag of the orchestrator image in the registry.')
param imageTag string

// All environment files in one object, as in foundation.bicep (design §12.1).
var environments = {
  sandbox: loadYamlContent('../config/environments/sandbox.yaml')
}
var config = environments[environment]
var location = config.primaryRegion
var suffix = take(uniqueString(resourceGroup().id), 6)

// The one port of the app: the same in the Dockerfile, the ingress and the probes (design §12.4).
var port = 8000

// The bot secret stays in Key Vault under one fixed name; the app gets its address,
// without a version, and never the value (design §4.1, §12.4).
// az.environment(): the parameter environment above hides the function.
var botSecretName = loadYamlContent('../config/naming.yaml').secretNames.botClientSecret
var keyVaultName = resourceName('keyVault', '', environment, location, suffix)
var botSecretUrl = 'https://${keyVaultName}${az.environment().suffixes.keyvaultDns}/secrets/${botSecretName}'

// Before teams app create there is no bot: without CLIENT_ID the SDK refuses every
// message with 401 (design §4.1). With it, the SDK needs all three.
var hasBot = !empty(config.botClientId)
var botSecrets = [{ name: botSecretName, keyVaultUrl: botSecretUrl }]
var botEnvironmentVariables = [
  { name: 'CLIENT_ID', value: config.botClientId }
  { name: 'TENANT_ID', value: config.tenantId }
  { name: 'CLIENT_SECRET', secretRef: botSecretName }
]

// The name teams app create gave the bot resource (register-bot.ps1 -Name).
var botDisplayName = 'PolBot'

// Foundation resources, found by the names the naming function gives.
resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' existing = {
  name: resourceName('containerRegistry', '', environment, location, suffix)
}

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' existing = {
  name: resourceName('managedIdentity', 'orchestrator', environment, location, suffix)
}

resource containerAppsEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' existing = {
  name: resourceName('containerAppsEnvironment', '', environment, location, suffix)
}

// The orchestrator. M0 runs exactly one replica: de-duplication and the
// per-conversation lock rely on it (design §6, keuze 10).
module containerApp 'modules/container-app.bicep' = {
  name: 'containerApp'
  params: {
    name: resourceName('containerApp', 'api', environment, location, suffix)
    location: location
    environmentId: containerAppsEnvironment.id
    workloadProfileName: 'Consumption'
    identityId: identity.id
    registryServer: registry.properties.loginServer
    image: '${registry.properties.loginServer}/orchestrator:${imageTag}'
    port: port
    livenessPath: '/health/live'
    readinessPath: '/health/ready'
    cpu: config.cpu
    memory: config.memory
    keyVaultSecrets: hasBot ? botSecrets : []
    environmentVariables: hasBot ? botEnvironmentVariables : []
    minReplicas: config.minReplicas
    maxReplicas: config.maxReplicas
  }
}

// The bot registration that teams app create made, taken over under its own name:
// the client ID, the one exception to naming.yaml (design §4.1). From here on the
// messaging endpoint follows the address of the Container App.
module bot 'modules/bot.bicep' = if (hasBot) {
  name: 'bot'
  params: {
    name: config.botClientId
    displayName: botDisplayName
    appId: config.botClientId
    tenantId: config.tenantId
    endpoint: 'https://${containerApp.outputs.fqdn}/api/messages'
  }
}

@description('Public host name of the Container App.')
output fqdn string = containerApp.outputs.fqdn
